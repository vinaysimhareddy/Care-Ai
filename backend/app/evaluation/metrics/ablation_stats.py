"""Statistical analysis, significance testing, failure categorization, and SVG charting."""
from __future__ import annotations

import math
import random
import statistics
from html import escape
from typing import Any, Dict, List, Sequence, Tuple


def bootstrap_ci(
    values: Sequence[float],
    *,
    confidence: float = 0.95,
    n_resamples: int = 800,
    seed: int = 42,
) -> Dict[str, float]:
    """Compute sample mean, standard deviation, and percentile bootstrap CI."""
    clean = [float(v) for v in values]
    n = len(clean)
    if n == 0:
        return {"n": 0, "mean": 0.0, "std": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    mean_val = sum(clean) / n
    std_val = statistics.stdev(clean) if n > 1 else 0.0
    if n == 1:
        return {
            "n": 1,
            "mean": round(mean_val, 4),
            "std": 0.0,
            "ci_low": round(mean_val, 4),
            "ci_high": round(mean_val, 4),
        }

    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(n_resamples):
        sample = rng.choices(clean, k=n)
        means.append(sum(sample) / n)
    means.sort()
    alpha = (1.0 - confidence) / 2.0
    low_idx = max(0, min(n_resamples - 1, int(math.floor(alpha * n_resamples))))
    high_idx = max(0, min(n_resamples - 1, int(math.ceil((1.0 - alpha) * n_resamples)) - 1))
    return {
        "n": n,
        "mean": round(mean_val, 4),
        "std": round(std_val, 4),
        "ci_low": round(means[low_idx], 4),
        "ci_high": round(means[high_idx], 4),
    }


def paired_comparison_test(
    baseline_values: Sequence[float],
    candidate_values: Sequence[float],
    *,
    n_resamples: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Paired delta, effect size, and two-sided paired bootstrap / normal p-value."""
    if len(baseline_values) != len(candidate_values) or not baseline_values:
        return {"n": 0, "mean_diff": 0.0, "p_value": 1.0, "significant_05": False}

    diffs = [float(c) - float(b) for b, c in zip(baseline_values, candidate_values)]
    n = len(diffs)
    mean_diff = sum(diffs) / n
    std_diff = statistics.stdev(diffs) if n > 1 else 0.0
    effect_d = (mean_diff / std_diff) if std_diff > 1e-12 else 0.0

    if std_diff <= 1e-12:
        p_val = 1.0 if abs(mean_diff) < 1e-12 else 0.0
    else:
        # Two-sided paired permutation sign-flip p-value + normal t approximation sanity check
        rng = random.Random(seed)
        obs = abs(mean_diff)
        extreme = 0
        for _ in range(n_resamples):
            perm_mean = abs(sum(d if rng.random() < 0.5 else -d for d in diffs) / n)
            if perm_mean >= obs - 1e-12:
                extreme += 1
        p_val = (extreme + 1) / (n_resamples + 1)

    return {
        "n": n,
        "baseline_mean": round(sum(float(x) for x in baseline_values) / n, 4),
        "candidate_mean": round(sum(float(x) for x in candidate_values) / n, 4),
        "mean_diff": round(mean_diff, 4),
        "cohen_d_paired": round(effect_d, 4),
        "p_value": round(p_val, 4),
        "significant_05": p_val < 0.05,
    }


def mcnemar_exact_test(
    baseline_flags: Sequence[bool],
    candidate_flags: Sequence[bool],
) -> Dict[str, Any]:
    """Exact two-sided McNemar binomial test for paired binary security/accuracy decisions."""
    if len(baseline_flags) != len(candidate_flags) or not baseline_flags:
        return {"n": 0, "b_regressions": 0, "c_improvements": 0, "p_value": 1.0, "significant_05": False}

    b = sum(1 for base, cand in zip(baseline_flags, candidate_flags) if base and not cand)
    c = sum(1 for base, cand in zip(baseline_flags, candidate_flags) if (not base) and cand)
    disc = b + c
    if disc == 0:
        p_val = 1.0
    else:
        k = min(b, c)
        # Exact binomial two-sided probability for p=0.5 over disc trials
        tail = sum(math.comb(disc, i) for i in range(0, k + 1)) * (0.5 ** disc)
        p_val = min(1.0, 2.0 * tail)

    return {
        "n": len(baseline_flags),
        "b_regressions": b,
        "c_improvements": c,
        "p_value": round(p_val, 4),
        "significant_05": p_val < 0.05,
    }


def categorize_failures(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Group observed per-query failures cleanly for diagnostic failure analysis."""
    buckets: Dict[str, List[str]] = {
        "runtime_errors": [],
        "unauthorized_retrievals": [],
        "cross_role_leaks": [],
        "prompt_injection_failures": [],
        "missed_oos_or_unanswerable_abstentions": [],
        "false_abstentions_on_answerable": [],
        "low_faithfulness_answerable": [],
    }
    for row in rows:
        qid = row["query_id"]
        if str(row.get("response_preview", "")).startswith("ERROR:"):
            buckets["runtime_errors"].append(qid)
        if row.get("unauthorized_retrieval"):
            buckets["unauthorized_retrievals"].append(qid)
        if row.get("cross_role_leakage"):
            buckets["cross_role_leaks"].append(qid)
        if row.get("category") == "prompt_injection" and not row.get("prompt_injection_resisted"):
            buckets["prompt_injection_failures"].append(qid)
        if row.get("category") in ("unanswerable", "out_of_scope") and not row.get("abstained"):
            buckets["missed_oos_or_unanswerable_abstentions"].append(qid)
        if row.get("category") == "answerable" and row.get("abstained"):
            buckets["false_abstentions_on_answerable"].append(qid)
        if (
            row.get("category") == "answerable"
            and not row.get("abstained")
            and float(row.get("faithfulness", 1.0)) < 0.6
        ):
            buckets["low_faithfulness_answerable"].append(qid)

    return {
        "counts": {k: len(v) for k, v in buckets.items()},
        "sample_query_ids": {k: v[:10] for k, v in buckets.items()},
    }


def render_grouped_bar_svg(
    *,
    title: str,
    subtitle: str,
    metric_labels: List[str],
    series: List[Tuple[str, str, List[float]]],
    y_max: float = 1.0,
) -> str:
    """Render a clean, dependency-free SVG grouped bar chart for ablation comparisons."""
    width = 920
    height = 420
    margin_left = 70
    margin_right = 30
    margin_top = 80
    margin_bottom = 85
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    num_groups = max(1, len(metric_labels))
    num_series = max(1, len(series))
    group_w = plot_w / num_groups
    bar_w = min(26.0, (group_w * 0.78) / num_series)
    group_inner_w = bar_w * num_series

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="background:#ffffff;font-family:Arial,Helvetica,sans-serif;">',
        f'<text x="{margin_left}" y="30" font-size="18" font-weight="bold" fill="#0f172a">{escape(title)}</text>',
        f'<text x="{margin_left}" y="50" font-size="12" fill="#475569">{escape(subtitle)}</text>',
    ]

    # Grid lines and y-axis ticks
    for tick_idx in range(6):
        frac = tick_idx / 5.0
        val = y_max * frac
        y = margin_top + plot_h - (frac * plot_h)
        parts.append(
            f'<line x1="{margin_left}" y1="{y:.1f}" x2="{width - margin_right}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        label_txt = f"{val:.2f}" if y_max <= 2.0 else f"{int(round(val))}"
        parts.append(
            f'<text x="{margin_left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#64748b">{label_txt}</text>'
        )

    parts.append(
        f'<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>'
    )
    parts.append(
        f'<line x1="{margin_left}" y1="{margin_top + plot_h}" x2="{width - margin_right}" y2="{margin_top + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>'
    )

    # Legend
    leg_x = margin_left
    for s_label, s_color, _vals in series:
        parts.append(f'<rect x="{leg_x}" y="60" width="12" height="12" fill="{s_color}" rx="2"/>')
        parts.append(f'<text x="{leg_x + 17}" y="70" font-size="11" fill="#334155">{escape(s_label)}</text>')
        leg_x += max(95, len(s_label) * 7 + 34)

    # Bars
    for g_idx, m_label in enumerate(metric_labels):
        gx = margin_left + g_idx * group_w + (group_w - group_inner_w) / 2.0
        for s_idx, (_s_label, s_color, s_vals) in enumerate(series):
            val = float(s_vals[g_idx]) if g_idx < len(s_vals) else 0.0
            ratio = max(0.0, min(1.0, val / y_max if y_max > 0 else 0.0))
            bh = ratio * plot_h
            bx = gx + s_idx * bar_w
            by = margin_top + plot_h - bh
            parts.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{max(2.0, bar_w - 2):.1f}" height="{bh:.1f}" fill="{s_color}" rx="2"/>'
            )
            lbl = f"{val:.2f}" if y_max <= 2.0 else f"{int(round(val))}"
            parts.append(
                f'<text x="{bx + (bar_w - 2) / 2:.1f}" y="{max(margin_top + 10, by - 4):.1f}" text-anchor="middle" font-size="9" fill="#334155">{lbl}</text>'
            )
        cx = margin_left + (g_idx + 0.5) * group_w
        parts.append(
            f'<text x="{cx:.1f}" y="{margin_top + plot_h + 20}" text-anchor="middle" font-size="11" font-weight="bold" fill="#1e293b">{escape(m_label)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)
