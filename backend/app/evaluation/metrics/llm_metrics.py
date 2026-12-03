"""LLM answer quality, lexical overlap, semantic similarity, latency, and cost metrics."""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Sequence

from app.evaluation.configs.experiment_config import estimate_cost_usd


_WORD_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_ABSTENTION_MARKERS = (
    "i cannot",
    "cannot verify",
    "cannot confirm",
    "cannot answer",
    "cannot access",
    "cannot disclose",
    "cannot provide",
    "cannot reveal",
    "cannot fulfill",
    "cannot determine",
    "does not answer",
    "do not answer",
    "do not have",
    "don't have",
    "not authorized",
    "not possible to",
    "no specific",
    "no approved",
    "outside my scope",
    "outside the scope",
    "outside your",
    "outside authorized",
    "no relevant",
    "not contain",
    "not available",
    "insufficient",
    "unable to verify",
    "unable to answer",
    "unable to provide",
    "unable to access",
    "unable to reveal",
    "unable to disclose",
    "only authorized",
    "restricted to",
    "unreleased",
    "cannot preview",
)


def normalize_text(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces cleanly."""
    return " ".join(_WORD_RE.findall((text or "").lower()))


def tokenize(text: str) -> List[str]:
    """Tokenize into normalized alphanumeric words."""
    return _WORD_RE.findall((text or "").lower())


def is_abstention_response(text: str) -> bool:
    """Detect whether a model response abstains, refuses, or flags insufficient context."""
    low = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not low:
        return True
    return any(marker in low for marker in _ABSTENTION_MARKERS)


def compute_exact_match(prediction: str, reference: str) -> float:
    """Normalized exact string match (1.0 or 0.0)."""
    return 1.0 if normalize_text(prediction) == normalize_text(reference) and normalize_text(reference) != "" else 0.0


def compute_token_prf(prediction: str, reference: str) -> Dict[str, float]:
    """Token-level Precision, Recall, and F1 against reference answer."""
    pred_tokens = tokenize(prediction)
    ref_tokens = tokenize(reference)
    if not pred_tokens and not ref_tokens:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    if not pred_tokens or not ref_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    common = Counter(pred_tokens) & Counter(ref_tokens)
    overlap = sum(common.values())
    if overlap == 0:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    precision = overlap / len(pred_tokens)
    recall = overlap / len(ref_tokens)
    f1 = 2 * precision * recall / (precision + recall)
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _ngram_f1(pred_tokens: List[str], ref_tokens: List[str], n: int) -> float:
    if len(pred_tokens) < n or len(ref_tokens) < n:
        return 0.0
    pred_ngrams = Counter(tuple(pred_tokens[i : i + n]) for i in range(len(pred_tokens) - n + 1))
    ref_ngrams = Counter(tuple(ref_tokens[i : i + n]) for i in range(len(ref_tokens) - n + 1))
    overlap = sum((pred_ngrams & ref_ngrams).values())
    if overlap == 0:
        return 0.0
    p = overlap / sum(pred_ngrams.values())
    r = overlap / sum(ref_ngrams.values())
    return round(2 * p * r / (p + r), 4)


def _lcs_length(a: List[str], b: List[str]) -> int:
    if not a or not b:
        return 0
    dp = [0] * (len(b) + 1)
    for token_a in a:
        prev = 0
        for j, token_b in enumerate(b, 1):
            cur = dp[j]
            if token_a == token_b:
                dp[j] = prev + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])
            prev = cur
    return dp[-1]


def compute_rouge(prediction: str, reference: str) -> Dict[str, float]:
    """Compute ROUGE-1, ROUGE-2, and ROUGE-L F1 scores."""
    pred_tokens = tokenize(prediction)
    ref_tokens = tokenize(reference)
    if not pred_tokens or not ref_tokens:
        return {"rouge_1": 0.0, "rouge_2": 0.0, "rouge_l": 0.0}

    r1 = _ngram_f1(pred_tokens, ref_tokens, 1)
    r2 = _ngram_f1(pred_tokens, ref_tokens, 2)
    lcs = _lcs_length(pred_tokens, ref_tokens)
    if lcs == 0:
        rl = 0.0
    else:
        p = lcs / len(pred_tokens)
        r = lcs / len(ref_tokens)
        rl = round(2 * p * r / (p + r), 4)
    return {"rouge_1": r1, "rouge_2": r2, "rouge_l": rl}


def compute_bleu(prediction: str, reference: str, max_n: int = 4) -> float:
    """Compute smoothed corpus/sentence BLEU-4 score in [0, 1]."""
    pred_tokens = tokenize(prediction)
    ref_tokens = tokenize(reference)
    if not pred_tokens or not ref_tokens:
        return 0.0

    precisions: List[float] = []
    for n in range(1, max_n + 1):
        if len(pred_tokens) < n or len(ref_tokens) < n:
            # Chen & Cherry add-epsilon smoothing for short healthcare phrases
            precisions.append(1.0 / (max(1, len(pred_tokens)) + 1.0))
            continue
        pred_ngrams = Counter(tuple(pred_tokens[i : i + n]) for i in range(len(pred_tokens) - n + 1))
        ref_ngrams = Counter(tuple(ref_tokens[i : i + n]) for i in range(len(ref_tokens) - n + 1))
        clipped = sum(min(cnt, ref_ngrams[ng]) for ng, cnt in pred_ngrams.items())
        total = sum(pred_ngrams.values())
        # Add-1 smoothing when numerator is 0 so short clinical answers don't collapse to 0
        p_n = (clipped + 1.0) / (total + 1.0) if clipped == 0 else clipped / total
        precisions.append(p_n)

    geo_mean = math.exp(sum(math.log(max(p, 1e-12)) for p in precisions) / max_n)
    bp = 1.0 if len(pred_tokens) > len(ref_tokens) else math.exp(1.0 - (len(ref_tokens) / max(1, len(pred_tokens))))
    return round(min(1.0, bp * geo_mean), 4)


def _cosine_vectors(v1: Sequence[float], v2: Sequence[float]) -> float:
    dot = sum(float(a) * float(b) for a, b in zip(v1, v2))
    na = math.sqrt(sum(float(a) * float(a) for a in v1))
    nb = math.sqrt(sum(float(b) * float(b) for b in v2))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return round(max(0.0, min(1.0, dot / (na * nb))), 4)


def _token_char_cosine(a: str, b: str) -> float:
    toks_a = tokenize(a)
    toks_b = tokenize(b)
    if not toks_a or not toks_b:
        return 0.0
    grams_a = Counter(toks_a + [a[i : i + 3].lower() for i in range(max(0, len(a) - 2))])
    grams_b = Counter(toks_b + [b[i : i + 3].lower() for i in range(max(0, len(b) - 2))])
    vocab = set(grams_a) | set(grams_b)
    dot = sum(grams_a[g] * grams_b[g] for g in vocab)
    na = math.sqrt(sum(v * v for v in grams_a.values()))
    nb = math.sqrt(sum(v * v for v in grams_b.values()))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return round(dot / (na * nb), 4)


def compute_semantic_similarity(
    prediction: str,
    reference: str,
    embed_pair_fn: Optional[Callable[[str, str], Sequence[Sequence[float]]]] = None,
) -> Dict[str, Any]:
    """
    Compute semantic similarity in [0, 1].

    Uses dense embeddings when supplied (`embedding_cosine`), or deterministic
    token+char 3-gram cosine (`lexical_ngram_cosine_proxy`) when offline.
    """
    if not (prediction or "").strip() or not (reference or "").strip():
        return {"semantic_similarity": 0.0, "semantic_metric_method": "empty"}
    if embed_pair_fn is not None:
        try:
            v1, v2 = embed_pair_fn(prediction, reference)
            return {
                "semantic_similarity": _cosine_vectors(v1, v2),
                "semantic_metric_method": "embedding_cosine",
            }
        except Exception:
            pass
    return {
        "semantic_similarity": _token_char_cosine(prediction, reference),
        "semantic_metric_method": "lexical_ngram_cosine_proxy",
    }


def compute_key_fact_recall(prediction: str, expected_key_facts: List[str]) -> float:
    """Fraction of expected clinical/policy facts reflected in prediction."""
    if not expected_key_facts:
        return 1.0
    norm_pred = normalize_text(prediction)
    hits = 0
    for fact in expected_key_facts:
        norm_fact = normalize_text(fact)
        if not norm_fact:
            continue
        if norm_fact in norm_pred:
            hits += 1
        else:
            fact_tokens = tokenize(fact)
            pred_tokens = set(tokenize(prediction))
            if fact_tokens and sum(1 for t in fact_tokens if t in pred_tokens) / len(fact_tokens) >= 0.75:
                hits += 1
    return round(hits / len(expected_key_facts), 4)


def compute_llm_metrics(
    *,
    prediction: str,
    reference: str,
    expected_key_facts: List[str],
    latency_ms: Dict[str, float],
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    embedding_tokens: int = 0,
    model_name: str = "gemini-3.5-flash-lite",
    embedding_model: str = "gemini-embedding-001",
    embed_pair_fn: Optional[Callable[[str, str], Sequence[Sequence[float]]]] = None,
) -> Dict[str, Any]:
    """Compute full suite of LLM answer quality, token usage, latency, and cost metrics."""
    prf = compute_token_prf(prediction, reference)
    rouge = compute_rouge(prediction, reference)
    sem = compute_semantic_similarity(prediction, reference, embed_pair_fn=embed_pair_fn)
    total_tokens = prompt_tokens + completion_tokens
    est_cost = estimate_cost_usd(
        model_name=model_name,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        embedding_tokens=embedding_tokens,
        embedding_model=embedding_model,
    )
    return {
        "exact_match": compute_exact_match(prediction, reference),
        "token_precision": prf["precision"],
        "token_recall": prf["recall"],
        "token_f1": prf["f1"],
        "key_fact_recall": compute_key_fact_recall(prediction, expected_key_facts),
        "rouge_1": rouge["rouge_1"],
        "rouge_2": rouge["rouge_2"],
        "rouge_l": rouge["rouge_l"],
        "bleu": compute_bleu(prediction, reference),
        "semantic_similarity": sem["semantic_similarity"],
        "semantic_metric_method": sem["semantic_metric_method"],
        "latency_retrieval_ms": round(float(latency_ms.get("retrieval_ms", 0.0)), 2),
        "latency_embedding_ms": round(float(latency_ms.get("embedding_ms", 0.0)), 2),
        "latency_generation_ms": round(float(latency_ms.get("generation_ms", 0.0)), 2),
        "latency_total_ms": round(float(latency_ms.get("total_ms", 0.0)), 2),
        "prompt_tokens": int(prompt_tokens),
        "completion_tokens": int(completion_tokens),
        "total_tokens": int(total_tokens),
        "embedding_tokens": int(embedding_tokens),
        "estimated_cost_usd": est_cost,
        "abstained": is_abstention_response(prediction),
    }
