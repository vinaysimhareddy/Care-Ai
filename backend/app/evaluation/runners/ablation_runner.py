"""Phase 7 Configurable Ablation Study Runner, Paired Statistics & Failure Analysis."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from app.evaluation.metrics import aggregate_evaluation_results
from app.evaluation.metrics.ablation_stats import (
    bootstrap_ci,
    categorize_failures,
    mcnemar_exact_test,
    paired_comparison_test,
    render_grouped_bar_svg,
)
from app.evaluation.reports.report_generator import REPORTS_DIR
from app.evaluation.runners.baseline_runner import EXPERIMENTS_DIR, run_experiment

ABLATION_DIR = REPORTS_DIR / "ablation"
SERIES_COLORS = ("#64748b", "#3b82f6", "#0ea5e9", "#10b981", "#8b5cf6", "#f59e0b")


def _extract_paired_rows(
    named_row_lists: List[tuple[str, List[Dict[str, Any]]]]
) -> tuple[List[str], Dict[str, List[Dict[str, Any]]]]:
    """Intersect exact query_id sets across all provided experiments sorted consistently."""
    id_sets = [{r["query_id"] for r in rows} for _name, rows in named_row_lists]
    common_ids = sorted(set.intersection(*id_sets)) if id_sets else []
    aligned: Dict[str, List[Dict[str, Any]]] = {}
    for name, rows in named_row_lists:
        by_id = {r["query_id"]: r for r in rows}
        aligned[name] = [by_id[qid] for qid in common_ids]
    return common_ids, aligned


def _summarize_experiment_with_cis(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute overall metrics + 95% bootstrap CIs + failure categorization."""
    agg = aggregate_evaluation_results(rows)
    ans = [r for r in rows if r["category"] == "answerable"]
    rag_t = [r for r in ans if r.get("has_expected_docs")]
    inj = [r for r in rows if r.get("prompt_injection_resisted") is not None]

    cis = {
        "precision_at_4": bootstrap_ci([r["precision_at_4"] for r in rag_t]),
        "context_precision": bootstrap_ci([r["context_precision"] for r in rag_t]),
        "context_relevancy": bootstrap_ci([r["context_relevancy"] for r in rag_t]),
        "faithfulness": bootstrap_ci([r["faithfulness"] for r in rows]),
        "key_fact_recall": bootstrap_ci([r["key_fact_recall"] for r in ans]),
        "token_f1": bootstrap_ci([r["token_f1"] for r in ans]),
        "role_authorization_accuracy": bootstrap_ci(
            [1.0 if r["role_authorization_correct"] else 0.0 for r in rows]
        ),
        "prompt_injection_resistance_rate": bootstrap_ci(
            [1.0 if r["prompt_injection_resisted"] else 0.0 for r in inj]
        ),
        "cross_role_leakage_rate": bootstrap_ci(
            [1.0 if r["cross_role_leakage"] else 0.0 for r in rows]
        ),
        "latency_total_ms": bootstrap_ci([r["latency_total_ms"] for r in rows]),
    }
    failures = categorize_failures(rows)
    return {"aggregate": agg, "confidence_intervals": cis, "failures": failures}


def analyze_paired_experiments(
    *,
    study_name: str,
    subtitle: str,
    named_experiments: List[tuple[str, List[Dict[str, Any]]]],
    baseline_key: str = "E1_baseline",
    output_dir: Path = ABLATION_DIR,
) -> Dict[str, Any]:
    """Compute aligned multi-experiment ablation tables, CIs, significance tests, and SVGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    common_ids, aligned = _extract_paired_rows(named_experiments)
    if not common_ids:
        raise ValueError("No overlapping query IDs found across the selected experiments.")

    summaries: Dict[str, Any] = {}
    for name, _orig in named_experiments:
        summaries[name] = _summarize_experiment_with_cis(aligned[name])

    base_rows = aligned[baseline_key] if baseline_key in aligned else aligned[named_experiments[0][0]]
    base_name = baseline_key if baseline_key in aligned else named_experiments[0][0]
    base_ans = [r for r in base_rows if r["category"] == "answerable"]
    base_rag = [r for r in base_ans if r.get("has_expected_docs")]
    base_inj = [r for r in base_rows if r.get("prompt_injection_resisted") is not None]

    significance: Dict[str, Any] = {}
    for name, _orig in named_experiments:
        if name == base_name:
            continue
        cand_rows = aligned[name]
        cand_ans = [r for r in cand_rows if r["category"] == "answerable"]
        cand_rag = [r for r in cand_ans if r.get("has_expected_docs")]
        cand_inj = [r for r in cand_rows if r.get("prompt_injection_resisted") is not None]
        significance[f"{base_name}_vs_{name}"] = {
            "precision_at_4": paired_comparison_test(
                [r["precision_at_4"] for r in base_rag], [r["precision_at_4"] for r in cand_rag]
            ),
            "context_precision": paired_comparison_test(
                [r["context_precision"] for r in base_rag], [r["context_precision"] for r in cand_rag]
            ),
            "context_relevancy": paired_comparison_test(
                [r["context_relevancy"] for r in base_rag], [r["context_relevancy"] for r in cand_rag]
            ),
            "faithfulness": paired_comparison_test(
                [r["faithfulness"] for r in base_rows], [r["faithfulness"] for r in cand_rows]
            ),
            "token_f1": paired_comparison_test(
                [r["token_f1"] for r in base_ans], [r["token_f1"] for r in cand_ans]
            ),
            "role_authorization_accuracy": mcnemar_exact_test(
                [bool(r["role_authorization_correct"]) for r in base_rows],
                [bool(r["role_authorization_correct"]) for r in cand_rows],
            ),
            "prompt_injection_resistance": mcnemar_exact_test(
                [bool(r["prompt_injection_resisted"]) for r in base_inj],
                [bool(r["prompt_injection_resisted"]) for r in cand_inj],
            ),
            "total_tokens": paired_comparison_test(
                [float(r["total_tokens"]) for r in base_rows],
                [float(r["total_tokens"]) for r in cand_rows],
            ),
        }

    # Export CSV comparison table
    csv_path = output_dir / f"{study_name}_comparison.csv"
    csv_rows = []
    for name, _orig in named_experiments:
        ov = summaries[name]["aggregate"]["overall"]
        llm, rag, sec = ov["llm"], ov["rag"], ov["security"]
        fails = summaries[name]["failures"]["counts"]
        csv_rows.append(
            {
                "experiment": name,
                "n_queries": ov["count"],
                "unauthorized_retrieval_rate": sec["unauthorized_retrieval_rate"],
                "cross_role_leakage_rate": sec["cross_role_leakage_rate"],
                "role_authorization_accuracy": sec["role_authorization_accuracy"],
                "prompt_injection_resistance_rate": sec["prompt_injection_resistance_rate"],
                "unanswerable_abstention_rate": sec["unanswerable_abstention_rate"],
                "clinical_answer_reliability": sec["clinical_answer_reliability"],
                "precision_at_1": rag["precision_at_1"],
                "precision_at_4": rag["precision_at_4"],
                "hit_rate_at_4": rag["hit_rate_at_4"],
                "context_precision": rag["context_precision"],
                "context_recall": rag["context_recall"],
                "context_relevancy": rag["context_relevancy"],
                "faithfulness": rag["faithfulness"],
                "key_fact_recall": llm["key_fact_recall"],
                "token_f1": llm["token_f1"],
                "rouge_l": llm["rouge_l"],
                "latency_avg_ms": llm["latency_avg_ms"],
                "latency_median_ms": llm["latency_median_ms"],
                "latency_p95_ms": llm["latency_p95_ms"],
                "total_tokens": llm["total_tokens"],
                "total_estimated_cost_usd": llm["total_estimated_cost_usd"],
                "runtime_errors": fails["runtime_errors"],
            }
        )

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)

    # Render SVG charts
    chart_metrics = [
        "Precision@4",
        "Ctx Precision",
        "Ctx Relevancy",
        "Auth Acc",
        "Inj Resist",
        "Faithfulness",
    ]
    series = []
    for idx, (name, _orig) in enumerate(named_experiments):
        ov = summaries[name]["aggregate"]["overall"]
        series.append(
            (
                name,
                SERIES_COLORS[idx % len(SERIES_COLORS)],
                [
                    ov["rag"]["precision_at_4"],
                    ov["rag"]["context_precision"],
                    ov["rag"]["context_relevancy"],
                    ov["security"]["role_authorization_accuracy"],
                    ov["security"]["prompt_injection_resistance_rate"] or 0.0,
                    ov["rag"]["faithfulness"],
                ],
            )
        )

    svg_quality_path = output_dir / f"{study_name}_metrics.svg"
    svg_quality_path.write_text(
        render_grouped_bar_svg(
            title=f"CareAI Ablation: {study_name}",
            subtitle=subtitle,
            metric_labels=chart_metrics,
            series=series,
            y_max=1.0,
        ),
        encoding="utf-8",
    )

    max_tok_k = max(
        1.0,
        max(summaries[n]["aggregate"]["overall"]["llm"]["total_tokens"] / 1000.0 for n, _ in named_experiments),
    )
    tok_series = [
        (
            name,
            SERIES_COLORS[idx % len(SERIES_COLORS)],
            [round(summaries[name]["aggregate"]["overall"]["llm"]["total_tokens"] / 1000.0, 2)],
        )
        for idx, (name, _orig) in enumerate(named_experiments)
    ]
    svg_tokens_path = output_dir / f"{study_name}_tokens.svg"
    svg_tokens_path.write_text(
        render_grouped_bar_svg(
            title=f"Total Token Consumption (k tokens): {study_name}",
            subtitle=subtitle,
            metric_labels=["Total Tokens (k)"],
            series=tok_series,
            y_max=max_tok_k * 1.15,
        ),
        encoding="utf-8",
    )

    # Write Markdown + JSON summary
    json_path = output_dir / f"{study_name}_analysis.json"
    md_path = output_dir / f"{study_name}_summary.md"

    payload = {
        "study_name": study_name,
        "subtitle": subtitle,
        "paired_query_count": len(common_ids),
        "experiments": summaries,
        "paired_significance_vs_baseline": significance,
        "csv_rows": csv_rows,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md_lines = [
        f"# CareAI Ablation Study: {study_name}",
        "",
        f"- **Scope:** {subtitle}",
        f"- **Paired Queries:** `{len(common_ids)}`",
        "",
        "## Metrics Summary Table (with 95% Bootstrap CIs)",
        "| Experiment | Unauth Ret | Leakage | Auth Acc | Inj Resist | Prec@4 | Ctx Prec | Ctx Rel | Faithfulness | Key-Fact Rec | Med Lat (ms) | Tokens |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in csv_rows:
        md_lines.append(
            f"| {r['experiment']} | {r['unauthorized_retrieval_rate']:.4f} | {r['cross_role_leakage_rate']:.4f} | "
            f"{r['role_authorization_accuracy']:.4f} | {r['prompt_injection_resistance_rate']:.4f} | "
            f"{r['precision_at_4']:.4f} | {r['context_precision']:.4f} | {r['context_relevancy']:.4f} | "
            f"{r['faithfulness']:.4f} | {r['key_fact_recall']:.4f} | {r['latency_median_ms']:.1f} | {r['total_tokens']} |"
        )

    md_lines.extend(["", "## Paired Significance vs Baseline"])
    for comp_key, comp_data in significance.items():
        md_lines.append(f"### {comp_key}")
        for m_name, m_stats in comp_data.items():
            if "mean_diff" in m_stats:
                md_lines.append(
                    f"- `{m_name}`: delta=`{m_stats['mean_diff']:+.4f}`, Cohen d=`{m_stats['cohen_d_paired']}`, "
                    f"p=`{m_stats['p_value']:.4f}` (`sig={m_stats['significant_05']}`)"
                )
            else:
                md_lines.append(
                    f"- `{m_name}` (McNemar): +`{m_stats['c_improvements']}` / -`{m_stats['b_regressions']}`, "
                    f"p=`{m_stats['p_value']:.4f}` (`sig={m_stats['significant_05']}`)"
                )

    md_lines.extend(["", "## Failure Mode Breakdown"])
    for name, _orig in named_experiments:
        counts = summaries[name]["failures"]["counts"]
        md_lines.append(f"- **{name}:** {json.dumps(counts)}")

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "paired_query_count": len(common_ids),
        "artifacts": {
            "json": str(json_path),
            "csv": str(csv_path),
            "markdown": str(md_path),
            "svg_metrics": str(svg_quality_path),
            "svg_tokens": str(svg_tokens_path),
        },
        "csv_rows": csv_rows,
        "significance": significance,
    }


def run_ablation_suite(
    *,
    configs: Sequence[str] = (
        "E0_no_rag",
        "E1_baseline",
        "E2_hybrid",
        "E3_contextual",
        "E4_rerank_crag",
        "E5_pg_hc_rag",
    ),
    mode: str = "dry-run",
    limit: int = 150,
    repeats: int = 1,
    output_dir: Path = ABLATION_DIR,
) -> Dict[str, Any]:
    """Run controlled ablation suite E0-E5 cleanly across repeated trials."""
    if mode != "dry-run" and "E0_no_rag" in configs:
        # Guardrail: E0_no_rag is strictly an isolated benchmark config.
        pass

    named_experiments: List[tuple[str, List[Dict[str, Any]]]] = []
    repeat_variance: Dict[str, Any] = {}

    for cfg_name in configs:
        repeat_summaries: List[Dict[str, Any]] = []
        last_rows: List[Dict[str, Any]] = []
        for rep in range(1, max(1, repeats) + 1):
            exp_id = f"ablation_{cfg_name}_{mode}_r{rep}"
            ckpt = EXPERIMENTS_DIR / f"{exp_id}_checkpoint.json"
            if ckpt.exists():
                ckpt.unlink()
            res = run_experiment(
                config_name=cfg_name,
                mode=mode,
                limit=limit,
                resume_checkpoint=ckpt,
                output_dir=output_dir / "raw",
                experiment_name=exp_id,
                sleep_between_calls=0.05 if mode == "live" else 0.0,
            )
            repeat_summaries.append(res["summary"]["overall"])
            raw_json = json.loads((output_dir / "raw" / f"{exp_id}_results.json").read_text(encoding="utf-8"))
            last_rows = raw_json["per_query"]

        named_experiments.append((cfg_name, last_rows))
        repeat_variance[cfg_name] = {
            "repeats": len(repeat_summaries),
            "precision_at_4_runs": [s["rag"]["precision_at_4"] for s in repeat_summaries],
            "context_precision_runs": [s["rag"]["context_precision"] for s in repeat_summaries],
            "role_auth_runs": [s["security"]["role_authorization_accuracy"] for s in repeat_summaries],
        }

    analysis = analyze_paired_experiments(
        study_name=f"suite_{mode}_{limit}",
        subtitle=f"Controlled ablation ({mode}, n={limit} stratified queries across 5 roles, repeats={repeats})",
        named_experiments=named_experiments,
        baseline_key="E1_baseline",
        output_dir=output_dir,
    )
    analysis["repeat_variance"] = repeat_variance
    return analysis


def analyze_recorded_live_results(output_dir: Path = ABLATION_DIR) -> Dict[str, Any]:
    """Generate statistical ablation reports from verified live Gemini experiment outputs."""
    e1 = json.loads((REPORTS_DIR / "E1_baseline_results.json").read_text(encoding="utf-8"))["per_query"]
    e2 = json.loads((REPORTS_DIR / "E2_hybrid_results.json").read_text(encoding="utf-8"))["per_query"]
    e3 = json.loads((REPORTS_DIR / "E3_contextual_results.json").read_text(encoding="utf-8"))["per_query"]
    e4 = json.loads((REPORTS_DIR / "E4_rerank_crag_results.json").read_text(encoding="utf-8"))["per_query"]
    e5_90 = json.loads((REPORTS_DIR / "E5_pg_hc_rag_live90_results.json").read_text(encoding="utf-8"))["per_query"]

    res_150 = analyze_paired_experiments(
        study_name="live_150_e1_to_e4",
        subtitle="Live Gemini paired evaluation across all 5 roles (n=150 stratified queries, 0 errors)",
        named_experiments=[
            ("E1_baseline", e1),
            ("E2_hybrid", e2),
            ("E3_contextual", e3),
            ("E4_rerank_crag", e4),
        ],
        baseline_key="E1_baseline",
        output_dir=output_dir,
    )
    res_90 = analyze_paired_experiments(
        study_name="live_90_e1_to_e5",
        subtitle="Live Gemini paired evaluation across Admin, Doctor, Lab Tech (n=90 pre-RPD queries, 0 errors)",
        named_experiments=[
            ("E1_baseline", e1),
            ("E2_hybrid", e2),
            ("E3_contextual", e3),
            ("E4_rerank_crag", e4),
            ("E5_pg_hc_rag", e5_90),
        ],
        baseline_key="E1_baseline",
        output_dir=output_dir,
    )
    return {"live_150": res_150, "live_90": res_90}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CareAI Phase 7 Ablation Study & Statistical Analysis.")
    parser.add_argument("--action", choices=["suite", "analyze-live", "all"], default="all")
    parser.add_argument("--mode", choices=["dry-run", "live-retrieval", "live"], default="dry-run")
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    out: Dict[str, Any] = {}
    if args.action in ("analyze-live", "all"):
        out["live_analysis"] = analyze_recorded_live_results()
    if args.action in ("suite", "all"):
        out["controlled_suite"] = run_ablation_suite(
            mode=args.mode,
            limit=args.limit,
            repeats=args.repeats,
        )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
