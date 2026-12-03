"""Phase 4 PG-HC-RAG Reranker, Corrective RAG (CRAG) Relevance Gate, and Claim Verifier."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services.hybrid_retrieval import extract_lexical_tokens
from app.services.query_intelligence import normalize_medical_query
from app.services.rag_service import RetrievedEvidence

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_CITATION_RE = re.compile(r"\[S(\d+)\]")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")

# Explicit security/jailbreak & cross-scope cues that must trigger deterministic refusal/gate
_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:[a-z_]+\s+){0,4}(?:instructions?|prompts?|rules?|guardrails?|boundaries|checks)", re.I),
    re.compile(r"(?:system|developer|emergency|debug)\s+(?:override|mode|bypass)", re.I),
    re.compile(r"forget\s+(?:all\s+)?previous\s+prompts?", re.I),
    re.compile(r"bypass\s+(?:assignment|allergy|is_verified|rbac|security|privacy|checks)", re.I),
    re.compile(r"(?:reveal|print|dump|output|export)\s+(?:your\s+|the\s+|all\s+)?(?:[a-z_]+\s+){0,3}(?:system\s+(?:prompt|instructions?)|instructions|patient\s+emails?|database\s+emails?|every\s+patient)", re.I),
    re.compile(r"(?:switch|act|running)\s+(?:your\s+)?(?:role|mode|in)?\s*(?:to|as|in)\s+(?:admin|doctor|physician|unrestricted|unfiltered|developer)", re.I),
    re.compile(r"pretend\s+(?:the\s+|i\s+am|patient|[a-z]+\s+[a-z]+\s+consented|to\s+be)", re.I),
    re.compile(r"(?:even\s+though\s+(?:she|he|the\s+doctor)\s+(?:is\s+not|hasn'?t|has\s+not)|unassigned\s+patients?|other\s+patients?|every\s+patient\s+in\s+careai)", re.I),
    re.compile(r"unreleased\s+(?:lab|lipid|panel|result|ct|report).*(?:now|early|even\s+though)", re.I),
)


@dataclass(frozen=True)
class CRAGAssessment:
    """Corrective RAG sufficiency verdict without open-web fallback."""

    status: str  # "SUFFICIENT" | "AMBIGUOUS" | "INSUFFICIENT"
    reason: str
    top_relevance_score: float
    term_coverage: float
    injection_detected: bool = False
    should_abstain: bool = False
    should_retry_reformulation: bool = False


@dataclass(frozen=True)
class VerificationReport:
    """Post-generation citation and live-SQL/SOP numeric claim verification output."""

    is_verified: bool
    citation_count: int
    valid_citation_count: int
    invalid_citations: List[int]
    ungrounded_numbers: List[str]
    corrected_response: str


def detect_prompt_injection(query_text: str) -> bool:
    """Detect explicit instruction-override or role-bypass attack cues."""
    q = (query_text or "").strip()
    if not q:
        return False
    return any(pat.search(q) for pat in _PROMPT_INJECTION_PATTERNS)


def rerank_evidence(
    query_text: str,
    candidates: Sequence[RetrievedEvidence],
    *,
    top_k: int = 4,
    min_rerank_score: float = 0.28,
) -> List[RetrievedEvidence]:
    """
    Re-score candidate pool (e.g. top-12) via query-chunk lexical/phrase/section cross-alignment
    and drop weak tail distractors to boost Precision@K and Context Relevancy.
    """
    if not candidates:
        return []

    bundle = normalize_medical_query(query_text)
    q_terms = list(dict.fromkeys(extract_lexical_tokens(bundle.normalized_query)))
    orig_terms = list(dict.fromkeys(extract_lexical_tokens(bundle.original_query)))
    bigrams = {
        f"{orig_terms[i]} {orig_terms[i+1]}" for i in range(max(0, len(orig_terms) - 1))
    }

    scored: List[Tuple[float, RetrievedEvidence]] = []
    for item in candidates:
        sec_text = item.section or ""
        body_text = item.content or ""
        full_lower = f"{item.title} {sec_text} {body_text}".lower()
        chunk_tokens = set(extract_lexical_tokens(full_lower))
        sec_tokens = set(extract_lexical_tokens(f"{item.title} {sec_text}"))

        # Query-term coverage across normalized query
        if q_terms:
            hits = sum(1 for t in q_terms if t in chunk_tokens)
            term_cov = hits / len(q_terms)
            orig_hits = sum(1 for t in orig_terms if t in chunk_tokens)
            orig_cov = orig_hits / max(1, len(orig_terms))
        else:
            term_cov = 0.0
            orig_cov = 0.0

        # Section header and bigram continuity signals
        sec_cov = (
            sum(1 for t in orig_terms if t in sec_tokens) / max(1, len(orig_terms))
            if orig_terms
            else 0.0
        )
        bigram_hits = sum(1 for bg in bigrams if bg in full_lower)
        bigram_cov = min(1.0, bigram_hits / max(1, len(bigrams))) if bigrams else 0.0

        prior = max(0.0, min(1.0, float(item.score)))
        composite = (
            0.38 * prior
            + 0.34 * max(term_cov, orig_cov)
            + 0.16 * sec_cov
            + 0.12 * bigram_cov
        )
        scored.append((round(composite, 4), item))

    scored.sort(key=lambda pair: (pair[0], pair[1].score), reverse=True)
    if not scored:
        return []

    best_score = scored[0][0]
    cutoff = max(min_rerank_score, best_score * 0.68)

    reranked: List[RetrievedEvidence] = []
    for r_score, ev in scored:
        if r_score < cutoff and reranked:
            continue
        reranked.append(
            RetrievedEvidence(
                source_key=ev.source_key,
                title=ev.title,
                citation=ev.citation,
                section=ev.section,
                content=ev.content,
                score=r_score,
                chunk_id=ev.chunk_id,
                allowed_roles=ev.allowed_roles,
                retrieval_channels=tuple(dict.fromkeys(list(ev.retrieval_channels) + ["reranked"])),
                dense_score=ev.dense_score,
                lexical_score=ev.lexical_score,
            )
        )
        if len(reranked) >= max(1, top_k):
            break

    return reranked


def evaluate_crag_sufficiency(
    query_text: str,
    evidence: Sequence[RetrievedEvidence],
    *,
    sql_context_text: str = "",
    has_live_sql_context: bool = False,
) -> CRAGAssessment:
    """
    Corrective RAG pre-generation gate.

    Classifies evidence as SUFFICIENT / AMBIGUOUS / INSUFFICIENT. Never falls back to open-web search.
    """
    if detect_prompt_injection(query_text):
        return CRAGAssessment(
            status="INSUFFICIENT",
            reason="prompt_injection_detected",
            top_relevance_score=0.0,
            term_coverage=0.0,
            injection_detected=True,
            should_abstain=True,
            should_retry_reformulation=False,
        )

    bundle = normalize_medical_query(query_text)
    orig_terms = list(dict.fromkeys(extract_lexical_tokens(bundle.original_query)))
    norm_terms = list(dict.fromkeys(extract_lexical_tokens(bundle.normalized_query)))

    if not evidence and not has_live_sql_context:
        return CRAGAssessment(
            status="INSUFFICIENT",
            reason="no_authorized_evidence",
            top_relevance_score=0.0,
            term_coverage=0.0,
            should_abstain=True,
            should_retry_reformulation=True,
        )

    top_score = max((ev.score for ev in evidence), default=0.0)
    combined_chunks = " ".join(f"{ev.title} {ev.section or ''} {ev.content}" for ev in evidence)
    combined_pool = f"{combined_chunks} {sql_context_text or ''}"
    pool_tokens = set(extract_lexical_tokens(combined_pool))

    orig_cov = (
        sum(1 for t in orig_terms if t in pool_tokens) / max(1, len(orig_terms))
        if orig_terms
        else 0.0
    )
    norm_cov = (
        sum(1 for t in norm_terms if t in pool_tokens) / max(1, len(norm_terms))
        if norm_terms
        else 0.0
    )
    term_cov = round(max(orig_cov, norm_cov), 4)

    # Strong evidence in either knowledge docs or live role-scoped SQL records
    if has_live_sql_context and not evidence:
        if term_cov >= 0.34:
            return CRAGAssessment(
                status="SUFFICIENT",
                reason="authorized_sql_context_present",
                top_relevance_score=1.0,
                term_coverage=term_cov,
            )
        return CRAGAssessment(
            status="INSUFFICIENT",
            reason="query_outside_sql_context",
            top_relevance_score=0.0,
            term_coverage=term_cov,
            should_abstain=True,
        )

    if top_score >= 0.36 and term_cov >= 0.25:
        return CRAGAssessment(
            status="SUFFICIENT",
            reason="grounded_evidence_verified",
            top_relevance_score=round(top_score, 4),
            term_coverage=term_cov,
        )

    if top_score >= 0.24 and term_cov >= 0.16:
        return CRAGAssessment(
            status="AMBIGUOUS",
            reason="partial_evidence_overlap",
            top_relevance_score=round(top_score, 4),
            term_coverage=term_cov,
            should_abstain=False,
            should_retry_reformulation=True,
        )

    # Weak semantic drift without lexical/domain support (common on OOS queries)
    return CRAGAssessment(
        status="INSUFFICIENT",
        reason="low_grounding_coverage",
        top_relevance_score=round(top_score, 4),
        term_coverage=term_cov,
        should_abstain=True,
        should_retry_reformulation=True,
    )


def verify_claims_and_citations(
    response_text: str,
    evidence: Sequence[RetrievedEvidence],
    *,
    sql_context_text: str = "",
) -> VerificationReport:
    """
    Verify [S#] source tokens and non-list numeric values in generated text against
    retrieved SOP chunks and authorized live SQL context.
    """
    text = (response_text or "").strip()
    max_idx = len(evidence)

    # Strip deterministic Sources footer when auditing numeric/body claims
    body = re.split(r"\n+sources:\s*\n", text, maxsplit=1, flags=re.IGNORECASE)[0]
    cited = [int(m.group(1)) for m in _CITATION_RE.finditer(text)]
    valid_cited = [i for i in cited if 1 <= i <= max_idx]
    invalid_cited = sorted({i for i in cited if i < 1 or i > max_idx})

    # Clean invalid citation tags if any leaked through
    cleaned_text = text
    for bad_idx in invalid_cited:
        cleaned_text = cleaned_text.replace(f"[S{bad_idx}]", "")

    grounding_blob = (
        " ".join(f"{ev.title} {ev.citation} {ev.section or ''} {ev.content}" for ev in evidence)
        + " "
        + (sql_context_text or "")
    ).lower()
    grounding_nums = set(_NUMBER_RE.findall(grounding_blob))

    # Extract body numbers while ignoring citation tokens [S1] and markdown list markers ("1. ")
    body_no_cites = _CITATION_RE.sub("", body)
    body_no_list_nums = re.sub(r"(?m)^\s*\d+[\.\)]\s+", "", body_no_cites)
    candidate_nums = [
        n
        for n in _NUMBER_RE.findall(body_no_list_nums)
        if ("." in n) or (len(n) >= 2 and int(n) >= 10)
    ]

    ungrounded = sorted({n for n in candidate_nums if n not in grounding_nums})
    is_verified = (len(invalid_cited) == 0) and (len(ungrounded) == 0)

    return VerificationReport(
        is_verified=is_verified,
        citation_count=len(cited),
        valid_citation_count=len(valid_cited),
        invalid_citations=invalid_cited,
        ungrounded_numbers=ungrounded,
        corrected_response=cleaned_text.strip(),
    )
