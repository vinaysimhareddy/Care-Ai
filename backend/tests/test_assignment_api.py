"""API tests for the admin-managed assignment routes."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.models.assignment import (
    AssignmentStatus,
    LabAssignment,
    LabAssignmentPurpose,
    PharmacyAssignmentPurpose,
)
from app.models.doctor import DoctorProfile
from app.models.lab import LabOrder
from app.models.patient import PatientProfile
from app.models.prescription import Prescription
from app.models.user import User, UserRole


def _make_user(db, role: UserRole, marker: str) -> User:
    user = User(
        email=f"assignment-api-{marker}@example.test",
        hashed_password="test-only-hash",
        full_name=f"Assignment API {marker}",
        role=role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def assignment_api_data(db_session):
    admin = _make_user(db_session, UserRole.ADMIN, "admin")
    lab_staff = _make_user(db_session, UserRole.LAB_TECHNICIAN, "lab")
    lab_staff_2 = _make_user(db_session, UserRole.LAB_TECHNICIAN, "lab-2")
    pharmacy_staff = _make_user(db_session, UserRole.PHARMACY_STAFF, "pharmacy")
    doctor_user = _make_user(db_session, UserRole.DOCTOR, "doctor")
    patient_user = _make_user(db_session, UserRole.PATIENT, "patient")
    patient = PatientProfile(user_id=patient_user.id)
    doctor = DoctorProfile(
        user_id=doctor_user.id,
        specialization="General Practice",
        license_number="ASSIGNMENT-API-TEST-LICENSE",
    )
    db_session.add_all([patient, doctor])
    db_session.flush()
    lab_order = LabOrder(patient_id=patient.id, doctor_id=doctor.id)
    prescription = Prescription(
        patient_id=patient.id,
        doctor_id=doctor.id,
        diagnosis="API test fixture",
    )
    db_session.add_all([lab_order, prescription])
    db_session.commit()

    def headers(user: User | None):
        if user is None:
            return {}
        token = create_access_token(subject=str(user.id), role=user.role.value)
        return {"Authorization": f"Bearer {token}"}

    return {
        "admin": admin,
        "lab": lab_staff,
        "lab2": lab_staff_2,
        "pharmacy": pharmacy_staff,
        "doctor": doctor_user,
        "patient": patient_user,
        "lab_order": lab_order,
        "prescription": prescription,
        "headers": headers,
        "db": db_session,
    }


def _grant_lab(client: TestClient, data, *, purpose="PROCESS_ORDER", recipient=None):
    return client.post(
        f"/api/v1/assignments/lab-orders/{data['lab_order'].id}",
        json={
            "recipient_user_id": (recipient or data["lab"]).id,
            "purpose": purpose,
        },
        headers=data["headers"](data["admin"]),
    )


def _grant_pharmacy(client: TestClient, data, *, purpose="REVIEW_PRESCRIPTION"):
    return client.post(
        f"/api/v1/assignments/prescriptions/{data['prescription'].id}",
        json={"recipient_user_id": data["pharmacy"].id, "purpose": purpose},
        headers=data["headers"](data["admin"]),
    )


def test_admin_grants_lab_and_pharmacy_assignments_with_minimal_responses(
    client, assignment_api_data
):
    data = assignment_api_data
    lab_response = _grant_lab(client, data)
    pharmacy_response = _grant_pharmacy(client, data)

    assert lab_response.status_code == 201
    assert pharmacy_response.status_code == 201
    lab_data = lab_response.json()
    pharmacy_data = pharmacy_response.json()
    assert lab_data["assignment_type"] == "LAB_ORDER"
    assert lab_data["target_id"] == data["lab_order"].id
    assert lab_data["purpose"] == "PROCESS_ORDER"
    assert pharmacy_data["assignment_type"] == "PRESCRIPTION"
    assert pharmacy_data["purpose"] == "REVIEW_PRESCRIPTION"
    assert set(lab_data) == {
        "id", "assignment_type", "target_id", "assignee_user_id", "purpose",
        "status", "expires_at", "ended_at",
    }
    assert not any("patient" in key or "clinical" in key or "audit" in key for key in lab_data)


def test_admin_historical_grant_and_assignment_reassignment_lifecycle(client, assignment_api_data):
    data = assignment_api_data
    historical = client.post(
        "/api/v1/assignments/historical-review",
        json={
            "assignment_type": "PRESCRIPTION",
            "target_id": data["prescription"].id,
            "recipient_user_id": data["pharmacy"].id,
        },
        headers=data["headers"](data["admin"]),
    )
    assert historical.status_code == 201
    assert historical.json()["purpose"] == "HISTORICAL_REVIEW"

    granted = _grant_lab(client, data)
    assignment_id = granted.json()["id"]
    base = f"/api/v1/assignments/LAB_ORDER/{assignment_id}"
    renewed = client.post(f"{base}/renew", headers=data["headers"](data["admin"]))
    assert renewed.status_code == 200
    assert renewed.json()["status"] == "ACTIVE"

    reassigned = client.post(
        f"{base}/reassign",
        json={"replacement_user_id": data["lab2"].id},
        headers=data["headers"](data["admin"]),
    )
    assert reassigned.status_code == 200
    replacement_id = reassigned.json()["id"]
    assert reassigned.json()["assignee_user_id"] == data["lab2"].id

    revoked = client.post(
        f"/api/v1/assignments/LAB_ORDER/{replacement_id}/revoke",
        headers=data["headers"](data["admin"]),
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "REVOKED"


@pytest.mark.parametrize(
    ("method", "suffix", "body"),
    [
        ("post", "renew", None),
        ("post", "revoke", None),
        ("post", "reassign", {"replacement_user_id": 1}),
    ],
)
def test_non_admin_cannot_use_admin_assignment_lifecycle_routes(
    client, assignment_api_data, method, suffix, body
):
    data = assignment_api_data
    assignment_id = _grant_lab(client, data).json()["id"]
    response = getattr(client, method)(
        f"/api/v1/assignments/LAB_ORDER/{assignment_id}/{suffix}",
        json=body,
        headers=data["headers"](data["lab"]),
    )
    assert response.status_code == 403


def test_non_admin_cannot_grant_and_actor_id_is_not_accepted(client, assignment_api_data):
    data = assignment_api_data
    response = _grant_lab(client, data)
    assert response.status_code == 201

    denied = client.post(
        f"/api/v1/assignments/lab-orders/{data['lab_order'].id}",
        json={
            "recipient_user_id": data["lab"].id,
            "purpose": "COLLECT_SAMPLE",
        },
        headers=data["headers"](data["lab"]),
    )
    assert denied.status_code == 403

    extra_actor = client.post(
        f"/api/v1/assignments/lab-orders/{data['lab_order'].id}",
        json={
            "recipient_user_id": data["lab2"].id,
            "purpose": "COLLECT_SAMPLE",
            "actor_user_id": data["admin"].id,
        },
        headers=data["headers"](data["admin"]),
    )
    assert extra_actor.status_code == 422


@pytest.mark.parametrize(
    ("path", "purpose", "user_key"),
    [
        ("lab-orders", "DISPENSE_PRESCRIPTION", "admin"),
        ("prescriptions", "ENTER_RESULTS", "admin"),
    ],
)
def test_cross_workflow_purpose_is_rejected_by_request_schema(
    client, assignment_api_data, path, purpose, user_key
):
    data = assignment_api_data
    target = data["lab_order"] if path == "lab-orders" else data["prescription"]
    recipient = data["lab"] if path == "lab-orders" else data["pharmacy"]
    response = client.post(
        f"/api/v1/assignments/{path}/{target.id}",
        json={"recipient_user_id": recipient.id, "purpose": purpose},
        headers=data["headers"](data[user_key]),
    )
    assert response.status_code == 422


def test_wrong_role_staff_cannot_complete_other_workflow_assignment(client, assignment_api_data):
    data = assignment_api_data
    pharmacy_grant = _grant_pharmacy(client, data)
    response = client.post(
        f"/api/v1/assignments/PRESCRIPTION/{pharmacy_grant.json()['id']}/complete",
        headers=data["headers"](data["lab"]),
    )
    assert response.status_code == 403


def test_assigned_staff_can_complete_or_cancel_own_operational_work(client, assignment_api_data):
    data = assignment_api_data
    lab_grant = _grant_lab(client, data, purpose="ENTER_RESULTS")
    completed = client.post(
        f"/api/v1/assignments/LAB_ORDER/{lab_grant.json()['id']}/complete",
        headers=data["headers"](data["lab"]),
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"

    pharmacy_grant = _grant_pharmacy(client, data, purpose="DISPENSE_PRESCRIPTION")
    cancelled = client.post(
        f"/api/v1/assignments/PRESCRIPTION/{pharmacy_grant.json()['id']}/cancel",
        headers=data["headers"](data["pharmacy"]),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


def test_missing_targets_and_assignments_return_not_found(client, assignment_api_data):
    data = assignment_api_data
    missing_target = client.post(
        "/api/v1/assignments/lab-orders/999999",
        json={"recipient_user_id": data["lab"].id, "purpose": "PROCESS_ORDER"},
        headers=data["headers"](data["admin"]),
    )
    assert missing_target.status_code == 404
    missing_assignment = client.post(
        "/api/v1/assignments/LAB_ORDER/999999/revoke",
        headers=data["headers"](data["admin"]),
    )
    assert missing_assignment.status_code == 404

    # A failed service transaction gets its own request Session; the next request
    # must still see setup data and be able to commit a valid grant.
    subsequent_grant = _grant_lab(
        client, data, purpose="VERIFY_RESULTS", recipient=data["lab2"]
    )
    assert subsequent_grant.status_code == 201


def test_duplicate_grant_and_expired_renewal_are_rejected(client, assignment_api_data):
    data = assignment_api_data
    grant = _grant_lab(client, data)
    duplicate = _grant_lab(client, data)
    assert grant.status_code == 201
    assert duplicate.status_code == 409

    assignment = data["db"].query(LabAssignment).filter_by(id=grant.json()["id"]).one()
    assignment.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    data["db"].commit()
    expired = client.post(
        f"/api/v1/assignments/LAB_ORDER/{assignment.id}/renew",
        headers=data["headers"](data["admin"]),
    )
    assert expired.status_code == 409
    data["db"].refresh(assignment)
    assert assignment.status == AssignmentStatus.EXPIRED


def test_historical_assignment_is_read_only_and_authentication_is_required(
    client, assignment_api_data
):
    data = assignment_api_data
    historical = client.post(
        "/api/v1/assignments/historical-review",
        json={
            "assignment_type": "LAB_ORDER",
            "target_id": data["lab_order"].id,
            "recipient_user_id": data["lab"].id,
        },
        headers=data["headers"](data["admin"]),
    )
    assert historical.status_code == 201
    denied = client.post(
        f"/api/v1/assignments/LAB_ORDER/{historical.json()['id']}/complete",
        headers=data["headers"](data["lab"]),
    )
    assert denied.status_code == 403

    unauthenticated = client.post(
        "/api/v1/assignments/lab-orders/1",
        json={"recipient_user_id": data["lab"].id, "purpose": "PROCESS_ORDER"},
    )
    assert unauthenticated.status_code == 401


def test_existing_health_and_lab_catalog_api_behavior_remains_available(client, assignment_api_data):
    data = assignment_api_data
    health = client.get("/api/health")
    assert health.status_code == 200
    catalog = client.get(
        "/api/v1/lab/tests",
        headers=data["headers"](data["patient"]),
    )
    assert catalog.status_code == 200
    assert isinstance(catalog.json(), list)

