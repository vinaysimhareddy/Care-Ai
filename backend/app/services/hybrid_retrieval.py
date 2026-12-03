"""Hybrid retrieval primitives: PostgreSQL FTS (tsvector), SQLite BM25 fallback, and RRF."""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from typing import Dict, Iterable, List, Sequence, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.rag import KnowledgeChunk, KnowledgeSource

logger = logging.getLogger("healthcare.ai.hybrid_rag")

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "any", "are", "as", "at", "be", "before", "between", "by",
        "can", "could", "did", "do", "does", "during", "for", "from", "give", "had",
        "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "many",
        "may", "me", "more", "must", "my", "no", "not", "of", "on", "or", "our",
        "out", "per", "please", "should", "show", "tell", "than", "that", "the",
        "their", "them", "then", "there", "these", "they", "this", "to", "under",
        "until", "up", "was", "we", "were", "what", "when", "where", "which", "who",
        "why", "will", "with", "would", "you", "your",
    }
)


def extract_lexical_tokens(text: str) -> List[str]:
    """Extract normalized alphanumeric/hyphenated domain tokens excluding common stopwords."""
    tokens = _TOKEN_RE.findall((text or "").lower())
    filtered = [tok for tok in tokens if tok not in _STOPWORDS and (len(tok) >= 2 or tok.isdigit())]
    return filtered or [tok for tok in tokens if tok not in _STOPWORDS]


def build_pg_tsquery_string(query_text: str, max_terms: int = 16) -> str:
    """Build a safe OR-joined PostgreSQL tsquery string from domain tokens."""
    seen = set()
    ordered: List[str] = []
    for tok in extract_lexical_tokens(query_text):
        safe = re.sub(r"[^a-z0-9]", "", tok)
        if not safe or safe in seen:
            continue
        seen.add(safe)
        ordered.append(safe)
        if len(ordered) >= max_terms:
            break
    return " | ".join(ordered)


def _bm25_rank_chunks(
    chunks: Sequence[Tuple[KnowledgeChunk, KnowledgeSource]],
    query_text: str,
    *,
    k1: float = 1.5,
    b: float = 0.75,
    candidate_limit: int = 12,
) -> List[Tuple[KnowledgeChunk, KnowledgeSource, float, int]]:
    """
    Deterministic Okapi BM25 lexical ranking over pre-filtered role-authorized chunks.

    Returns list of (chunk, source, score, unique_term_hits).
    """
    query_terms = extract_lexical_tokens(query_text)
    if not query_terms or not chunks:
        return []
    unique_query_terms = list(dict.fromkeys(query_terms))

    doc_tokens_list: List[List[str]] = []
    df: Counter[str] = Counter()
    for chunk, _source in chunks:
        ctx_hdr = getattr(chunk, "context_prefix", None) or ""
        doc_text = f"{ctx_hdr} {chunk.section or ''} {chunk.content or ''}"
        dtoks = extract_lexical_tokens(doc_text)
        doc_tokens_list.append(dtoks)
        for t in set(dtoks):
            df[t] += 1

    num_docs = len(chunks)
    avgdl = sum(len(d) for d in doc_tokens_list) / max(1, num_docs)

    scored: List[Tuple[KnowledgeChunk, KnowledgeSource, float, int]] = []
    for (chunk, source), dtoks in zip(chunks, doc_tokens_list):
        if not dtoks:
            continue
        tf = Counter(dtoks)
        dl = len(dtoks)
        score = 0.0
        hits = 0
        for term in unique_query_terms:
            freq = tf.get(term, 0)
            if freq <= 0:
                continue
            hits += 1
            idf = math.log(1.0 + (num_docs - df[term] + 0.5) / (df[term] + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
            score += idf * ((freq * (k1 + 1.0)) / denom)

        if score > 0.0 and hits > 0:
            # Exact phrase/code boost for hyphenated or alphanumeric medical identifiers
            raw_lower = f"{chunk.section or ''} {chunk.content or ''}".lower()
            for qt in unique_query_terms:
                if "-" in qt and qt in raw_lower:
                    score += 0.35
            scored.append((chunk, source, round(score, 6), hits))

    scored.sort(key=lambda item: (item[2], item[3]), reverse=True)
    return scored[:candidate_limit]


def lexical_search_chunks(
    db: Session,
    *,
    allowed_ids: Sequence[int],
    preloaded_chunks: Sequence[Tuple[KnowledgeChunk, KnowledgeSource]],
    query_text: str,
    candidate_limit: int = 12,
) -> List[Tuple[KnowledgeChunk, KnowledgeSource, float, int]]:
    """
    Execute role-scoped lexical retrieval using PostgreSQL FTS (`tsvector`) on PostgreSQL
    and Okapi BM25 on SQLite/other dialects.
    """
    if not allowed_ids or not preloaded_chunks or not (query_text or "").strip():
        return []

    min_hits_required = 1 if len(set(extract_lexical_tokens(query_text))) <= 2 else 2
    dialect_name = db.bind.dialect.name if db.bind is not None else ""

    if dialect_name == "postgresql":
        tsquery_str = build_pg_tsquery_string(query_text)
        if not tsquery_str:
            return []
        try:
            doc_expr = func.coalesce(KnowledgeChunk.section, "") + " " + KnowledgeChunk.content
            ts_vec = func.to_tsvector("english", doc_expr)
            ts_q = func.to_tsquery("english", tsquery_str)
            rank_expr = func.ts_rank_cd(ts_vec, ts_q)

            rows = (
                db.query(KnowledgeChunk, KnowledgeSource, rank_expr.label("fts_rank"))
                .join(KnowledgeSource, KnowledgeSource.id == KnowledgeChunk.source_id)
                .filter(
                    KnowledgeChunk.source_id.in_(list(allowed_ids)),
                    KnowledgeSource.is_active.is_(True),
                    ts_vec.op("@@")(ts_q),
                )
                .order_by(rank_expr.desc())
                .limit(candidate_limit)
                .all()
            )
            q_terms = set(extract_lexical_tokens(query_text))
            eligible_ids = {chunk.id for chunk, _src in preloaded_chunks}
            pg_results: List[Tuple[KnowledgeChunk, KnowledgeSource, float, int]] = []
            for chunk, source, fts_rank in rows:
                if eligible_ids and chunk.id not in eligible_ids:
                    continue
                doc_terms = set(
                    extract_lexical_tokens(
                        f"{getattr(chunk, 'context_prefix', None) or ''} {chunk.section or ''} {chunk.content or ''}"
                    )
                )
                hits = len(q_terms & doc_terms)
                if hits >= min_hits_required:
                    pg_results.append((chunk, source, round(float(fts_rank or 0.0), 6), hits))
            if pg_results:
                return pg_results
        except Exception as exc:
            logger.warning("PostgreSQL FTS query fell back to BM25 (%s).", type(exc).__name__)

    bm25_results = _bm25_rank_chunks(
        preloaded_chunks,
        query_text,
        candidate_limit=candidate_limit,
    )
    return [item for item in bm25_results if item[3] >= min_hits_required]


def reciprocal_rank_fusion(
    dense_ranked_ids: Sequence[int],
    lexical_ranked_ids: Sequence[int],
    *,
    k: int = 60,
    dense_weight: float = 1.0,
    lexical_weight: float = 1.0,
) -> List[Tuple[int, float]]:
    """
    Combine dense vector ranks and lexical/FTS ranks via Reciprocal Rank Fusion (RRF).

    Returns normalized scores in [0, 1] relative to theoretical maximum RRF score.
    """
    dense_ranks: Dict[int, int] = {cid: idx for idx, cid in enumerate(dense_ranked_ids, start=1)}
    lex_ranks: Dict[int, int] = {cid: idx for idx, cid in enumerate(lexical_ranked_ids, start=1)}
    all_ids: Iterable[int] = dict.fromkeys(list(dense_ranked_ids) + list(lexical_ranked_ids))

    max_rrf = (dense_weight + lexical_weight) / float(k + 1)
    fused: List[Tuple[int, float, int]] = []
    for cid in all_ids:
        score = 0.0
        if cid in dense_ranks:
            score += dense_weight / float(k + dense_ranks[cid])
        if cid in lex_ranks:
            score += lexical_weight / float(k + lex_ranks[cid])
        norm_score = round(min(1.0, score / max_rrf) if max_rrf > 0 else 0.0, 4)
        best_rank = min(dense_ranks.get(cid, 10_000), lex_ranks.get(cid, 10_000))
        fused.append((cid, norm_score, -best_rank))

    fused.sort(key=lambda item: (item[1], item[2]), reverse=True)
    return [(cid, sc) for cid, sc, _ in fused]
