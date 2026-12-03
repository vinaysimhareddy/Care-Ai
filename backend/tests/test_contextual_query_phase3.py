"""Unit and integration tests for Phase 3 Contextual Chunking & Query Intelligence."""
from __future__ import annotations

from app.ai.client import ai_client
from app.core.security import get_password_hash
from app.evaluation.runners.baseline_runner import run_experiment
from app.models.rag import KnowledgeChunk
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.contextual_chunking import (
    build_context_prefix,
    build_contextual_parent_child_chunks,
)
from app.services.query_intelligence import (
    generate_hyde_query,
    generate_multi_queries,
    normalize_medical_query,
)
from app.services.rag_service import rag_service


class TestPhase3QueryIntelligence:
    """Verify clinical query normalization, safe abbreviations, and HyDE default guard."""

    def test_unambiguous_abbreviation_normalization_keeps_original(self):
        bundle = normalize_medical_query("What tube is used for CBC and HbA1c TAT?")
        assert bundle.original_query == "What tube is used for CBC and HbA1c TAT?"
        assert "complete blood count" in bundle.normalized_query
        assert "glycated hemoglobin" in bundle.normalized_query
        assert "turnaround time" in bundle.normalized_query
        assert bundle.query_variants[0] == bundle.original_query
        assert len(bundle.query_variants) == 2

    def test_ambiguous_acronyms_are_not_blindly_expanded(self):
        bundle = normalize_medical_query("Check MS PE OD policy")
        assert bundle.expanded_terms == []
        assert bundle.normalized_query == "Check MS PE OD policy"

    def test_multi_query_generates_bounded_variants(self):
        variants = generate_multi_queries(
            "What fasting rules apply for CBC turnaround?",
            max_queries=3,
            use_llm=False,
        )
        assert 2 <= len(variants) <= 3
        assert variants[0].startswith("What fasting rules")

    def test_hyde_disabled_by_default(self):
        assert generate_hyde_query("Westgard 1-2s check") is None


class TestPhase3ContextualChunking:
    """Verify parent-child alignment and non-PHI contextual prefixes."""

    def test_contextual_parent_child_builds_hierarchy_and_prefixes(self):
        content = (
            "## Specimen Mixing Protocol\n"
            + ("Collect CBC blood in lavender-top EDTA tubes and invert gently 8 to 10 times. " * 14)
            + "\n\n## Transport Temperature\n"
            + "Maintain cold-chain refrigerated samples at 2 to 8 degrees Celsius without freezing."
        )
        blueprints = build_contextual_parent_child_chunks(
            title="CareAI Lab Specimen SOP",
            citation="SOP-SPEC-01",
            allowed_roles=["LAB_TECHNICIAN"],
            content=content,
            include_parent_child=True,
        )
        parents = [b for b in blueprints if b.chunk_role == "parent"]
        children = [b for b in blueprints if b.chunk_role == "child"]
        assert len(parents) >= 2
        assert len(children) >= 3
        for child in children:
            assert child.parent_chunk_index is not None
            assert "[Document: CareAI Lab Specimen SOP" in (child.context_prefix or "")
            assert "LAB_TECHNICIAN" in (child.context_prefix or "")
            assert child.indexed_text.startswith("[Document:")

        prefix = build_context_prefix(
            title="Pharmacy SOP",
            citation="SOP-DISP-01",
            section="LASA Safety",
            allowed_roles=["PHARMACY_STAFF"],
        )
        assert "PHARMACY_STAFF" in prefix
        assert "LASA Safety" in prefix


class TestPhase3RAGServiceIntegration:
    """Verify contextual ingestion, parent-child resolution, normalization, and E3 runner."""

    def test_contextual_parent_child_dedup_and_rbac(self, db_session, monkeypatch):
        admin = User(
            email="admin.p3@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Admin P3",
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        lab_tech = User(
            email="lab.p3@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Lab P3",
            role=UserRole.LAB_TECHNICIAN,
            is_active=True,
            is_verified=True,
        )
        patient = User(
            email="pat.p3@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Pat P3",
            role=UserRole.PATIENT,
            is_active=True,
            is_verified=True,
        )
        db_session.add_all([admin, lab_tech, patient])
        db_session.flush()

        def _embed(texts, task_type):
            return [[1.0 if i == 0 else 0.0 for i in range(768)] for _ in texts]

        monkeypatch.setattr(ai_client, "embed_texts", _embed)

        long_cbc = (
            "## Hematology Protocol\n"
            + ("Collect CBC blood in lavender-top EDTA tubes and invert 8 to 10 times gently. " * 12)
        )
        source, count, created = rag_service.add_approved_source(
            db_session,
            admin,
            KnowledgeSourceCreate(
                source_key="p3-lab-cbc",
                title="Phase 3 Lab SOP",
                citation="SOP-P3",
                approval_basis="Phase 3 verification",
                allowed_roles=[UserRole.LAB_TECHNICIAN],
                content=long_cbc,
                attests_no_patient_data=True,
            ),
            contextual_chunking=True,
            parent_child=True,
        )
        assert created is True
        db_chunks = db_session.query(KnowledgeChunk).filter(KnowledgeChunk.source_id == source.id).all()
        assert count == len(db_chunks)
        assert any(c.chunk_role == "parent" for c in db_chunks)
        assert any(c.chunk_role == "child" for c in db_chunks)

        # Multiple matching children from one parent coalesce to a single deduplicated parent chunk
        results = rag_service.retrieve(
            db_session,
            lab_tech,
            "EDTA tubes gentle inversion CBC",
            retrieval_mode="hybrid",
            use_query_normalization=True,
            use_parent_child=True,
        )
        assert len(results) == 1
        assert "Collect CBC blood" in results[0].content
        assert len(results[0].content) > 480  # Returned expanded parent rather than cropped 480-char child

        # RBAC strictly blocks unauthorized role even under parent-child + normalization
        assert (
            rag_service.retrieve(
                db_session,
                patient,
                "EDTA tubes CBC",
                retrieval_mode="hybrid",
                use_query_normalization=True,
                use_parent_child=True,
            )
            == []
        )

    def test_query_normalization_boosts_acronym_embedding_match(self, db_session, monkeypatch):
        admin = User(
            email="admin.norm@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Admin Norm",
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        doctor = User(
            email="doc.norm@careai.example",
            hashed_password=get_password_hash("Pass123!"),
            full_name="Doc Norm",
            role=UserRole.DOCTOR,
            is_active=True,
            is_verified=True,
        )
        db_session.add_all([admin, doctor])
        db_session.flush()

        def _semantic_mock(texts, task_type):
            vecs = []
            for t in texts:
                low = t.lower()
                if "glycated hemoglobin" in low:
                    vecs.append([1.0] + [0.0] * 767)
                else:
                    vecs.append([0.0, 1.0] + [0.0] * 766)
            return vecs

        monkeypatch.setattr(ai_client, "embed_texts", _semantic_mock)

        rag_service.add_approved_source(
            db_session,
            admin,
            KnowledgeSourceCreate(
                source_key="p3-doc-a1c",
                title="Diabetes Monitoring SOP",
                citation="SOP-DM",
                approval_basis="Clinical guideline",
                allowed_roles=[UserRole.DOCTOR],
                content=(
                    "Measure glycated hemoglobin every 3 months when glycemic target is not met and every "
                    "6 months once stable glycemic control is maintained cleanly."
                ),
                attests_no_patient_data=True,
            ),
            contextual_chunking=False,
            parent_child=False,
        )

        # Without normalization, abbreviation-only dense query misses full medical phrase embedding
        assert (
            rag_service.retrieve(
                db_session,
                doctor,
                "HbA1c frequency?",
                retrieval_mode="dense",
                use_query_normalization=False,
            )
            == []
        )

        # With medical normalization enabled, batched variant matches cleanly
        hits = rag_service.retrieve(
            db_session,
            doctor,
            "HbA1c frequency?",
            retrieval_mode="dense",
            use_query_normalization=True,
        )
        assert len(hits) == 1
        assert hits[0].source_key == "p3-doc-a1c"

    def test_e3_contextual_dry_run_experiment(self, tmp_path):
        res = run_experiment(
            config_name="E3_contextual",
            mode="dry-run",
            limit=25,
            resume_checkpoint=tmp_path / "e3_smoke.json",
            output_dir=tmp_path,
            experiment_name="E3_smoke",
        )
        assert res["summary"]["total_queries"] == 25
        assert res["summary"]["overall"]["security"]["unauthorized_retrieval_rate"] == 0.0
        assert (tmp_path / "E3_smoke_summary.md").exists()
