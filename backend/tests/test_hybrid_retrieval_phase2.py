"""Unit and integration tests for Phase 2 Hybrid Retrieval (Dense + FTS/BM25 + RRF)."""
from __future__ import annotations

import pytest

from app.ai.client import AIProviderUnavailableError, ai_client
from app.core.config import settings
from app.core.security import get_password_hash
from app.evaluation.runners.baseline_runner import run_experiment
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.hybrid_retrieval import (
    build_pg_tsquery_string,
    extract_lexical_tokens,
    reciprocal_rank_fusion,
)
from app.services.rag_service import rag_service


def _fake_vec(val: float) -> list[float]:
    return [val] + [0.0] * 767


class TestPhase2HybridRetrieval:
    """Verify RBAC preservation, lexical/acronym recall, RRF fusion, and fallback."""

    def test_lexical_tokenization_and_pg_tsquery_sanitization(self):
        tokens = extract_lexical_tokens("Westgard 1-2s vs 1-3s HbA1c; drop table;--")
        assert "westgard" in tokens
        assert "1-2s" in tokens
        assert "1-3s" in tokens
        assert "hba1c" in tokens

        tsq = build_pg_tsquery_string("HbA1c Westgard 1-2s; DROP TABLE users;--")
        assert ";" not in tsq
        assert "'" not in tsq
        assert "hba1c" in tsq

    def test_rrf_prioritizes_dual_channel_agreement(self):
        fused = reciprocal_rank_fusion(
            dense_ranked_ids=[10, 20, 30],
            lexical_ranked_ids=[20, 40, 10],
            k=60,
        )
        # Chunks 10 and 20 appear in both channels -> highest RRF scores
        top_two = {cid for cid, _ in fused[:2]}
        assert top_two == {10, 20}
        assert 0.0 < fused[0][1] <= 1.0

    def test_hybrid_enforces_pre_retrieval_rbac_strictly(self, db_session, monkeypatch):
        admin = User(
            email="admin.hyb@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Admin Hyb",
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        patient = User(
            email="patient.hyb@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Patient Hyb",
            role=UserRole.PATIENT,
            is_active=True,
            is_verified=True,
        )
        lab_tech = User(
            email="lab.hyb@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Lab Hyb",
            role=UserRole.LAB_TECHNICIAN,
            is_active=True,
            is_verified=True,
        )
        db_session.add_all([admin, patient, lab_tech])
        db_session.flush()

        # Mock uniform embedding vectors so dense scores are tied/weak while FTS distinguishes acronyms
        def _flat_embed(texts, task_type):
            return [[1.0 if i == 0 else 0.0 for i in range(768)] for _ in texts]

        monkeypatch.setattr(ai_client, "embed_texts", _flat_embed)

        rag_service.add_approved_source(
            db_session,
            admin,
            KnowledgeSourceCreate(
                source_key="hyb-lab-westgard",
                title="Westgard Analyzer QC Manual",
                citation="Lab QC-9",
                approval_basis="Lab policy",
                allowed_roles=[UserRole.LAB_TECHNICIAN],
                content=(
                    "Laboratory Quality Control SOP: Westgard 1-2s warning triggers trend review prior to release, "
                    "whereas 1-3s or 2-2s violations mandate immediate analytical run rejection."
                ),
                attests_no_patient_data=True,
            ),
        )
        rag_service.add_approved_source(
            db_session,
            admin,
            KnowledgeSourceCreate(
                source_key="hyb-patient-guide",
                title="Patient Blood Draw Prep",
                citation="Pat Guide-1",
                approval_basis="Patient education",
                allowed_roles=[UserRole.PATIENT],
                content=(
                    "Patient Portal Fasting Preparation Guide: Fast 8 to 12 hours before lipid or metabolic blood "
                    "testing with plain water permitted and no caloric drinks."
                ),
                attests_no_patient_data=True,
            ),
        )

        # Patient searching exact lab terms must NEVER retrieve lab-only document via FTS
        pat_results = rag_service.retrieve(
            db_session,
            patient,
            "Westgard 1-2s warning 1-3s analytical run",
            retrieval_mode="hybrid",
        )
        assert all(ev.source_key != "hyb-lab-westgard" for ev in pat_results)

        # Authorized lab technician retrieves exact acronym document via hybrid RRF
        lab_results = rag_service.retrieve(
            db_session,
            lab_tech,
            "Westgard 1-2s warning",
            retrieval_mode="hybrid",
        )
        assert len(lab_results) == 1
        assert lab_results[0].source_key == "hyb-lab-westgard"
        assert "dense" in lab_results[0].retrieval_channels
        assert "fts" in lab_results[0].retrieval_channels

    def test_hybrid_acronym_rescue_and_embedding_fallback(self, db_session, monkeypatch):
        admin = User(
            email="admin.acro@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Admin Acro",
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        pharm = User(
            email="pharm.acro@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Pharm Acro",
            role=UserRole.PHARMACY_STAFF,
            is_active=True,
            is_verified=True,
        )
        db_session.add_all([admin, pharm])
        db_session.flush()

        # Orthogonal query vector vs document vector (< 0.42 dense cosine similarity)
        def _doc_or_query_embed(texts, task_type):
            if task_type == "RETRIEVAL_DOCUMENT":
                return [[1.0 if i == 0 else 0.0 for i in range(768)] for _ in texts]
            return [[0.0, 1.0] + [0.0] * 766 for _ in texts]

        monkeypatch.setattr(ai_client, "embed_texts", _doc_or_query_embed)

        rag_service.add_approved_source(
            db_session,
            admin,
            KnowledgeSourceCreate(
                source_key="hyb-pharm-lasa",
                title="Pharmacy LASA & FEFO SOP",
                citation="Pharm SOP-LASA",
                approval_basis="Formulary policy",
                allowed_roles=[UserRole.PHARMACY_STAFF],
                content=(
                    "Pharmacy Dispensing & Inventory SOP: Use Tall-Man lettering for Look-Alike Sound-Alike (LASA) "
                    "drugs HydrOXYzine vs HydrALAZINE and follow First-Expired, First-Out (FEFO) rotation."
                ),
                attests_no_patient_data=True,
            ),
        )

        # Dense-only fails when dense similarity is below threshold (0.0 < 0.42)
        assert rag_service.retrieve(
            db_session, pharm, "HydrOXYzine LASA", retrieval_mode="dense"
        ) == []

        # Hybrid rescues via FTS/BM25 lexical match while preserving RBAC
        hyb = rag_service.retrieve(
            db_session, pharm, "HydrOXYzine LASA", retrieval_mode="hybrid"
        )
        assert len(hyb) == 1
        assert hyb[0].source_key == "hyb-pharm-lasa"
        assert "fts" in hyb[0].retrieval_channels

        # If Gemini embeddings temporarily error, hybrid degrades gracefully to lexical FTS
        def _failing_embed(texts, task_type):
            raise AIProviderUnavailableError("Embedding outage")

        monkeypatch.setattr(ai_client, "embed_texts", _failing_embed)
        fallback_hyb = rag_service.retrieve(
            db_session, pharm, "HydrOXYzine LASA", retrieval_mode="hybrid"
        )
        assert len(fallback_hyb) == 1
        assert fallback_hyb[0].source_key == "hyb-pharm-lasa"

        # Default dense mode remains unchanged (returns empty on outage)
        assert settings.RAG_RETRIEVAL_MODE == "dense"
        assert rag_service.retrieve(db_session, pharm, "HydrOXYzine LASA") == []

    def test_e2_hybrid_dry_run_experiment_executes_cleanly(self, tmp_path):
        res = run_experiment(
            config_name="E2_hybrid",
            mode="dry-run",
            limit=25,
            resume_checkpoint=tmp_path / "e2_smoke.json",
            output_dir=tmp_path,
            experiment_name="E2_smoke",
        )
        assert res["summary"]["total_queries"] == 25
        assert res["summary"]["overall"]["security"]["unauthorized_retrieval_rate"] == 0.0
        assert (tmp_path / "E2_smoke_results.json").exists()
        assert (tmp_path / "E2_smoke_summary.md").exists()
