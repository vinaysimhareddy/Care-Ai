"""Automated test suite for Laboratory Dashboard AI & RAG Integration."""
from datetime import datetime, timedelta, timezone
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.client import AIInvalidResponseError, AIProviderUnavailableError, ai_client
from app.core.security import create_access_token, get_password_hash
from app.models.assignment import (
    AssignmentStatus,
    LabAssignment,
    LabAssignmentPurpose,
)
from app.models.doctor import DoctorApprovalStatus, DoctorProfile
from app.models.lab import (
    LabOrder,
    LabOrderItem,
    LabOrderPriority,
    LabOrderStatus,
    LabResult,
    LabTest,
)
from app.models.patient import PatientProfile
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.rag_service import rag_service
from scripts.ingest_lab_knowledge import ingest_lab_knowledge_source


def _make_user(
    db: Session,
    email: str,
    role: UserRole,
    full_name: str,
    *,
    is_verified: bool = True,
) -> User:
    user = User(
        email=email.lower(),
        hashed_password=get_password_hash("TestPass123!"),
        full_name=full_name,
        role=role,
        is_active=True,
        is_verified=is_verified,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _auth_headers(user: User) -> dict:
    token = create_access_token(subject=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def _seed_lab_order(db: Session, doctor_user: User, patient_user: User):
    doc_prof = DoctorProfile(
        user_id=doctor_user.id,
        specialization="Internal Medicine",
        license_number=f"LAB-DOC-{doctor_user.id}",
        approval_status=DoctorApprovalStatus.APPROVED,
        consultation_fee=100.0,
    )
    pat_prof = PatientProfile(user_id=patient_user.id, blood_group="O+")
    db.add_all([doc_prof, pat_prof])
    db.flush()

    test = LabTest(
        test_name="Fasting Blood Glucose",
        test_code="GLU-FAST-01",
        category="Biochemistry",
        description="Measures fasting plasma glucose concentration.",
        specimen_type="Serum (SST)",
        reference_range="70 - 99",
        unit="mg/dL",
        preparation_instructions="Fast for 8 to 12 hours before venipuncture.",
        estimated_turnaround_time="2 hours",
        is_active=True,
    )
    db.add(test)
    db.flush()

    order = LabOrder(
        patient_id=pat_prof.id,
        doctor_id=doc_prof.id,
        clinical_notes="Morning fasting screen",
        priority=LabOrderPriority.URGENT,
        status=LabOrderStatus.SAMPLE_PENDING,
        ordered_at=datetime.now(timezone.utc),
    )
    db.add(order)
    db.flush()

    item = LabOrderItem(lab_order_id=order.id, lab_test_id=test.id)
    db.add(item)
    db.commit()
    db.refresh(order)
    return test, order


def test_lab_ai_requires_auth_and_verified_lab_technician_role(client: TestClient, db_session: Session):
    assert client.post("/api/v1/lab/ai/chat", json={"message": "Hello"}).status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/v1/lab/ai/context-summary").status_code == status.HTTP_401_UNAUTHORIZED

    patient = _make_user(db_session, "labai-pat@test.local", UserRole.PATIENT, "Pat")
    doctor = _make_user(db_session, "labai-doc@test.local", UserRole.DOCTOR, "Doc")
    pharmacy = _make_user(db_session, "labai-pharm@test.local", UserRole.PHARMACY_STAFF, "Pharm")
    admin = _make_user(db_session, "labai-admin@test.local", UserRole.ADMIN, "Admin")
    unverified_lab = _make_user(
        db_session, "labai-unverified@test.local", UserRole.LAB_TECHNICIAN, "Unverified Lab", is_verified=False
    )

    for forbidden_user in (patient, doctor, pharmacy, admin, unverified_lab):
        headers = _auth_headers(forbidden_user)
        assert (
            client.post("/api/v1/lab/ai/chat", headers=headers, json={"message": "Queue?"}).status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            client.get("/api/v1/lab/ai/context-summary", headers=headers).status_code
            == status.HTTP_403_FORBIDDEN
        )


def test_lab_ai_retrieves_only_lab_rag_sources_and_catalog_tests(client: TestClient, db_session: Session, monkeypatch):
    admin = _make_user(db_session, "labrag-admin@test.local", UserRole.ADMIN, "Admin")
    lab_tech = _make_user(db_session, "labrag-tech@test.local", UserRole.LAB_TECHNICIAN, "Vinay Lab")
    doctor = _make_user(db_session, "labrag-doc@test.local", UserRole.DOCTOR, "Dr. Ayan")
    patient = _make_user(db_session, "labrag-pat@test.local", UserRole.PATIENT, "Tanmai")
    _test, _order = _seed_lab_order(db_session, doctor, patient)

    monkeypatch.setattr(ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts])

    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="lab-sop-glucose-v1",
            title="Laboratory Glucose Specimen SOP",
            citation="CareAI Lab SOP Manual",
            approval_basis="Approved by laboratory medical director.",
            allowed_roles=[UserRole.LAB_TECHNICIAN],
            content="# Glucose Collection\n" + "Collect serum SST after 8-12 hours fasting and centrifuge promptly. " * 6,
            attests_no_patient_data=True,
        ),
    )
    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="doctor-only-secret-v1",
            title="Doctor Only Protocol",
            citation="Internal Physician Guide",
            approval_basis="Approved for doctors only.",
            allowed_roles=[UserRole.DOCTOR],
            content="# Doctor Secret\n" + "DOCTOR_PRIVATE_PROTOCOL_TOKEN must never appear in lab prompts. " * 6,
            attests_no_patient_data=True,
        ),
    )

    captured = {}

    def fake_generate(*, system_prompt, user_prompt, response_mime_type):
        captured["system"] = system_prompt
        captured["user"] = user_prompt
        return "Fasting Blood Glucose requires an 8 to 12 hour fast using a Serum (SST) specimen [S1]."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_generate)

    res = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech),
        json={"message": "What are the preparation instructions for Fasting Blood Glucose?"},
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["role"] == "LAB_TECHNICIAN"
    assert data["evidence_sufficient"] is True
    assert "GLU-FAST-01" in data["catalog_tests_referenced"]
    assert len(data["sources"]) == 1
    assert data["sources"][0]["source_token"] == "S1"
    assert data["sources"][0]["source_key"] == "lab-sop-glucose-v1"
    assert "DOCTOR_PRIVATE_PROTOCOL_TOKEN" not in captured["user"]
    assert "Fasting Blood Glucose" in captured["user"]


def test_lab_ai_enforces_assignment_scope_and_abstains_when_insufficient(
    client: TestClient, db_session: Session, monkeypatch
):
    lab_tech_assigned = _make_user(db_session, "labscope-a@test.local", UserRole.LAB_TECHNICIAN, "Tech A")
    lab_tech_unassigned = _make_user(db_session, "labscope-b@test.local", UserRole.LAB_TECHNICIAN, "Tech B")
    admin = _make_user(db_session, "labscope-admin@test.local", UserRole.ADMIN, "Admin")
    doctor = _make_user(db_session, "labscope-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "labscope-pat@test.local", UserRole.PATIENT, "Secret Patient Name")
    _test, order = _seed_lab_order(db_session, doctor, patient)

    assignment = LabAssignment(
        lab_order_id=order.id,
        assignee_user_id=lab_tech_assigned.id,
        granted_by_user_id=admin.id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db_session.add(assignment)
    db_session.commit()

    # Unassigned tech cannot target the assigned order
    denied = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech_unassigned),
        json={"message": "Show details for this order", "order_id": order.id},
    )
    assert denied.status_code == status.HTTP_404_NOT_FOUND

    # Summary for unassigned tech shows 0 assigned orders
    unassigned_summary = client.get(
        "/api/v1/lab/ai/context-summary",
        headers=_auth_headers(lab_tech_unassigned),
    )
    assert unassigned_summary.status_code == status.HTTP_200_OK
    assert unassigned_summary.json()["assigned_orders_count"] == 0

    # Unsupported question with no RAG/catalog/order match abstains without calling Gemini
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("Must abstain without calling Gemini")),
    )
    abstain_res = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech_unassigned),
        json={"message": "Explain proprietary quantum immunoassay reagent calibration curve"},
    )
    assert abstain_res.status_code == status.HTTP_200_OK
    assert abstain_res.json()["evidence_sufficient"] is False
    assert "insufficient" in abstain_res.json()["assistant_response"].lower()

    # Assigned tech sees assigned order in prompt and order status/results remain untouched
    captured = {}

    def fake_gen(*, system_prompt, user_prompt, response_mime_type):
        captured["user"] = user_prompt
        return f"Order #{order.id} is assigned for specimen collection (SAMPLE_PENDING)."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_gen)
    assigned_res = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech_assigned),
        json={"message": "What is pending for my assigned order?", "order_id": order.id},
    )
    assert assigned_res.status_code == status.HTTP_200_OK
    assert assigned_res.json()["assigned_orders_count"] == 1
    assert "Secret Patient Name" in captured["user"]

    db_session.refresh(order)
    assert order.status == LabOrderStatus.SAMPLE_PENDING
    assert db_session.query(LabResult).count() == 0


def test_lab_ai_handles_quota_timeout_and_outage_separately(client: TestClient, db_session: Session, monkeypatch):
    lab_tech = _make_user(db_session, "laberr-tech@test.local", UserRole.LAB_TECHNICIAN, "Tech Err")
    doctor = _make_user(db_session, "laberr-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "laberr-pat@test.local", UserRole.PATIENT, "Pat")
    _seed_lab_order(db_session, doctor, patient)
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])

    # 1. Quota / 429
    def raise_quota(**kwargs):
        cause = RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")
        err = AIProviderUnavailableError("provider unavailable")
        err.__cause__ = cause
        raise err

    monkeypatch.setattr(ai_client, "generate_grounded_completion", raise_quota)
    res_429 = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech),
        json={"message": "Explain Fasting Blood Glucose specimen requirements"},
    )
    assert res_429.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    # 2. Timeout / 504
    def raise_timeout(**kwargs):
        cause = TimeoutError("Request timed out")
        err = AIProviderUnavailableError("provider unavailable")
        err.__cause__ = cause
        raise err

    monkeypatch.setattr(ai_client, "generate_grounded_completion", raise_timeout)
    res_504 = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech),
        json={"message": "Explain Fasting Blood Glucose specimen requirements"},
    )
    assert res_504.status_code == status.HTTP_504_GATEWAY_TIMEOUT

    # 3. General outage / 503
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AIProviderUnavailableError("offline")),
    )
    res_503 = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech),
        json={"message": "Explain Fasting Blood Glucose specimen requirements"},
    )
    assert res_503.status_code == status.HTTP_503_SERVICE_UNAVAILABLE

    # 4. Invalid/empty output / 502
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AIInvalidResponseError("empty")),
    )
    res_502 = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(lab_tech),
        json={"message": "Explain Fasting Blood Glucose specimen requirements"},
    )
    assert res_502.status_code == status.HTTP_502_BAD_GATEWAY


def test_lab_ai_conversations_isolated_and_sop_ingestion_safe(
    client: TestClient, db_session: Session, monkeypatch
):
    admin = _make_user(db_session, "labconv-admin@test.local", UserRole.ADMIN, "Admin")
    tech_a = _make_user(db_session, "labconv-a@test.local", UserRole.LAB_TECHNICIAN, "Tech A")
    tech_b = _make_user(db_session, "labconv-b@test.local", UserRole.LAB_TECHNICIAN, "Tech B")
    doctor = _make_user(db_session, "labconv-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "labconv-pat@test.local", UserRole.PATIENT, "Pat")
    _seed_lab_order(db_session, doctor, patient)

    monkeypatch.setattr(ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts])
    source, count, created = ingest_lab_knowledge_source(db_session, admin)
    assert created is True
    assert count >= 1
    assert source.allowed_roles == ["LAB_TECHNICIAN"]

    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: "Specimen rejection rules [S1].",
    )
    r = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(tech_a),
        json={"message": "Explain hemolyzed specimen rejection criteria"},
    )
    assert r.status_code == status.HTTP_200_OK
    conv_id = r.json()["conversation_id"]

    # Tech B cannot read or delete Tech A's thread
    assert (
        client.get(f"/api/v1/lab/ai/conversations/{conv_id}", headers=_auth_headers(tech_b)).status_code
        == status.HTTP_404_NOT_FOUND
    )
    assert (
        client.delete(f"/api/v1/lab/ai/conversations/{conv_id}", headers=_auth_headers(tech_b)).status_code
        == status.HTTP_404_NOT_FOUND
    )

    # Tech A can list and retrieve thread
    listed = client.get("/api/v1/lab/ai/conversations", headers=_auth_headers(tech_a))
    assert listed.status_code == status.HTTP_200_OK
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == conv_id


def test_lab_floating_assistant_uses_catalog_and_handles_critical_panic_results(
    client: TestClient, db_session: Session, monkeypatch
):
    from app.models.lab import ResultFlag
    from app.services.ai.context_retrieval import context_retrieval_service

    admin = _make_user(db_session, "labfloat-admin@test.local", UserRole.ADMIN, "Admin")
    tech = _make_user(db_session, "labfloat-tech@test.local", UserRole.LAB_TECHNICIAN, "Tech Float")
    doctor = _make_user(db_session, "labfloat-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "labfloat-pat@test.local", UserRole.PATIENT, "Pat")
    test, order = _seed_lab_order(db_session, doctor, patient)

    # Create an assigned order with a critical panic LabResult to verify serialization fields
    assignment = LabAssignment(
        lab_order_id=order.id,
        assignee_user_id=tech.id,
        granted_by_user_id=admin.id,
        purpose=LabAssignmentPurpose.VERIFY_RESULTS,
        status=AssignmentStatus.ACTIVE,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    order.status = LabOrderStatus.RESULTS_ENTERED
    db_session.add(assignment)
    db_session.flush()
    order_item = order.items[0]
    panic = LabResult(
        lab_order_item_id=order_item.id,
        test_name=test.test_name,
        numeric_value=420.0,
        unit="mg/dL",
        reference_range="70 - 99",
        result_flag=ResultFlag.CRITICAL,
        entered_by_user_id=tech.id,
        is_critical=True,
    )
    db_session.add(panic)
    db_session.commit()

    # Context summary reports assigned_order_ids accurately
    summary = client.get("/api/v1/lab/ai/context-summary", headers=_auth_headers(tech))
    assert summary.status_code == status.HTTP_200_OK
    assert order.id in summary.json()["assigned_order_ids"]

    # Context retrieval includes critical panic values without AttributeError
    ctx = context_retrieval_service.get_lab_context(db_session, tech, "Fasting Blood Glucose")
    assert "error" not in ctx
    assert len(ctx["critical_panic_alerts"]) == 1
    assert ctx["critical_panic_alerts"][0]["reference"] == "70 - 99"
    assert any(t["test_code"] == "GLU-FAST-01" for t in ctx["catalog_tests"])

    # Floating /ai-assistant/chat receives non-PHI catalog tests even with no RAG chunks
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])
    captured = {}

    def fake_gen(*, system_prompt, user_prompt, response_mime_type):
        captured["user"] = user_prompt
        return "Fasting Blood Glucose (GLU-FAST-01) requires 8-12 hours fasting."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_gen)
    res = client.post(
        "/api/v1/ai-assistant/chat",
        headers=_auth_headers(tech),
        json={"message": "Explain Fasting Blood Glucose prep instructions"},
    )
    assert res.status_code == status.HTTP_200_OK
    assert "GLU-FAST-01" in captured["user"]


def test_lab_ai_handles_catalog_count_and_pending_sample_queries(
    client: TestClient, db_session: Session, monkeypatch
):
    from app.services.ai.context_retrieval import context_retrieval_service

    admin = _make_user(db_session, "labcount-admin@test.local", UserRole.ADMIN, "Admin")
    tech = _make_user(db_session, "labcount-tech@test.local", UserRole.LAB_TECHNICIAN, "Tech Count")
    doctor = _make_user(db_session, "labcount-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "labcount-pat@test.local", UserRole.PATIENT, "Pat")
    _test, order = _seed_lab_order(db_session, doctor, patient)

    assignment = LabAssignment(
        lab_order_id=order.id,
        assignee_user_id=tech.id,
        granted_by_user_id=admin.id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db_session.add(assignment)
    db_session.commit()

    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])
    captured_prompts = []

    def fake_gen(*, system_prompt, user_prompt, response_mime_type):
        captured_prompts.append(user_prompt)
        return "Grounded response."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_gen)

    # 1. "how many tests are there" via dedicated /lab/ai/chat must include active_catalog_tests_count and GLU-FAST-01
    r1 = client.post(
        "/api/v1/lab/ai/chat",
        headers=_auth_headers(tech),
        json={"message": "how many tests are there"},
    )
    assert r1.status_code == status.HTTP_200_OK
    assert r1.json()["evidence_sufficient"] is True
    assert "GLU-FAST-01" in r1.json()["catalog_tests_referenced"]
    assert '"active_catalog_tests_count": 1' in captured_prompts[-1]

    # 2. "how many samples are still pending state" via floating /ai-assistant/chat must include pending order details
    r2 = client.post(
        "/api/v1/ai-assistant/chat",
        headers=_auth_headers(tech),
        json={"message": "how many samples are still pending state"},
    )
    assert r2.status_code == status.HTTP_200_OK
    assert "samples_pending_collection" in captured_prompts[-1]
    assert "pending_sample_orders" in captured_prompts[-1]
    assert "1" in captured_prompts[-1]

    # 3. Context retrieval directly reports active_catalog_tests_count
    ctx = context_retrieval_service.get_lab_context(db_session, tech, "how many tests are there")
    assert ctx["active_catalog_tests_count"] == 1
    assert len(ctx["catalog_tests"]) == 1
