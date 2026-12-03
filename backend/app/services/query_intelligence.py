"""Clinical query normalization, safe terminology expansion, and multi-query generation."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("healthcare.ai.query_intelligence")

# Curated, strictly unambiguous CareAI clinical & operational abbreviations.
# Ambiguous codes (e.g. "MS", "PE", "OD", "CA", "ER") are intentionally omitted unless contextually clear.
UNAMBIGUOUS_MEDICAL_ABBREVIATIONS: Dict[str, str] = {
    "cbc": "complete blood count",
    "hba1c": "glycated hemoglobin",
    "a1c": "glycated hemoglobin",
    "edta": "ethylenediaminetetraacetic acid lavender-top",
    "sst": "serum separator tube gold-top",
    "cmp": "comprehensive metabolic panel",
    "bmp": "basic metabolic panel",
    "ldl": "low-density lipoprotein",
    "inr": "international normalized ratio",
    "lasa": "look-alike sound-alike",
    "fefo": "first-expired first-out",
    "tat": "turnaround time",
    "qc": "quality control",
    "sop": "standard operating procedure",
    "rbac": "role-based access control",
    "phi": "protected health information",
    "pii": "personally identifiable information",
    "rx": "prescription",
    "stat": "immediate urgent priority",
    "ppe": "personal protective equipment",
    "mcv": "mean corpuscular volume",
    "egfr": "estimated glomerular filtration rate",
    "lft": "liver function test",
    "meds": "medications",
    "med": "medication",
}

# Bidirectional canonical synonym hints (safe, domain-scoped, non-diagnostic)
SAFE_SYNONYM_GROUPS: Tuple[Tuple[str, str], ...] = (
    ("turnaround", "completion time sla"),
    ("fasting", "8 to 12 hour water-only"),
    ("hemolysis", "hemolyzed lysed specimen rejection"),
    ("panic", "critical panic threshold alert"),
    ("cold-chain", "refrigerated 2 to 8 degrees celsius"),
    ("allergy", "allergy sensitivity contraindication"),
    ("reorder", "low-stock reorder threshold"),
    ("unreleased", "pending clinician review hidden"),
)


@dataclass(frozen=True)
class NormalizedQueryBundle:
    """Dual representation retaining original query plus normalized & expanded forms."""

    original_query: str
    normalized_query: str
    expanded_terms: List[str]
    query_variants: List[str]


def normalize_medical_query(query_text: str) -> NormalizedQueryBundle:
    """
    Expand curated non-ambiguous medical/CareAI abbreviations while preserving exact original wording.

    Never drops original text or applies uncontrolled clinical guesses to ambiguous acronyms.
    """
    original = (query_text or "").strip()
    if not original:
        return NormalizedQueryBundle(
            original_query="",
            normalized_query="",
            expanded_terms=[],
            query_variants=[],
        )

    lower = original.lower()
    expanded_terms: List[str] = []
    seen = set()

    # Expand matched unambiguous tokens cleanly without overwriting original words
    words = re.findall(r"[a-z0-9]+", lower)
    for w in words:
        expansion = UNAMBIGUOUS_MEDICAL_ABBREVIATIONS.get(w)
        if expansion and expansion not in lower and expansion not in seen:
            seen.add(expansion)
            expanded_terms.append(expansion)

    normalized = (
        f"{original} ({'; '.join(expanded_terms)})"
        if expanded_terms
        else original
    )

    variants: List[str] = [original]
    if normalized != original:
        variants.append(normalized)

    return NormalizedQueryBundle(
        original_query=original,
        normalized_query=normalized,
        expanded_terms=expanded_terms,
        query_variants=variants,
    )


def generate_multi_queries(
    query_text: str,
    *,
    max_queries: int = 3,
    use_llm: bool = False,
) -> List[str]:
    """
    Generate bounded role-safe retrieval reformulations combining original, normalized,
    and deterministic domain-synonym hints. Optional LLM expansion is disabled by default.
    """
    bundle = normalize_medical_query(query_text)
    if not bundle.original_query:
        return []

    candidates: List[str] = list(bundle.query_variants)
    lower = bundle.original_query.lower()

    synonym_additions = [
        hint for trigger, hint in SAFE_SYNONYM_GROUPS if trigger in lower and hint not in lower
    ]
    if synonym_additions:
        syn_variant = f"{bundle.original_query} {' '.join(synonym_additions[:2])}".strip()
        if syn_variant not in candidates:
            candidates.append(syn_variant)

    if use_llm and len(candidates) < max_queries:
        try:
            from app.ai.client import ai_client

            if ai_client.is_configured():
                prompt = (
                    "Rewrite this healthcare portal search query into 1 concise search paraphrase "
                    "using standard clinical terminology without inventing any patient data.\nQuery: "
                    + bundle.original_query
                )
                alt = ai_client.generate_grounded_completion(
                    "Return only 1 short search query line.", prompt, response_mime_type="text/plain"
                )
                alt_clean = re.sub(r"\s+", " ", (alt or "").strip())[:240]
                if alt_clean and alt_clean not in candidates:
                    candidates.append(alt_clean)
        except Exception as exc:
            logger.debug("Optional LLM multi-query skipped (%s).", type(exc).__name__)

    return candidates[: max(1, max_queries)]


def generate_hyde_query(query_text: str, *, enabled: bool = False) -> Optional[str]:
    """
    Optional Hypothetical Document Embedding (HyDE) abstract policy hint generator.

    DISABLED BY DEFAULT (`enabled=False`) to prevent introducing unverified clinical claims.
    """
    if not enabled or not (query_text or "").strip():
        return None
    try:
        from app.ai.client import ai_client

        if not ai_client.is_configured():
            return None
        draft = ai_client.generate_grounded_completion(
            "Write a brief 2-sentence generic clinical SOP excerpt describing standard workflow structure "
            "for the question topic without fabricating specific numbers or patient records.",
            query_text.strip(),
            response_mime_type="text/plain",
        )
        cleaned = re.sub(r"\s+", " ", (draft or "").strip())
        return cleaned[:400] if cleaned else None
    except Exception:
        return None
