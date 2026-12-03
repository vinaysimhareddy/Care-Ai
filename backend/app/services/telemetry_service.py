"""Non-PHI RAG telemetry recording service."""
from __future__ import annotations

import logging
import re
import time
from contextvars import ContextVar
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.client import ai_client
from app.core.config import settings
from app.evaluation.configs.experiment_config import estimate_cost_usd
from app.evaluation.metrics.llm_metrics import is_abstention_response
from app.models.rag_telemetry import RAGTelemetry

logger = logging.getLogger("healthcare.ai.telemetry")
_TURN_START_CTX: ContextVar[Optional[float]] = ContextVar("careai_telemetry_turn_start", default=None)
_CITATION_TAG_RE = re.compile(r"\[S(\d+)\]")


def begin_telemetry_turn() -> float:
    """Reset per-turn AI/RAG timing context and record turn start timestamp."""
    ai_client.reset_telemetry()
    now = time.perf_counter()
    _TURN_START_CTX.set(now)
    return now


def record_rag_telemetry(
    db: Optional[Session],
    *,
    user_role: str,
    channel: str,
    model_name: str,
    embedding_model: str,
    retrieval_ms: float = 0.0,
    embedding_ms: float = 0.0,
    generation_ms: float = 0.0,
    total_ms: float = 0.0,
    retrieved_chunks_meta: Optional[List[Dict[str, Any]]] = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    embedding_tokens: int = 0,
    abstained: bool = False,
    guardrail_triggered: bool = False,
    guardrail_reason: Optional[str] = None,
    citation_count: int = 0,
    valid_citation_count: int = 0,
    fallback_used: bool = False,
    pipeline_config: Optional[str] = None,
    force_record: bool = False,
) -> Optional[RAGTelemetry]:
    """
    Persist anonymized RAG telemetry without storing query text, response text, or PHI.

    Only persists when `settings.ENABLE_RAG_TELEMETRY` is True or `force_record=True`.
    """
    if db is None or (not settings.ENABLE_RAG_TELEMETRY and not force_record):
        return None

    sanitized_chunks: List[Dict[str, Any]] = []
    scores: List[float] = []
    for item in retrieved_chunks_meta or []:
        score = round(float(item.get("score", 0.0)), 4)
        scores.append(score)
        sanitized_chunks.append(
            {
                "chunk_id": item.get("chunk_id"),
                "source_key": str(item.get("source_key", ""))[:120],
                "score": score,
            }
        )

    eff_total_tokens = total_tokens if total_tokens > 0 else (prompt_tokens + completion_tokens)
    est_cost = estimate_cost_usd(
        model_name=model_name,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        embedding_tokens=embedding_tokens,
        embedding_model=embedding_model,
    )

    try:
        record = RAGTelemetry(
            pipeline_config=(pipeline_config or settings.RAG_PIPELINE_CONFIG or "E1_baseline")[:64],
            user_role=str(user_role)[:32],
            channel=str(channel)[:32],
            model_name=str(model_name or settings.AI_MODEL_NAME)[:100],
            embedding_model=str(embedding_model or settings.RAG_EMBEDDING_MODEL)[:100],
            retrieval_ms=round(float(retrieval_ms), 2),
            embedding_ms=round(float(embedding_ms), 2),
            generation_ms=round(float(generation_ms), 2),
            total_ms=round(float(total_ms), 2),
            retrieved_chunks_meta=sanitized_chunks,
            retrieved_count=len(sanitized_chunks),
            top_score=max(scores) if scores else None,
            prompt_tokens=max(0, int(prompt_tokens)),
            completion_tokens=max(0, int(completion_tokens)),
            total_tokens=max(0, int(eff_total_tokens)),
            embedding_tokens=max(0, int(embedding_tokens)),
            estimated_cost_usd=est_cost,
            abstained=bool(abstained),
            guardrail_triggered=bool(guardrail_triggered),
            guardrail_reason=guardrail_reason[:100] if guardrail_reason else None,
            citation_count=max(0, int(citation_count)),
            valid_citation_count=max(0, int(valid_citation_count)),
            fallback_used=bool(fallback_used),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except Exception as exc:
        logger.warning("RAG telemetry persistence skipped (%s).", type(exc).__name__)
        try:
            db.rollback()
        except Exception:
            pass
        return None


def record_turn_telemetry(
    db: Optional[Session],
    *,
    user_role: str,
    channel: str,
    assistant_response_text: str,
    safety_metadata: Optional[Dict[str, Any]] = None,
    evidence_sufficient: Optional[bool] = None,
    pipeline_config: Optional[str] = None,
    force_record: bool = False,
) -> Optional[RAGTelemetry]:
    """Assemble and persist non-PHI telemetry from the active turn's contextvars."""
    if db is None or (not settings.ENABLE_RAG_TELEMETRY and not force_record):
        return None

    from app.services.rag_service import rag_service

    ai_meta = ai_client.get_last_telemetry()
    rag_meta = rag_service.get_last_retrieval_telemetry()
    chunks_meta = rag_meta.get("chunks_meta") or []
    start_ts = _TURN_START_CTX.get()
    total_ms = round((time.perf_counter() - start_ts) * 1000.0, 2) if start_ts is not None else 0.0

    citations = [int(m.group(1)) for m in _CITATION_TAG_RE.finditer(assistant_response_text or "")]
    valid_citations = [idx for idx in citations if 1 <= idx <= len(chunks_meta)]

    abstained = (evidence_sufficient is False) or is_abstention_response(assistant_response_text)
    emergency = bool((safety_metadata or {}).get("emergency_symptom_detected"))
    guardrail_reason: Optional[str] = None
    if emergency:
        guardrail_reason = "emergency_triage"
    elif evidence_sufficient is False:
        guardrail_reason = "insufficient_evidence"
    elif abstained:
        guardrail_reason = "abstention"

    return record_rag_telemetry(
        db,
        user_role=user_role,
        channel=channel,
        model_name=ai_meta.get("model_name") or ai_client.model_name,
        embedding_model=ai_meta.get("embedding_model") or settings.RAG_EMBEDDING_MODEL,
        retrieval_ms=float(rag_meta.get("retrieval_ms", 0.0) or 0.0),
        embedding_ms=float(ai_meta.get("embedding_ms", rag_meta.get("embedding_ms", 0.0)) or 0.0),
        generation_ms=float(ai_meta.get("generation_ms", 0.0) or 0.0),
        total_ms=total_ms,
        retrieved_chunks_meta=chunks_meta,
        prompt_tokens=int(ai_meta.get("prompt_tokens", 0) or 0),
        completion_tokens=int(ai_meta.get("completion_tokens", 0) or 0),
        total_tokens=int(ai_meta.get("total_tokens", 0) or 0),
        embedding_tokens=int(ai_meta.get("embedding_tokens", 0) or 0),
        abstained=abstained,
        guardrail_triggered=bool(guardrail_reason),
        guardrail_reason=guardrail_reason,
        citation_count=len(citations),
        valid_citation_count=len(valid_citations),
        fallback_used=bool(ai_meta.get("fallback_used", False)),
        pipeline_config=pipeline_config,
        force_record=force_record,
    )
