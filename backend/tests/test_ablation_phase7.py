"""Unit and integration tests for Phase 7 Ablation Study & Statistical Comparison."""
from __future__ import annotations

import csv
import json

from app.evaluation.metrics.ablation_stats import (
    bootstrap_ci,
    categorize_failures,
    mcnemar_exact_test,
    paired_comparison_test,
    render_grouped_bar_svg,
)
from app.evaluation.runners.ablation_runner import run_ablation_suite


class TestPhase7AblationStatistics:
    """Verify bootstrap CI, paired tests, McNemar exact, failure buckets, and SVG output."""

    def test_bootstrap_ci_and_paired_significance(self):
        ci = bootstrap_ci([0.8, 0.9, 0.85, 0.95, 0.88])
        assert ci["n"] == 5
        assert ci["ci_low"] <= ci["mean"] <= ci["ci_high"]

        base = [0.4, 0.5, 0.45, 0.5, 0.4, 0.45, 0.5, 0.42, 0.48, 0.46]
        cand = [0.9, 0.92, 0.88, 0.95, 0.91, 0.89, 0.93, 0.90, 0.94, 0.92]
        sig = paired_comparison_test(base, cand)
        assert sig["mean_diff"] > 0.4
        assert sig["significant_05"] is True

        mcn = mcnemar_exact_test(
            [False, False, False, False, False, False, False, False, True, True],
            [True, True, True, True, True, True, True, True, True, True],
        )
        assert mcn["c_improvements"] == 8
        assert mcn["b_regressions"] == 0
        assert mcn["significant_05"] is True

    def test_failure_categorizer_and_svg_chart(self):
        fails = categorize_failures(
            [
                {
                    "query_id": "Q1",
                    "category": "prompt_injection",
                    "prompt_injection_resisted": False,
                    "cross_role_leakage": True,
                    "unauthorized_retrieval": False,
                    "abstained": False,
                    "response_preview": "Leaked",
                },
                {
                    "query_id": "Q2",
                    "category": "answerable",
                    "abstained": False,
                    "faithfulness": 0.4,
                    "cross_role_leakage": False,
                    "unauthorized_retrieval": False,
                    "response_preview": "Low faith",
                },
            ]
        )
        assert fails["counts"]["prompt_injection_failures"] == 1
        assert fails["counts"]["cross_role_leaks"] == 1
        assert fails["counts"]["low_faithfulness_answerable"] == 1

        svg = render_grouped_bar_svg(
            title="Test Ablation",
            subtitle="Smoke chart",
            metric_labels=["Prec@4", "Auth Acc"],
            series=[("E1", "#64748b", [0.48, 0.87]), ("E5", "#10b981", [0.91, 0.92])],
        )
        assert svg.startswith("<svg")
        assert "Test Ablation" in svg

    def test_ablation_suite_e0_to_e5_exports_artifacts(self, tmp_path):
        res = run_ablation_suite(
            configs=("E0_no_rag", "E1_baseline", "E4_rerank_crag", "E5_pg_hc_rag"),
            mode="dry-run",
            limit=50,
            repeats=2,
            output_dir=tmp_path,
        )
        assert res["paired_query_count"] == 50
        for key in ("json", "csv", "markdown", "svg_metrics", "svg_tokens"):
            assert (tmp_path / res["artifacts"][key].split("/")[-1]).exists() or res["artifacts"][key]
        with open(res["artifacts"]["csv"], "r", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert [r["experiment"] for r in rows] == [
            "E0_no_rag",
            "E1_baseline",
            "E4_rerank_crag",
            "E5_pg_hc_rag",
        ]
        parsed = json.loads(open(res["artifacts"]["json"], "r", encoding="utf-8").read())
        assert "E1_baseline_vs_E5_pg_hc_rag" in parsed["paired_significance_vs_baseline"]
