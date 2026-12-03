"""Small-corpus, role-scoped RAG ingestion and retrieval services."""
import hashlib
import logging
import math
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Sequence

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.client import AIProviderUnavailableError, ai_client
from app.core.config import settings
from app.models.rag import KnowledgeChunk, KnowledgeSource
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.hybrid_retrieval import lexical_search_chunks, reciprocal_rank_fusion
from app.services.query_intelligence import (
    generate_hyde_query,
    generate_multi_queries,
    normalize_medical_query,
)

logger = logging.getLogger("healthcare.ai.rag")
_RAG_TELEMETRY_CTX: ContextVar[Dict[str, Any]] = ContextVar("careai_rag_service_telemetry", default={})

CHUNK_CHARACTERS = 1200
CHUNK_OVERLAP = 160
EMBEDDING_BATCH_SIZE = 16
MAX_RETRIEVAL_RESULTS = 4
MIN_COSINE_SIMILARITY = 0.42


@dataclass(frozen=True)
class RetrievedEvidence:
    source_key: str
    title: str
    citation: str
    section: str | None
    content: str
    score: float
    chunk_id: int | None = None
    allowed_roles: tuple[str, ...] = ()
    retrieval_channels: tuple[str, ...] = ("dense",)
    dense_score: float | None = None
    lexical_score: float | None = None


def _split_source(content: str) -> List[tuple[str | None, str]]:
    """Split markdown/plain text into bounded excerpts while retaining section headings."""
    sections: List[tuple[str | None, List[str]]] = []
    current_heading: str | None = None
    current_lines: List[str] = []

    for line in content.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line.strip())
        if heading:
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = heading.group(1).strip()[:255]
            current_lines = []
        elif line.strip():
            current_lines.append(line.strip())

    if current_lines:
        sections.append((current_heading, current_lines))
    if not sections and content.strip():
        sections.append((None, [content.strip()]))

    chunks: List[tuple[str | None, str]] = []
    for heading, lines in sections:
        text = "\n".join(lines)
        start = 0
        while start < len(text):
            end = min(start + CHUNK_CHARACTERS, len(text))
            if end < len(text):
                boundary = text.rfind("\n", start, end)
                if boundary <= start + CHUNK_CHARACTERS // 2:
                    boundary = text.rfind(" ", start, end)
                if boundary > start + CHUNK_CHARACTERS // 2:
                    end = boundary
            excerpt = text[start:end].strip()
            if excerpt:
                chunks.append((heading, excerpt))
            if end >= len(text):
                break
            start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if not left or len(left) != len(right):
        return -1.0
    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
    right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
    if not left_norm or not right_norm:
        return -1.0
    return dot / (left_norm * right_norm)


class RAGService:
    """Ingest admin-approved non-patient sources and retrieve only role-permitted chunks."""

    @staticmethod
    def _embed_batches(texts: Sequence[str], task_type: str) -> List[List[float]]:
        vectors: List[List[float]] = []
        for offset in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = list(texts[offset : offset + EMBEDDING_BATCH_SIZE])
            vectors.extend(ai_client.embed_texts(batch, task_type))
        return vectors

    def add_approved_source(
        self,
        db: Session,
        admin_user: User,
        request: KnowledgeSourceCreate,
        *,
        contextual_chunking: bool | None = None,
        parent_child: bool | None = None,
    ) -> tuple[KnowledgeSource, int, bool]:
        """Create an immutable versioned source; never overwrite or reactivate one."""
        if admin_user.role != UserRole.ADMIN or not admin_user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required.")

        normalized_content = request.content.replace("\r\n", "\n").strip()
        content_hash = hashlib.sha256(normalized_content.encode("utf-8")).hexdigest()
        existing = db.query(KnowledgeSource).filter(
            KnowledgeSource.source_key == request.source_key
        ).first()
        if existing:
            same_source = (
                existing.content_sha256 == content_hash
                and existing.title == request.title
                and existing.citation == request.citation
                and existing.approval_basis == request.approval_basis
                and existing.allowed_roles == [role.value for role in request.allowed_roles]
            )
            if same_source and existing.is_active:
                return existing, len(existing.chunks), False
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Knowledge source keys are immutable; use a new versioned source_key.",
            )

        use_contextual = (
            contextual_chunking
            if contextual_chunking is not None
            else (settings.RAG_ENABLE_CONTEXTUAL_CHUNKING or settings.ENABLE_PG_HC_RAG)
        )
        use_pc = (
            parent_child
            if parent_child is not None
            else (settings.RAG_ENABLE_PARENT_CHILD or settings.ENABLE_PG_HC_RAG)
        )

        role_values = [role.value for role in request.allowed_roles]
        if use_contextual or use_pc:
            from app.services.contextual_chunking import build_contextual_parent_child_chunks

            blueprints = build_contextual_parent_child_chunks(
                title=request.title,
                citation=request.citation,
                allowed_roles=role_values,
                content=normalized_content,
                include_parent_child=use_pc,
            )
            if not blueprints:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Source text is empty.")
            texts_to_embed = [bp.indexed_text if use_contextual else bp.content for bp in blueprints]
        else:
            sections = _split_source(normalized_content)
            if not sections:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Source text is empty.")
            blueprints = []
            texts_to_embed = [chunk for _, chunk in sections]

        try:
            vectors = self._embed_batches(texts_to_embed, "RETRIEVAL_DOCUMENT")
        except AIProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini embeddings are unavailable; the source was not stored.",
            ) from exc
        except Exception as exc:
            logger.warning("Knowledge source embedding failed (%s).", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Knowledge source embeddings could not be generated.",
            ) from exc

        if len(vectors) != len(texts_to_embed):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The embedding provider returned an incomplete response.",
            )

        source = KnowledgeSource(
            source_key=request.source_key,
            title=request.title,
            citation=request.citation,
            approval_basis=request.approval_basis,
            content_sha256=content_hash,
            allowed_roles=role_values,
            approved_by_user_id=admin_user.id,
            is_active=True,
        )
        if blueprints:
            source.chunks = [
                KnowledgeChunk(
                    chunk_index=bp.chunk_index,
                    parent_chunk_index=bp.parent_chunk_index,
                    chunk_role=bp.chunk_role,
                    section=bp.section,
                    context_prefix=bp.context_prefix if use_contextual else None,
                    content=bp.content,
                    embedding=vector,
                    embedding_model=settings.RAG_EMBEDDING_MODEL,
                )
                for bp, vector in zip(blueprints, vectors)
            ]
        else:
            source.chunks = [
                KnowledgeChunk(
                    chunk_index=index,
                    chunk_role="standard",
                    section=section,
                    content=chunk,
                    embedding=vector,
                    embedding_model=settings.RAG_EMBEDDING_MODEL,
                )
                for index, ((section, chunk), vector) in enumerate(zip(sections, vectors))
            ]
        db.add(source)
        try:
            db.commit()
            db.refresh(source)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A knowledge source with this source_key already exists.",
            ) from exc
        except Exception:
            db.rollback()
            raise
        return source, len(source.chunks), True

    @staticmethod
    def list_sources(db: Session) -> List[tuple[KnowledgeSource, int]]:
        sources = db.query(KnowledgeSource).order_by(KnowledgeSource.created_at.desc()).all()
        return [(source, len(source.chunks)) for source in sources]

    @staticmethod
    def deactivate_source(
        db: Session, admin_user: User, source_key: str
    ) -> KnowledgeSource:
        if admin_user.role != UserRole.ADMIN or not admin_user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required.")
        source = db.query(KnowledgeSource).filter(
            KnowledgeSource.source_key == source_key
        ).first()
        if source is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge source not found.")
        if source.is_active:
            source.is_active = False
            source.deactivated_by_user_id = admin_user.id
            source.deactivated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(source)
        return source

    def get_last_retrieval_telemetry(self) -> Dict[str, Any]:
        """Return non-PHI timing and chunk identifier metadata from the most recent retrieve call."""
        return dict(_RAG_TELEMETRY_CTX.get() or {})

    def retrieve(
        self,
        db: Session,
        user: User,
        query_text: str,
        limit: int = MAX_RETRIEVAL_RESULTS,
        retrieval_mode: str | None = None,
        candidate_pool_k: int = 12,
        use_query_normalization: bool | None = None,
        use_parent_child: bool | None = None,
        use_multi_query: bool | None = None,
        use_hyde: bool | None = None,
        use_reranking: bool | None = None,
        use_crag: bool | None = None,
        has_live_sql_context: bool = False,
        sql_context_text: str = "",
        _is_retry: bool = False,
    ) -> List[RetrievedEvidence]:
        """Filter allowed source IDs before loading or ranking any chunk content."""
        t_start = time.perf_counter()
        active_mode = (
            retrieval_mode
            or ("hybrid" if settings.ENABLE_PG_HC_RAG else settings.RAG_RETRIEVAL_MODE)
            or "dense"
        ).strip().lower()
        enable_norm = (
            use_query_normalization
            if use_query_normalization is not None
            else (settings.RAG_ENABLE_QUERY_NORMALIZATION or settings.ENABLE_PG_HC_RAG)
        )
        enable_pc = (
            use_parent_child
            if use_parent_child is not None
            else (settings.RAG_ENABLE_PARENT_CHILD or settings.ENABLE_PG_HC_RAG)
        )
        enable_mq = (
            use_multi_query
            if use_multi_query is not None
            else (settings.RAG_ENABLE_MULTI_QUERY or settings.ENABLE_PG_HC_RAG)
        )
        enable_hyde = use_hyde if use_hyde is not None else settings.RAG_ENABLE_HYDE
        enable_rerank = (
            use_reranking
            if use_reranking is not None
            else (settings.RAG_ENABLE_RERANKING or settings.ENABLE_PG_HC_RAG)
        )
        enable_crag = (
            use_crag
            if use_crag is not None
            else (settings.RAG_ENABLE_CRAG or settings.ENABLE_PG_HC_RAG)
        )

        _RAG_TELEMETRY_CTX.set(
            {
                "retrieval_ms": 0.0,
                "embedding_ms": 0.0,
                "retrieval_mode": active_mode,
                "crag_status": None,
                "crag_reason": None,
                "crag_should_abstain": False,
                "injection_detected": False,
                "chunks_meta": [],
            }
        )
        if active_mode == "none":
            return []

        if enable_crag:
            from app.services.rerank_and_crag import detect_prompt_injection

            if detect_prompt_injection(query_text):
                _RAG_TELEMETRY_CTX.set(
                    {
                        "retrieval_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                        "embedding_ms": 0.0,
                        "retrieval_mode": active_mode,
                        "crag_status": "INSUFFICIENT",
                        "crag_reason": "prompt_injection_detected",
                        "crag_should_abstain": True,
                        "injection_detected": True,
                        "chunks_meta": [],
                    }
                )
                return []

        role_value = user.role.value if isinstance(user.role, UserRole) else str(getattr(user, "role", "") or "")
        if not role_value or not query_text.strip():
            return []
        allowed_sources = db.query(
            KnowledgeSource.id, KnowledgeSource.allowed_roles
        ).filter(KnowledgeSource.is_active.is_(True)).all()
        role_key = role_value
        allowed_ids = [
            source_id
            for source_id, roles in allowed_sources
            if isinstance(roles, list) and role_key in roles
        ]
        if not allowed_ids:
            return []

        all_chunks = (
            db.query(KnowledgeChunk, KnowledgeSource)
            .join(KnowledgeSource, KnowledgeSource.id == KnowledgeChunk.source_id)
            .filter(
                KnowledgeChunk.source_id.in_(allowed_ids),
                KnowledgeSource.is_active.is_(True),
            )
            .all()
        )
        if not all_chunks:
            return []

        # Build parent index lookup for hierarchical resolution while searching child/standard leaves
        parent_lookup: Dict[tuple[int, int], tuple[KnowledgeChunk, KnowledgeSource]] = {}
        search_chunks: List[tuple[KnowledgeChunk, KnowledgeSource]] = []
        for chunk, source in all_chunks:
            c_role = getattr(chunk, "chunk_role", "standard") or "standard"
            if c_role == "parent":
                parent_lookup[(chunk.source_id, chunk.chunk_index)] = (chunk, source)
            if enable_pc:
                if c_role in ("child", "standard"):
                    search_chunks.append((chunk, source))
            elif c_role in ("standard", "parent"):
                search_chunks.append((chunk, source))
        if not search_chunks:
            search_chunks = list(all_chunks)

        # Build query variants (always keeping original first)
        if enable_mq:
            query_variants = generate_multi_queries(query_text.strip(), max_queries=3, use_llm=False)
        elif enable_norm:
            query_variants = normalize_medical_query(query_text.strip()).query_variants
        else:
            query_variants = [query_text.strip()]

        if enable_hyde:
            hyde_hint = generate_hyde_query(query_text.strip(), enabled=True)
            if hyde_hint:
                query_variants.append(hyde_hint)

        # Dense channel across query variants in ONE batched embedding call
        dense_candidates: List[tuple[KnowledgeChunk, KnowledgeSource, float]] = []
        emb_ms = 0.0
        if active_mode in ("dense", "hybrid"):
            t_emb0 = time.perf_counter()
            try:
                query_vectors = ai_client.embed_texts(query_variants, "RETRIEVAL_QUERY")
                emb_ms = round((time.perf_counter() - t_emb0) * 1000.0, 2)
                for chunk, source in search_chunks:
                    if chunk.embedding_model != settings.RAG_EMBEDDING_MODEL:
                        continue
                    best_score = max(
                        _cosine_similarity(qv, chunk.embedding or []) for qv in query_vectors
                    )
                    if best_score >= MIN_COSINE_SIMILARITY:
                        dense_candidates.append((chunk, source, best_score))
                dense_candidates.sort(key=lambda item: item[2], reverse=True)
            except AIProviderUnavailableError:
                logger.info("RAG query embedding unavailable during %s retrieval.", active_mode)
                if active_mode == "dense":
                    return []
            except Exception as exc:
                logger.warning("RAG query embedding failed (%s).", type(exc).__name__)
                if active_mode == "dense":
                    return []

        def _expand_to_parent(
            chunk: KnowledgeChunk, source: KnowledgeSource
        ) -> tuple[KnowledgeChunk, KnowledgeSource]:
            if enable_pc and getattr(chunk, "parent_chunk_index", None) is not None:
                parent_pair = parent_lookup.get((chunk.source_id, int(chunk.parent_chunk_index)))
                if parent_pair is not None:
                    return parent_pair
            return chunk, source

        if active_mode == "dense":
            final: List[RetrievedEvidence] = []
            seen_resolved_ids = set()
            max_items = (
                max(1, min(candidate_pool_k, 12))
                if enable_rerank
                else max(1, min(limit, MAX_RETRIEVAL_RESULTS))
            )
            for chunk, source, score in dense_candidates:
                res_chunk, res_source = _expand_to_parent(chunk, source)
                if res_chunk.id in seen_resolved_ids:
                    continue
                seen_resolved_ids.add(res_chunk.id)
                final.append(
                    RetrievedEvidence(
                        source_key=res_source.source_key,
                        title=res_source.title,
                        citation=res_source.citation,
                        section=res_chunk.section,
                        content=res_chunk.content,
                        score=score,
                        chunk_id=res_chunk.id,
                        allowed_roles=tuple(str(r) for r in (res_source.allowed_roles or [])),
                        retrieval_channels=("dense",),
                        dense_score=score,
                        lexical_score=None,
                    )
                )
                if len(final) >= max_items:
                    break
        else:
            # Hybrid (dense + PostgreSQL FTS / SQLite BM25) fused with RRF
            dense_pool = dense_candidates[: max(1, candidate_pool_k)]
            if active_mode == "fts":
                dense_pool = []

            lex_best_by_cid: Dict[int, tuple[KnowledgeChunk, KnowledgeSource, float, int]] = {}
            for q_variant in query_variants:
                lex_hits = lexical_search_chunks(
                    db,
                    allowed_ids=allowed_ids,
                    preloaded_chunks=search_chunks,
                    query_text=q_variant,
                    candidate_limit=max(1, candidate_pool_k),
                )
                for chunk, source, l_score, hits in lex_hits:
                    prev = lex_best_by_cid.get(chunk.id)
                    if prev is None or l_score > prev[2]:
                        lex_best_by_cid[chunk.id] = (chunk, source, l_score, hits)
            lex_pool = sorted(
                lex_best_by_cid.values(), key=lambda item: (item[2], item[3]), reverse=True
            )[: max(1, candidate_pool_k)]

            chunk_map: Dict[int, tuple[KnowledgeChunk, KnowledgeSource]] = {}
            dense_scores: Dict[int, float] = {}
            lex_scores: Dict[int, float] = {}
            for chunk, source, d_score in dense_pool:
                chunk_map[chunk.id] = (chunk, source)
                dense_scores[chunk.id] = d_score
            for chunk, source, l_score, _hits in lex_pool:
                chunk_map[chunk.id] = (chunk, source)
                lex_scores[chunk.id] = l_score

            fused = reciprocal_rank_fusion(
                [chunk.id for chunk, _src, _sc in dense_pool],
                [chunk.id for chunk, _src, _sc, _hits in lex_pool],
            )
            final = []
            seen_resolved_ids = set()
            max_items = (
                max(1, min(candidate_pool_k, 12))
                if enable_rerank
                else max(1, min(limit, candidate_pool_k))
            )
            for cid, rrf_score in fused:
                chunk, source = chunk_map[cid]
                res_chunk, res_source = _expand_to_parent(chunk, source)
                if res_chunk.id in seen_resolved_ids:
                    continue
                seen_resolved_ids.add(res_chunk.id)
                channels = tuple(
                    ch
                    for ch, present in (("dense", cid in dense_scores), ("fts", cid in lex_scores))
                    if present
                )
                final.append(
                    RetrievedEvidence(
                        source_key=res_source.source_key,
                        title=res_source.title,
                        citation=res_source.citation,
                        section=res_chunk.section,
                        content=res_chunk.content,
                        score=rrf_score,
                        chunk_id=res_chunk.id,
                        allowed_roles=tuple(str(r) for r in (res_source.allowed_roles or [])),
                        retrieval_channels=channels,
                        dense_score=dense_scores.get(cid),
                        lexical_score=lex_scores.get(cid),
                    )
                )
                if len(final) >= max_items:
                    break

        if enable_rerank and final:
            from app.services.rerank_and_crag import rerank_evidence

            final = rerank_evidence(
                query_text,
                final,
                top_k=max(1, min(limit, MAX_RETRIEVAL_RESULTS)),
            )

        crag_status = None
        crag_reason = None
        crag_abstain = False
        if enable_crag:
            from app.services.rerank_and_crag import evaluate_crag_sufficiency

            crag = evaluate_crag_sufficiency(
                query_text,
                final,
                sql_context_text=sql_context_text,
                has_live_sql_context=has_live_sql_context,
            )
            if crag.status == "AMBIGUOUS" and crag.should_retry_reformulation and not enable_mq and not _is_retry:
                return self.retrieve(
                    db,
                    user,
                    query_text,
                    limit=limit,
                    retrieval_mode=active_mode,
                    candidate_pool_k=candidate_pool_k,
                    use_query_normalization=True,
                    use_parent_child=enable_pc,
                    use_multi_query=True,
                    use_hyde=enable_hyde,
                    use_reranking=enable_rerank,
                    use_crag=True,
                    has_live_sql_context=has_live_sql_context,
                    sql_context_text=sql_context_text,
                    _is_retry=True,
                )
            crag_status = crag.status
            crag_reason = crag.reason
            crag_abstain = crag.should_abstain
            if crag.should_abstain:
                final = []

        retrieval_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        _RAG_TELEMETRY_CTX.set(
            {
                "retrieval_ms": retrieval_ms,
                "embedding_ms": emb_ms,
                "retrieval_mode": active_mode,
                "crag_status": crag_status,
                "crag_reason": crag_reason,
                "crag_should_abstain": crag_abstain,
                "injection_detected": False,
                "chunks_meta": [
                    {"chunk_id": ev.chunk_id, "source_key": ev.source_key, "score": ev.score}
                    for ev in final
                ],
            }
        )
        return final
        return final


rag_service = RAGService()
