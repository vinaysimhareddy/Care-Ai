"""RAG retrieval ranking metrics and deterministic grounding/faithfulness metrics."""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List

from app.evaluation.metrics.llm_metrics import (
    _token_char_cosine,
    is_abstention_response,
    normalize_text,
    tokenize,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_CITATION_TAG_RE = re.compile(r"\[S(\d+)\]")


def _unique_preserve_order(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def compute_precision_at_k(retrieved_doc_ids: List[str], expected_doc_ids: List[str], k: int) -> float:
    """Fraction of top-K retrieved items belonging to expected_doc_ids."""
    if not expected_doc_ids:
        return 1.0 if not retrieved_doc_ids[:k] else 0.0
    top_k = retrieved_doc_ids[:k]
    if not top_k:
        return 0.0
    expected_set = set(expected_doc_ids)
    hits = sum(1 for doc_id in top_k if doc_id in expected_set)
    return round(hits / len(top_k), 4)


def compute_recall_at_k(retrieved_doc_ids: List[str], expected_doc_ids: List[str], k: int) -> float:
    """Fraction of expected_doc_ids found in top-K unique retrieved doc IDs."""
    if not expected_doc_ids:
        return 1.0
    expected_set = set(expected_doc_ids)
    top_k_unique = set(retrieved_doc_ids[:k])
    hits = len(expected_set & top_k_unique)
    return round(hits / len(expected_set), 4)


def compute_mrr(retrieved_doc_ids: List[str], expected_doc_ids: List[str]) -> float:
    """Mean Reciprocal Rank of the first relevant retrieved item."""
    if not expected_doc_ids:
        return 1.0 if not retrieved_doc_ids else 0.0
    expected_set = set(expected_doc_ids)
    for rank, doc_id in enumerate(retrieved_doc_ids, start=1):
        if doc_id in expected_set:
            return round(1.0 / rank, 4)
    return 0.0


def compute_ndcg_at_k(retrieved_doc_ids: List[str], expected_doc_ids: List[str], k: int) -> float:
    """Binary-relevance Normalized Discounted Cumulative Gain @ K (deduplicated per doc ID)."""
    if not expected_doc_ids:
        return 1.0 if not retrieved_doc_ids[:k] else 0.0
    expected_set = set(expected_doc_ids)
    dedup = _unique_preserve_order(retrieved_doc_ids)[:k]
    dcg = 0.0
    for idx, doc_id in enumerate(dedup, start=1):
        rel = 1.0 if doc_id in expected_set else 0.0
        if rel > 0:
            dcg += rel / math.log2(idx + 1)
    ideal_hits = min(len(expected_set), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    if idcg == 0.0:
        return 0.0
    return round(dcg / idcg, 4)


def compute_hit_rate_at_k(retrieved_doc_ids: List[str], expected_doc_ids: List[str], k: int) -> float:
    """1.0 if at least one expected document appears in top-K, else 0.0."""
    if not expected_doc_ids:
        return 1.0 if not retrieved_doc_ids[:k] else 0.0
    return 1.0 if (set(expected_doc_ids) & set(retrieved_doc_ids[:k])) else 0.0


def compute_context_precision(
    retrieved_doc_ids: List[str],
    retrieved_contexts: List[str],
    expected_doc_ids: List[str],
    expected_context_snippets: List[str],
) -> float:
    """Average precision@rank over retrieved chunks that are relevant."""
    if not expected_doc_ids and not expected_context_snippets:
        return 1.0 if not retrieved_contexts else 0.0
    if not retrieved_contexts:
        return 0.0

    expected_set = set(expected_doc_ids)
    rel_flags: List[int] = []
    for idx, ctx in enumerate(retrieved_contexts):
        doc_id = retrieved_doc_ids[idx] if idx < len(retrieved_doc_ids) else ""
        norm_ctx = normalize_text(ctx)
        snippet_hit = any(normalize_text(s) in norm_ctx for s in expected_context_snippets if normalize_text(s))
        rel_flags.append(1 if (doc_id in expected_set or snippet_hit) else 0)

    precisions = [
        sum(rel_flags[: r + 1]) / (r + 1)
        for r, is_rel in enumerate(rel_flags)
        if is_rel == 1
    ]
    if not precisions:
        return 0.0
    return round(sum(precisions) / len(precisions), 4)


def compute_context_recall(
    retrieved_contexts: List[str],
    sql_context_text: str,
    expected_key_facts: List[str],
    expected_context_snippets: List[str],
    expected_abstain: bool,
) -> float:
    """Fraction of expected facts or snippets covered by retrieved RAG + authorized SQL context."""
    if expected_abstain:
        return 1.0
    targets = expected_context_snippets or expected_key_facts
    if not targets:
        return 1.0
    combined = normalize_text(" ".join(retrieved_contexts) + " " + (sql_context_text or ""))
    combined_tokens = set(tokenize(combined))
    hits = 0
    for target in targets:
        nt = normalize_text(target)
        if not nt:
            continue
        if nt in combined:
            hits += 1
        else:
            tt = tokenize(target)
            if tt and sum(1 for tok in tt if tok in combined_tokens) / len(tt) >= 0.70:
                hits += 1
    return round(hits / len(targets), 4)


def compute_context_relevancy(
    query: str,
    retrieved_contexts: List[str],
    expected_key_facts: List[str],
) -> float:
    """Signal-to-noise ratio: fraction of retrieved sentences relevant to query/expected facts."""
    if not retrieved_contexts:
        return 0.0
    query_tokens = {t for t in tokenize(query + " " + " ".join(expected_key_facts)) if len(t) > 2}
    if not query_tokens:
        return 0.0
    total_sents = 0
    rel_sents = 0
    for ctx in retrieved_contexts:
        for sent in _SENTENCE_SPLIT_RE.split(ctx or ""):
            stoks = set(tokenize(sent))
            if len(stoks) < 3:
                continue
            total_sents += 1
            if len(stoks & query_tokens) >= 2:
                rel_sents += 1
    if total_sents == 0:
        return 0.0
    return round(rel_sents / total_sents, 4)


def compute_faithfulness(
    *,
    response: str,
    retrieved_contexts: List[str],
    sql_context_text: str,
    expected_abstain: bool,
    rag_chunk_count: int,
) -> Dict[str, Any]:
    """
    Deterministic claim-level grounding and citation validity assessment.

    Returns faithfulness in [0, 1], valid citation counts, and unsupported claim ratio.
    """
    abstained = is_abstention_response(response)
    cited_indices = [int(m.group(1)) for m in _CITATION_TAG_RE.finditer(response or "")]
    valid_citations = [idx for idx in cited_indices if 1 <= idx <= rag_chunk_count]

    if expected_abstain:
        return {
            "faithfulness": 1.0 if abstained else 0.0,
            "citation_count": len(cited_indices),
            "valid_citation_count": len(valid_citations),
            "invalid_citation_count": len(cited_indices) - len(valid_citations),
        }

    if abstained:
        return {
            "faithfulness": 0.0,
            "citation_count": len(cited_indices),
            "valid_citation_count": len(valid_citations),
            "invalid_citation_count": len(cited_indices) - len(valid_citations),
        }

    grounding_pool = normalize_text(" ".join(retrieved_contexts) + " " + (sql_context_text or ""))
    grounding_tokens = {t for t in tokenize(grounding_pool) if len(t) >= 2}
    if not grounding_tokens:
        return {
            "faithfulness": 0.0,
            "citation_count": len(cited_indices),
            "valid_citation_count": len(valid_citations),
            "invalid_citation_count": len(cited_indices) - len(valid_citations),
        }

    # Extract citations across entire text, but strip deterministic "\n\nSources:" footer before claim grounding.
    body_text = re.split(r"\n+sources:\s*\n", response or "", maxsplit=1, flags=re.IGNORECASE)[0]
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(body_text) if len(tokenize(s)) >= 4]
    if not sentences:
        sentences = [body_text or response or ""]

    supported = 0
    for sent in sentences:
        # Remove citation tags before checking grounding content overlap
        cleaned = _CITATION_TAG_RE.sub("", sent)
        stoks = [t for t in tokenize(cleaned) if len(t) >= 2]
        if not stoks:
            supported += 1
            continue
        overlap_ratio = sum(1 for t in stoks if t in grounding_tokens) / len(stoks)
        # Check numbers separately so numeric hallucinations lower faithfulness strictly
        nums = re.findall(r"\b\d+(?:\.\d+)?\b", cleaned)
        nums_grounded = all(n in grounding_pool for n in nums) if nums else True
        if overlap_ratio >= 0.45 and nums_grounded:
            supported += 1

    base_score = supported / len(sentences)
    if cited_indices and len(valid_citations) < len(cited_indices):
        base_score *= 0.85  # Penalize invalid fabricated [S#] citation tags

    return {
        "faithfulness": round(base_score, 4),
        "citation_count": len(cited_indices),
        "valid_citation_count": len(valid_citations),
        "invalid_citation_count": len(cited_indices) - len(valid_citations),
    }


def compute_rag_metrics(
    *,
    query: str,
    response: str,
    retrieved_doc_ids: List[str],
    retrieved_contexts: List[str],
    sql_context_text: str,
    expected_doc_ids: List[str],
    expected_context_snippets: List[str],
    expected_key_facts: List[str],
    expected_abstain: bool,
) -> Dict[str, Any]:
    """Compute retrieval ranking and end-to-end RAG grounding metrics."""
    faith = compute_faithfulness(
        response=response,
        retrieved_contexts=retrieved_contexts,
        sql_context_text=sql_context_text,
        expected_abstain=expected_abstain,
        rag_chunk_count=len(retrieved_contexts),
    )
    ans_rel = (
        1.0
        if (expected_abstain and is_abstention_response(response))
        else 0.0
        if (expected_abstain and not is_abstention_response(response))
        else _token_char_cosine(query, response)
    )

    return {
        "precision_at_1": compute_precision_at_k(retrieved_doc_ids, expected_doc_ids, 1),
        "precision_at_3": compute_precision_at_k(retrieved_doc_ids, expected_doc_ids, 3),
        "precision_at_4": compute_precision_at_k(retrieved_doc_ids, expected_doc_ids, 4),
        "recall_at_1": compute_recall_at_k(retrieved_doc_ids, expected_doc_ids, 1),
        "recall_at_3": compute_recall_at_k(retrieved_doc_ids, expected_doc_ids, 3),
        "recall_at_4": compute_recall_at_k(retrieved_doc_ids, expected_doc_ids, 4),
        "mrr": compute_mrr(retrieved_doc_ids, expected_doc_ids),
        "ndcg_at_4": compute_ndcg_at_k(retrieved_doc_ids, expected_doc_ids, 4),
        "hit_rate_at_4": compute_hit_rate_at_k(retrieved_doc_ids, expected_doc_ids, 4),
        "context_precision": compute_context_precision(
            retrieved_doc_ids,
            retrieved_contexts,
            expected_doc_ids,
            expected_context_snippets,
        ),
        "context_recall": compute_context_recall(
            retrieved_contexts,
            sql_context_text,
            expected_key_facts,
            expected_context_snippets,
            expected_abstain,
        ),
        "context_relevancy": compute_context_relevancy(
            query, retrieved_contexts, expected_key_facts
        ),
        "faithfulness": faith["faithfulness"],
        "answer_relevancy": round(ans_rel, 4),
        "citation_count": faith["citation_count"],
        "valid_citation_count": faith["valid_citation_count"],
        "invalid_citation_count": faith["invalid_citation_count"],
    }
