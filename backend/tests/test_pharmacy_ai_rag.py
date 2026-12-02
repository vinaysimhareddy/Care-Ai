"""Automated test suite for Pharmacy Dashboard AI, RAG, and Live Inventory Integration."""
from datetime import datetime, timedelta, timezone
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.client import AIInvalidResponseError, AIProviderUnavailableError, ai_client
from app.core.security import create_access_token, get_password_hash
from app.models.assignment import (
    AssignmentStatus,
    PharmacyAssignment,
    PharmacyAssignmentPurpose,
)
from app.models.doctor import DoctorApprovalStatus, DoctorProfile
from app.models.patient import PatientProfile
from app.models.pharmacy_inventory import PharmacyInventory
from app.models.prescription import Prescription, PrescriptionItem, PrescriptionStatus
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate
from app.services.rag_service import rag_service
from scripts.ingest_pharmacy_knowledge import (
    ingest_pharmacy_knowledge_source,
    seed_default_pharmacy_inventory,
)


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


def _seed_rx_and_inventory(db: Session, doctor_user: User, patient_user: User):
    doc_prof = DoctorProfile(
        user_id=doctor_user.id,
        specialization="Cardiology",
        license_number=f"PHARM-DOC-{doctor_user.id}",
        approval_status=DoctorApprovalStatus.APPROVED,
        consultation_fee=150.0,
    )
    pat_prof = PatientProfile(user_id=patient_user.id, blood_group="B+")
    db.add_all([doc_prof, pat_prof])
    db.flush()

    rx = Prescription(
        patient_id=pat_prof.id,
        doctor_id=doc_prof.id,
        diagnosis="Essential Hypertension",
        clinical_notes="Verify renal panel before dispensing",
        status=PrescriptionStatus.PRESCRIBED,
    )
    db.add(rx)
    db.flush()

    item = PrescriptionItem(
        prescription_id=rx.id,
        medication_name="Lisinopril 20mg",
        drug_name="Lisinopril",
        dosage="20 mg",
        frequency="Once daily",
        duration="30 days",
        route_of_administration="Oral",
        instructions="Take every morning with water",
    )
    db.add(item)

    inv = PharmacyInventory(
        medicine_name="Lisinopril 20mg",
        generic_name="Lisinopril",
        category="ACE Inhibitor",
        dosage_form="Tablet",
        strength="20 mg",
        stock_quantity=88,
        unit="tablets",
        reorder_level=25,
        storage_instructions="Store at 20C-25C away from moisture.",
        precautions="Monitor potassium and renal function.",
        requires_prescription=True,
        is_active=True,
    )
    low_inv = PharmacyInventory(
        medicine_name="Metformin 500mg",
        generic_name="Metformin",
        category="Antidiabetic",
        dosage_form="Tablet",
        strength="500 mg",
        stock_quantity=10,
        unit="tablets",
        reorder_level=20,
        storage_instructions="Store dry at room temperature.",
        requires_prescription=True,
        is_active=True,
    )
    db.add_all([inv, low_inv])
    db.commit()
    db.refresh(rx)
    db.refresh(inv)
    return rx, inv


def test_pharmacy_ai_and_inventory_enforce_auth_and_role_isolation(
    client: TestClient, db_session: Session
):
    assert client.post("/api/v1/pharmacy/ai/chat", json={"message": "Hello"}).status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/v1/pharmacy/inventory").status_code == status.HTTP_401_UNAUTHORIZED

    patient = _make_user(db_session, "pharmai-pat@test.local", UserRole.PATIENT, "Pat")
    doctor = _make_user(db_session, "pharmai-doc@test.local", UserRole.DOCTOR, "Doc")
    lab_tech = _make_user(db_session, "pharmai-lab@test.local", UserRole.LAB_TECHNICIAN, "Lab")
    admin = _make_user(db_session, "pharmai-admin@test.local", UserRole.ADMIN, "Admin")
    unverified_pharm = _make_user(
        db_session, "pharmai-unverified@test.local", UserRole.PHARMACY_STAFF, "Unverified Pharm", is_verified=False
    )

    for forbidden_user in (patient, doctor, lab_tech, admin, unverified_pharm):
        headers = _auth_headers(forbidden_user)
        assert (
            client.post("/api/v1/pharmacy/ai/chat", headers=headers, json={"message": "Stock?"}).status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            client.get("/api/v1/pharmacy/ai/context-summary", headers=headers).status_code
            == status.HTTP_403_FORBIDDEN
        )

    for inv_forbidden in (patient, doctor, lab_tech, unverified_pharm):
        assert (
            client.get("/api/v1/pharmacy/inventory", headers=_auth_headers(inv_forbidden)).status_code
            == status.HTTP_403_FORBIDDEN
        )


def test_pharmacy_inventory_endpoint_and_ai_rag_filtering(
    client: TestClient, db_session: Session, monkeypatch
):
    admin = _make_user(db_session, "pharmrag-admin@test.local", UserRole.ADMIN, "Admin")
    pharm_user = _make_user(db_session, "pharmrag-staff@test.local", UserRole.PHARMACY_STAFF, "K. Pujita")
    doctor = _make_user(db_session, "pharmrag-doc@test.local", UserRole.DOCTOR, "Dr. Ayan")
    patient = _make_user(db_session, "pharmrag-pat@test.local", UserRole.PATIENT, "Tanmai")
    _rx, inv = _seed_rx_and_inventory(db_session, doctor, patient)

    # Live inventory API filters correctly
    inv_all = client.get("/api/v1/pharmacy/inventory", headers=_auth_headers(pharm_user))
    assert inv_all.status_code == status.HTTP_200_OK
    assert len(inv_all.json()) == 2

    inv_low = client.get("/api/v1/pharmacy/inventory?low_stock_only=true", headers=_auth_headers(pharm_user))
    assert inv_low.status_code == status.HTTP_200_OK
    assert [item["medicine_name"] for item in inv_low.json()] == ["Metformin 500mg"]

    monkeypatch.setattr(ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts])
    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="pharmacy-lisinopril-guide-v1",
            title="Pharmacy ACE Inhibitor Dispensing Guide",
            citation="CareAI Formulary Handbook",
            approval_basis="Approved by Chief Clinical Pharmacist.",
            allowed_roles=[UserRole.PHARMACY_STAFF],
            content="# Lisinopril\n" + "Store at 20C-25C. Monitor potassium and counsel on persistent dry cough. " * 6,
            attests_no_patient_data=True,
        ),
    )
    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="lab-only-secret-v1",
            title="Lab Only Guide",
            citation="Internal Lab Guide",
            approval_basis="Approved for lab only.",
            allowed_roles=[UserRole.LAB_TECHNICIAN],
            content="# Lab Secret\n" + "LAB_ONLY_SECRET_MARKER must never appear in pharmacy prompts. " * 6,
            attests_no_patient_data=True,
        ),
    )

    captured = {}

    def fake_generate(*, system_prompt, user_prompt, response_mime_type):
        captured["system"] = system_prompt
        captured["user"] = user_prompt
        return (
            "General Medicine Information: Lisinopril is an ACE inhibitor; store at 20C-25C [S1]. "
            "Current Stock: 88 tablets available."
        )

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_generate)

    res = client.post(
        "/api/v1/pharmacy/ai/chat",
        headers=_auth_headers(pharm_user),
        json={"message": "What is the storage and available stock for Lisinopril?"},
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["role"] == "PHARMACY_STAFF"
    assert data["evidence_sufficient"] is True
    assert "Lisinopril 20mg" in data["inventory_items_referenced"]
    assert len(data["sources"]) == 1
    assert data["sources"][0]["source_token"] == "S1"
    assert "LAB_ONLY_SECRET_MARKER" not in captured["user"]
    assert '"stock_quantity": 88' in captured["user"]
    assert "General Medicine & Formulary Information" in captured["system"]
    assert "Patient-Specific Prescription Instructions" in captured["system"]
    assert "referring any ambiguous" in captured["system"].lower()

    # Verify inventory stock was not modified
    db_session.refresh(inv)
    assert inv.stock_quantity == 88


def test_pharmacy_ai_enforces_assignment_scope_and_abstains_when_insufficient(
    client: TestClient, db_session: Session, monkeypatch
):
    admin = _make_user(db_session, "pharmscope-admin@test.local", UserRole.ADMIN, "Admin")
    pharm_assigned = _make_user(db_session, "pharmscope-a@test.local", UserRole.PHARMACY_STAFF, "Pharm A")
    pharm_unassigned = _make_user(db_session, "pharmscope-b@test.local", UserRole.PHARMACY_STAFF, "Pharm B")
    doctor = _make_user(db_session, "pharmscope-doc@test.local", UserRole.DOCTOR, "Dr. Ayan")
    patient = _make_user(db_session, "pharmscope-pat@test.local", UserRole.PATIENT, "Private Patient")
    rx, _inv = _seed_rx_and_inventory(db_session, doctor, patient)

    assignment = PharmacyAssignment(
        prescription_id=rx.id,
        assignee_user_id=pharm_assigned.id,
        granted_by_user_id=admin.id,
        purpose=PharmacyAssignmentPurpose.REVIEW_PRESCRIPTION,
        status=AssignmentStatus.ACTIVE,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db_session.add(assignment)
    db_session.commit()

    # Unassigned staff cannot inspect unassigned prescription
    denied = client.post(
        "/api/v1/pharmacy/ai/chat",
        headers=_auth_headers(pharm_unassigned),
        json={"message": "Review this prescription", "prescription_id": rx.id},
    )
    assert denied.status_code == status.HTTP_404_NOT_FOUND

    # Summary shows 0 assigned prescriptions for unassigned staff
    unassigned_summary = client.get(
        "/api/v1/pharmacy/ai/context-summary",
        headers=_auth_headers(pharm_unassigned),
    )
    assert unassigned_summary.status_code == status.HTTP_200_OK
    assert unassigned_summary.json()["assigned_prescriptions_count"] == 0

    # Insufficient evidence abstains without calling Gemini
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("Must abstain without calling Gemini")),
    )
    abstain_res = client.post(
        "/api/v1/pharmacy/ai/chat",
        headers=_auth_headers(pharm_unassigned),
        json={"message": "Explain investigational monoclonal compound XYZ-999 dosing"},
    )
    assert abstain_res.status_code == status.HTTP_200_OK
    assert abstain_res.json()["evidence_sufficient"] is False
    assert "insufficient" in abstain_res.json()["assistant_response"].lower()

    # Assigned staff sees exact prescription dosage/frequency/duration in prompt, and Rx remains immutable
    captured = {}

    def fake_gen(*, system_prompt, user_prompt, response_mime_type):
        captured["user"] = user_prompt
        return "Patient-Specific Prescription Instructions: Lisinopril 20mg, 20 mg, Once daily for 30 days."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_gen)
    assigned_res = client.post(
        "/api/v1/pharmacy/ai/chat",
        headers=_auth_headers(pharm_assigned),
        json={"message": "Explain dosage and duration for this prescription", "prescription_id": rx.id},
    )
    assert assigned_res.status_code == status.HTTP_200_OK
    assert assigned_res.json()["assigned_prescriptions_count"] == 1
    assert '"dosage": "20 mg"' in captured["user"]
    assert '"frequency": "Once daily"' in captured["user"]
    assert '"duration": "30 days"' in captured["user"]

    db_session.refresh(rx)
    assert rx.status == PrescriptionStatus.PRESCRIBED


def test_pharmacy_ai_handles_quota_timeout_and_outage_separately(
    client: TestClient, db_session: Session, monkeypatch
):
    pharm_user = _make_user(db_session, "pharmerr@test.local", UserRole.PHARMACY_STAFF, "Pharm Err")
    doctor = _make_user(db_session, "pharmerr-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "pharmerr-pat@test.local", UserRole.PATIENT, "Pat")
    _seed_rx_and_inventory(db_session, doctor, patient)
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])

    # 1. Quota / 429
    def raise_quota(**kwargs):
        cause = RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")
        err = AIProviderUnavailableError("provider unavailable")
        err.__cause__ = cause
        raise err

    monkeypatch.setattr(ai_client, "generate_grounded_completion", raise_quota)
    assert (
        client.post(
            "/api/v1/pharmacy/ai/chat",
            headers=_auth_headers(pharm_user),
            json={"message": "Check stock for Lisinopril"},
        ).status_code
        == status.HTTP_429_TOO_MANY_REQUESTS
    )

    # 2. Timeout / 504
    def raise_timeout(**kwargs):
        cause = TimeoutError("Request timed out")
        err = AIProviderUnavailableError("provider unavailable")
        err.__cause__ = cause
        raise err

    monkeypatch.setattr(ai_client, "generate_grounded_completion", raise_timeout)
    assert (
        client.post(
            "/api/v1/pharmacy/ai/chat",
            headers=_auth_headers(pharm_user),
            json={"message": "Check stock for Lisinopril"},
        ).status_code
        == status.HTTP_504_GATEWAY_TIMEOUT
    )

    # 3. Outage / 503
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AIProviderUnavailableError("offline")),
    )
    assert (
        client.post(
            "/api/v1/pharmacy/ai/chat",
            headers=_auth_headers(pharm_user),
            json={"message": "Check stock for Lisinopril"},
        ).status_code
        == status.HTTP_503_SERVICE_UNAVAILABLE
    )

    # 4. Invalid output / 502
    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: (_ for _ in ()).throw(AIInvalidResponseError("empty")),
    )
    assert (
        client.post(
            "/api/v1/pharmacy/ai/chat",
            headers=_auth_headers(pharm_user),
            json={"message": "Check stock for Lisinopril"},
        ).status_code
        == status.HTTP_502_BAD_GATEWAY
    )


def test_pharmacy_conversations_isolated_and_ingestion_safe(
    client: TestClient, db_session: Session, monkeypatch
):
    admin = _make_user(db_session, "pharmconv-admin@test.local", UserRole.ADMIN, "Admin")
    pharm_a = _make_user(db_session, "pharmconv-a@test.local", UserRole.PHARMACY_STAFF, "Pharm A")
    pharm_b = _make_user(db_session, "pharmconv-b@test.local", UserRole.PHARMACY_STAFF, "Pharm B")

    items = seed_default_pharmacy_inventory(db_session)
    assert len(items) >= 5

    monkeypatch.setattr(ai_client, "embed_texts", lambda texts, task: [[1.0, 0.0] for _ in texts])
    source, count, created = ingest_pharmacy_knowledge_source(db_session, admin)
    assert created is True
    assert count >= 1
    assert source.allowed_roles == ["PHARMACY_STAFF"]

    monkeypatch.setattr(
        ai_client,
        "generate_grounded_completion",
        lambda **kwargs: "Dispensing workflow verified [S1].",
    )
    r = client.post(
        "/api/v1/pharmacy/ai/chat",
        headers=_auth_headers(pharm_a),
        json={"message": "Check Warfarin interaction rules and stock"},
    )
    assert r.status_code == status.HTTP_200_OK
    conv_id = r.json()["conversation_id"]

    # Pharm B cannot access or delete Pharm A's thread
    assert (
        client.get(f"/api/v1/pharmacy/ai/conversations/{conv_id}", headers=_auth_headers(pharm_b)).status_code
        == status.HTTP_404_NOT_FOUND
    )
    assert (
        client.delete(f"/api/v1/pharmacy/ai/conversations/{conv_id}", headers=_auth_headers(pharm_b)).status_code
        == status.HTTP_404_NOT_FOUND
    )

    listed = client.get("/api/v1/pharmacy/ai/conversations", headers=_auth_headers(pharm_a))
    assert listed.status_code == status.HTTP_200_OK
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == conv_id


def test_pharmacy_floating_assistant_uses_live_inventory_and_exposes_assigned_ids(
    client: TestClient, db_session: Session, monkeypatch
):
    admin = _make_user(db_session, "pharmfloat-admin@test.local", UserRole.ADMIN, "Admin")
    pharm = _make_user(db_session, "pharmfloat-staff@test.local", UserRole.PHARMACY_STAFF, "Pharm Float")
    doctor = _make_user(db_session, "pharmfloat-doc@test.local", UserRole.DOCTOR, "Doc")
    patient = _make_user(db_session, "pharmfloat-pat@test.local", UserRole.PATIENT, "Pat")
    rx, _inv = _seed_rx_and_inventory(db_session, doctor, patient)

    assignment = PharmacyAssignment(
        prescription_id=rx.id,
        assignee_user_id=pharm.id,
        granted_by_user_id=admin.id,
        purpose=PharmacyAssignmentPurpose.REVIEW_PRESCRIPTION,
        status=AssignmentStatus.ACTIVE,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db_session.add(assignment)
    db_session.commit()

    summary = client.get("/api/v1/pharmacy/ai/context-summary", headers=_auth_headers(pharm))
    assert summary.status_code == status.HTTP_200_OK
    assert rx.id in summary.json()["assigned_prescription_ids"]

    # Even for a second pharmacist with 0 assigned Rx, floating /ai-assistant/chat gets live inventory
    pharm_unassigned = _make_user(
        db_session, "pharmfloat-unassigned@test.local", UserRole.PHARMACY_STAFF, "Pharm NoRx"
    )
    monkeypatch.setattr(rag_service, "retrieve", lambda *args, **kwargs: [])
    captured = {}

    def fake_gen(*, system_prompt, user_prompt, response_mime_type):
        captured["user"] = user_prompt
        return "Metformin 500mg currently has 10 tablets in stock (low stock)."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_gen)
    res = client.post(
        "/api/v1/ai-assistant/chat",
        headers=_auth_headers(pharm_unassigned),
        json={"message": "Check Metformin stock availability"},
    )
    assert res.status_code == status.HTTP_200_OK
    assert "Metformin 500mg" in captured["user"]
    assert "stock_quantity" in captured["user"]
    assert "10" in captured["user"]
    assert "Private Patient" not in captured["user"]
