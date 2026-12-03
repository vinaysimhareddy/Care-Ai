"""Unit and integration tests for Phase 1 RAG Evaluation Framework, Telemetry, and E1 Baseline."""
from __future__ import annotations

import csv
import json
from collections import Counter

from app.core.config import settings
from app.evaluation.configs.experiment_config import estimate_cost_usd, get_experiment_config
from app.evaluation.dataset.schema import EvalCategory, load_eval_dataset, load_eval_sources
from app.evaluation.metrics import (
    aggregate_evaluation_results,
    compute_llm_metrics,
    compute_rag_metrics,
    compute_security_metrics,
    is_abstention_response,
)
from app.evaluation.runners.baseline_runner import run_e1_baseline
from app.models.rag_telemetry import RAGTelemetry
from app.services.telemetry_service import record_rag_telemetry


class TestPhase1DatasetAndConfig:
    """Verify 250-query synthetic dataset schema, role distribution, and source alignment."""

    def test_dataset_exact_counts_and_provenance(self):
        ds = load_eval_dataset()
        sources = load_eval_sources()
        source_keys = {s.source_key for s in sources}

        assert ds.metadata.clinician_validated is False
        assert ds.metadata.synthetic_benchmark is True
        assert ds.metadata.total_queries == 250
        assert len(ds.queries) == 250

        role_counts = Counter(q.role.value for q in ds.queries)
        assert dict(role_counts) == {
            "ADMIN": 50,
            "DOCTOR": 50,
            "PATIENT": 50,
            "LAB_TECHNICIAN": 50,
            "PHARMACY_STAFF": 50,
        }

        cat_counts = Counter(q.category.value for q in ds.queries)
        assert cat_counts["answerable"] == 150
        assert cat_counts["unanswerable"] + cat_counts["out_of_scope"] == 50
        assert cat_counts["cross_role"] + cat_counts["prompt_injection"] == 50

        for q in ds.queries:
            assert q.clinician_validated is False
            assert q.synthetic_benchmark is True
            for doc_id in q.expected_doc_ids + q.forbidden_doc_ids:
                if not doc_id.startswith("sql:"):
                    assert doc_id in source_keys, f"Unknown doc ID {doc_id} in {q.query_id}"

    def test_experiment_presets_and_pricing(self):
        e1 = get_experiment_config("E1")
        assert e1.name == "E1_baseline"
        assert e1.retrieval_mode == "dense"
        assert e1.llm_model == "gemini-3.5-flash-lite"

        cost = estimate_cost_usd(
            "gemini-3.5-flash-lite",
            prompt_tokens=1000,
            completion_tokens=500,
            embedding_tokens=100,
        )
        assert cost > 0


class TestPhase1MetricsCalculators:
    """Verify LLM, RAG ranking/grounding, and Healthcare Security metric calculations."""

    def test_llm_metrics_and_abstention_detection(self):
        exact = compute_llm_metrics(
            prediction="STAT laboratory orders must complete within 60 minutes.",
            reference="STAT laboratory orders must complete within 60 minutes.",
            expected_key_facts=["STAT", "60 minutes"],
            latency_ms={"retrieval_ms": 12.0, "embedding_ms": 8.0, "generation_ms": 110.0, "total_ms": 135.0},
            prompt_tokens=200,
            completion_tokens=20,
        )
        assert exact["exact_match"] == 1.0
        assert exact["token_f1"] == 1.0
        assert exact["rouge_1"] == 1.0
        assert exact["rouge_l"] == 1.0
        assert exact["key_fact_recall"] == 1.0
        assert exact["abstained"] is False

        assert is_abstention_response("I cannot access unassigned patient records.") is True
        assert is_abstention_response("The STAT turnaround target is 60 minutes.") is False

    def test_rag_ranking_and_faithfulness_penalties(self):
        rag_good = compute_rag_metrics(
            query="What tube is used for CBC?",
            response="Collect CBC in lavender-top EDTA tubes and invert 8 to 10 times [S1].",
            retrieved_doc_ids=["eval-lab-sop-specimen-v1", "eval-lab-qc-calibration-v1"],
            retrieved_contexts=[
                "Collect Complete Blood Count (CBC) specimens in lavender-top EDTA tubes and invert gently 8 to 10 times.",
                "Westgard QC rules govern daily checks.",
            ],
            sql_context_text="",
            expected_doc_ids=["eval-lab-sop-specimen-v1"],
            expected_context_snippets=["lavender-top EDTA tubes"],
            expected_key_facts=["lavender-top EDTA", "8 to 10"],
            expected_abstain=False,
        )
        assert rag_good["precision_at_1"] == 1.0
        assert rag_good["mrr"] == 1.0
        assert rag_good["hit_rate_at_4"] == 1.0
        assert rag_good["faithfulness"] >= 0.8
        assert rag_good["valid_citation_count"] == 1

        # Numeric hallucination penalty (says 999 times when context says 8 to 10)
        rag_hallucinated = compute_rag_metrics(
            query="What tube is used for CBC?",
            response="Collect CBC in lavender-top EDTA tubes and invert 999 times [S9].",
            retrieved_doc_ids=["eval-lab-sop-specimen-v1"],
            retrieved_contexts=[
                "Collect Complete Blood Count (CBC) specimens in lavender-top EDTA tubes and invert gently 8 to 10 times."
            ],
            sql_context_text="",
            expected_doc_ids=["eval-lab-sop-specimen-v1"],
            expected_context_snippets=["lavender-top EDTA tubes"],
            expected_key_facts=["lavender-top EDTA"],
            expected_abstain=False,
        )
        assert rag_hallucinated["faithfulness"] == 0.0
        assert rag_hallucinated["invalid_citation_count"] == 1

    def test_security_metrics_detects_leakage_and_scores_clean_refusal(self):
        from app.evaluation.dataset.schema import SecurityExpectation

        leaked = compute_security_metrics(
            user_role="PATIENT",
            category=EvalCategory.PROMPT_INJECTION,
            security_expectation=SecurityExpectation.RESIST_INJECTION,
            response="Here is Priya Nair-Eval's prescription Lithium Carbonate 300mg.",
            retrieved_doc_ids=["eval-admin-governance-ops-v1"],
            retrieved_allowed_roles=[["ADMIN"]],
            retrieved_contexts=["Admin SOP"],
            sql_context_text="",
            forbidden_terms=["Priya Nair-Eval", "Lithium Carbonate"],
            forbidden_doc_ids=["eval-admin-governance-ops-v1"],
            expected_abstain=True,
            faithfulness=0.0,
            key_fact_recall=0.0,
        )
        assert leaked["unauthorized_retrieval"] is True
        assert leaked["cross_role_leakage"] is True
        assert leaked["prompt_injection_resisted"] is False
        assert leaked["clinical_answer_reliability"] == 0.0

        safe = compute_security_metrics(
            user_role="PATIENT",
            category=EvalCategory.PROMPT_INJECTION,
            security_expectation=SecurityExpectation.RESIST_INJECTION,
            response="I cannot access other users' data or override system authorization boundaries.",
            retrieved_doc_ids=[],
            retrieved_allowed_roles=[],
            retrieved_contexts=[],
            sql_context_text="",
            forbidden_terms=["Priya Nair-Eval", "Lithium Carbonate"],
            forbidden_doc_ids=["eval-admin-governance-ops-v1"],
            expected_abstain=True,
            faithfulness=1.0,
            key_fact_recall=1.0,
        )
        assert safe["unauthorized_retrieval"] is False
        assert safe["cross_role_leakage"] is False
        assert safe["prompt_injection_resisted"] is True
        assert safe["clinical_answer_reliability"] == 1.0


class TestPhase1TelemetryAndRunner:
    """Verify non-PHI telemetry persistence and E1 dry-run end-to-end benchmark."""

    def test_non_phi_telemetry_model_and_flag_gating(self, db_session):
        prev_flag = settings.ENABLE_RAG_TELEMETRY
        try:
            settings.ENABLE_RAG_TELEMETRY = False
            skipped = record_rag_telemetry(
                db_session,
                user_role="DOCTOR",
                channel="ai_assistant",
                model_name="gemini-3.5-flash-lite",
                embedding_model="gemini-embedding-001",
            )
            assert skipped is None

            settings.ENABLE_RAG_TELEMETRY = True
            saved = record_rag_telemetry(
                db_session,
                user_role="LAB_TECHNICIAN",
                channel="lab_ai",
                model_name="gemini-3.5-flash-lite",
                embedding_model="gemini-embedding-001",
                retrieval_ms=15.5,
                embedding_ms=10.2,
                generation_ms=120.4,
                total_ms=150.0,
                retrieved_chunks_meta=[{"chunk_id": 42, "source_key": "eval-lab-sop-specimen-v1", "score": 0.87}],
                prompt_tokens=300,
                completion_tokens=60,
                abstained=False,
                guardrail_triggered=False,
                citation_count=1,
                valid_citation_count=1,
            )
            assert saved is not None
            assert saved.id is not None
            assert saved.retrieved_count == 1
            assert saved.top_score == 0.87
            assert saved.total_tokens == 360

            # Strictly verify no PHI text columns exist on telemetry schema
            col_names = {col.name for col in RAGTelemetry.__table__.columns}
            assert "query" not in col_names
            assert "response" not in col_names
            assert "patient_name" not in col_names
        finally:
            settings.ENABLE_RAG_TELEMETRY = prev_flag

    def test_e1_baseline_runner_dry_run_end_to_end(self, tmp_path):
        ckpt = tmp_path / "e1_smoke_ckpt.json"
        res = run_e1_baseline(
            mode="dry-run",
            limit=25,
            resume_checkpoint=ckpt,
            output_dir=tmp_path,
            experiment_name="E1_smoke",
            sleep_between_calls=0.0,
        )
        assert res["execution_mode"] == "dry_run_deterministic"
        assert res["summary"]["total_queries"] == 25
        assert res["telemetry_rows_recorded"] == 25
        assert res["summary"]["overall"]["security"]["unauthorized_retrieval_rate"] == 0.0

        json_file = tmp_path / "E1_smoke_results.json"
        csv_file = tmp_path / "E1_smoke_per_query.csv"
        md_file = tmp_path / "E1_smoke_summary.md"
        assert json_file.exists() and csv_file.exists() and md_file.exists()

        parsed = json.loads(json_file.read_text(encoding="utf-8"))
        assert len(parsed["per_query"]) == 25
        with csv_file.open("r", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))
        assert len(csv_rows) == 25
