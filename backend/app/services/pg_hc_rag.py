"""Unified PG-HC-RAG (Permission-Gated Hybrid Contextual Clinical RAG) pipeline facade."""
from __future__ import annotations

from typing import Any, Dict

from app.core.config import settings


def is_pg_hc_rag_enabled() -> bool:
    """Return True when the full PG-HC-RAG feature flag is active."""
    return bool(settings.ENABLE_PG_HC_RAG)


def get_active_rag_pipeline_summary() -> Dict[str, Any]:
    """Return effective stage flags across all 5 CareAI dashboard chatbots."""
    full_on = is_pg_hc_rag_enabled()
    retrieval_mode = (
        "hybrid"
        if full_on
        else (settings.RAG_RETRIEVAL_MODE or "dense").strip().lower()
    )
    return {
        "pipeline_name": "E5_pg_hc_rag" if full_on else (settings.RAG_PIPELINE_CONFIG or "E1_baseline"),
        "pg_hc_rag_enabled": full_on,
        "retrieval_mode": retrieval_mode,
        "contextual_chunking": full_on or settings.RAG_ENABLE_CONTEXTUAL_CHUNKING,
        "query_normalization": full_on or settings.RAG_ENABLE_QUERY_NORMALIZATION,
        "parent_child": full_on or settings.RAG_ENABLE_PARENT_CHILD,
        "multi_query": full_on or settings.RAG_ENABLE_MULTI_QUERY,
        "hyde": bool(settings.RAG_ENABLE_HYDE),  # Explicitly opt-in only; off by default
        "reranking": full_on or settings.RAG_ENABLE_RERANKING,
        "crag": full_on or settings.RAG_ENABLE_CRAG,
        "claim_verification": full_on or settings.RAG_ENABLE_CLAIM_VERIFICATION,
        "telemetry_enabled": bool(settings.ENABLE_RAG_TELEMETRY),
    }
