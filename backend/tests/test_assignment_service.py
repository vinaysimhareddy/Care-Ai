"""Focused unit/integration coverage for assignment service rules."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.assignment import (
    AssignmentEventType,
    AssignmentReasonCode,
    AssignmentStatus,
    AssignmentType,
    LabAssignment,
    LabAssignmentEvent,
    LabAssignmentPurpose,
    PharmacyAssignment,
    PharmacyAssignmentEvent,
    PharmacyAssignmentPurpose,
)
from app.database.base import Base
from app.models.doctor import DoctorProfile
from app.models.lab import LabOrder, LabOrderItem, LabResult, LabTest
from app.models.patient import PatientProfile
from app.models.prescription import Prescription
from app.models.user import User, UserRole
from app.services import assignment_service as assignment_module
from app.services.assignment_service import assignment_service


def _new_user(email: str, role: UserRole, *, active: bool = True) -> User:
    return User(
        email=email,
        hashed_password="test-hash",
        full_name=email,
        role=role,
        is_active=active,
        is_verified=True,
    )


@pytest.fixture
def assignment_context():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db_session = session_factory()
    admin = _new_user("assignment-admin@example.test", UserRole.ADMIN)
    lab_staff = _new_user("assignment-lab@example.test", UserRole.LAB_TECHNICIAN)
    other_lab_staff = _new_user("assignment-lab-2@example.test", UserRole.LAB_TECHNICIAN)
    pharmacy_staff = _new_user("assignment-pharmacy@example.test", UserRole.PHARMACY_STAFF)
    inactive_lab_staff = _new_user("assignment-inactive@example.test", UserRole.LAB_TECHNICIAN, active=False)
    patient_user = _new_user("assignment-patient@example.test", UserRole.PATIENT)
    doctor_user = _new_user("assignment-doctor@example.test", UserRole.DOCTOR)
    db_session.add_all(
        [admin, lab_staff, other_lab_staff, pharmacy_staff, inactive_lab_staff, patient_user, doctor_user]
    )
    db_session.flush()

    patient = PatientProfile(user_id=patient_user.id)
    doctor = DoctorProfile(
        user_id=doctor_user.id,
        specialization="General Practice",
        license_number="ASSIGNMENT-TEST-LICENSE",
    )
    db_session.add_all([patient, doctor])
    db_session.flush()

    lab_order = LabOrder(patient_id=patient.id, doctor_id=doctor.id)
    prescription = Prescription(
        patient_id=patient.id,
        doctor_id=doctor.id,
        diagnosis="test-only fixture",
    )
    db_session.add_all([lab_order, prescription])
    db_session.commit()
    yield {
        "db": db_session,
        "admin": admin,
        "lab": lab_staff,
        "lab2": other_lab_staff,
        "pharmacy": pharmacy_staff,
        "inactive_lab": inactive_lab_staff,
        "patient": patient_user,
        "lab_order": lab_order,
        "prescription": prescription,
    }
    db_session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _freeze_clock(monkeypatch, now: datetime) -> None:
    monkeypatch.setattr(assignment_module, "get_utc_now", lambda: now)


def test_lab_grant_creates_assignment_and_matching_event(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id, LabAssignmentPurpose.COLLECT_SAMPLE
    )
    event = c["db"].query(LabAssignmentEvent).one()
    assert grant.status == AssignmentStatus.ACTIVE
    assert event.assignment_id == grant.id
    assert event.event_type == AssignmentEventType.GRANTED
    assert event.assignment_type == AssignmentType.LAB_ORDER
    assert event.purpose_snapshot == LabAssignmentPurpose.COLLECT_SAMPLE
    assert event.reason_code == AssignmentReasonCode.ADMIN_GRANT
    assert event.assignment_ref == grant.assignment_ref
    assert event.correlation_ref == grant.correlation_ref


def test_pharmacy_grant_uses_pharmacy_assignment_and_event(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_pharmacy_assignment(
        c["db"], c["admin"], c["prescription"].id, c["pharmacy"].id,
        PharmacyAssignmentPurpose.REVIEW_PRESCRIPTION,
    )
    assert isinstance(grant, PharmacyAssignment)
    event = c["db"].query(PharmacyAssignmentEvent).one()
    assert event.assignment_id == grant.id
    assert event.assignment_type == AssignmentType.PRESCRIPTION
    assert event.purpose_snapshot == PharmacyAssignmentPurpose.REVIEW_PRESCRIPTION
    assert c["db"].query(LabAssignmentEvent).count() == 0


def test_terminal_target_close_preserves_historical_review_and_audits_operational_grants(assignment_context):
    c = assignment_context
    lab_operational = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.ENTER_RESULTS,
    )
    lab_historical = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.LAB_ORDER,
        c["lab_order"].id, c["lab"].id,
    )
    pharmacy_operational = assignment_service.grant_pharmacy_assignment(
        c["db"], c["admin"], c["prescription"].id, c["pharmacy"].id,
        PharmacyAssignmentPurpose.DISPENSE_PRESCRIPTION,
    )

    assignment_service.finish_target_operational_assignments(
        c["db"], AssignmentType.LAB_ORDER, c["lab_order"].id, c["admin"].id,
        completed=True,
    )
    assignment_service.finish_target_operational_assignments(
        c["db"], AssignmentType.PRESCRIPTION, c["prescription"].id, c["admin"].id,
        completed=False,
    )
    c["db"].commit()

    assert lab_operational.status == AssignmentStatus.COMPLETED
    assert lab_historical.status == AssignmentStatus.ACTIVE
    assert pharmacy_operational.status == AssignmentStatus.CANCELLED
    assert c["db"].query(LabAssignmentEvent).filter_by(
        assignment_id=lab_operational.id,
        event_type=AssignmentEventType.COMPLETED,
    ).count() == 1
    assert c["db"].query(PharmacyAssignmentEvent).filter_by(
        assignment_id=pharmacy_operational.id,
        event_type=AssignmentEventType.CANCELLED,
    ).count() == 1


def test_wrong_recipient_role_is_rejected(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["pharmacy"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403


def test_inactive_recipient_is_rejected(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["inactive_lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403


def test_missing_recipient_is_rejected(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, 999999,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 404


def test_missing_target_is_rejected(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], 999999, c["lab"].id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert exc.value.status_code == 404


def test_initial_grant_expires_in_exactly_24_hours(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 28, 8, tzinfo=timezone.utc)
    _freeze_clock(monkeypatch, now)
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.PROCESS_ORDER,
    )
    assert _aware(grant.expires_at) - now == timedelta(hours=24)


def test_historical_review_is_separate_and_expires_in_24_hours(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 28, 8, tzinfo=timezone.utc)
    _freeze_clock(monkeypatch, now)
    grant = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.LAB_ORDER, c["lab_order"].id, c["lab"].id
    )
    assert grant.purpose == LabAssignmentPurpose.HISTORICAL_REVIEW
    assert _aware(grant.expires_at) - now == timedelta(hours=24)
    assert c["db"].query(LabAssignmentEvent).one().reason_code == AssignmentReasonCode.HISTORICAL_REVIEW_GRANT


def test_renewal_extends_existing_expiry_by_exactly_24_hours(assignment_context, monkeypatch):
    c = assignment_context
    initial_now = datetime(2026, 10, 28, 8, tzinfo=timezone.utc)
    _freeze_clock(monkeypatch, initial_now)
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.ENTER_RESULTS,
    )
    old_expiry = _aware(grant.expires_at)
    _freeze_clock(monkeypatch, initial_now + timedelta(hours=5))
    assignment_service.renew_assignment(c["db"], c["admin"], AssignmentType.LAB_ORDER, grant.id)
    assert _aware(grant.expires_at) == old_expiry + timedelta(hours=24)
    event = c["db"].query(LabAssignmentEvent).filter_by(event_type=AssignmentEventType.RENEWED).one()
    assert _aware(event.previous_expires_at) == old_expiry
    assert _aware(event.new_expires_at) == old_expiry + timedelta(hours=24)


def test_expired_assignment_cannot_be_renewed_and_is_audited(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 29, 9, tzinfo=timezone.utc)
    grant = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=now - timedelta(seconds=1),
    )
    c["db"].add(grant)
    c["db"].commit()
    _freeze_clock(monkeypatch, now)
    with pytest.raises(HTTPException) as exc:
        assignment_service.renew_assignment(c["db"], c["admin"], AssignmentType.LAB_ORDER, grant.id)
    assert exc.value.status_code == 409
    assert grant.status == AssignmentStatus.EXPIRED
    event = c["db"].query(LabAssignmentEvent).one()
    assert event.event_type == AssignmentEventType.EXPIRED
    assert event.reason_code == AssignmentReasonCode.TIME_EXPIRY
    assert event.actor_user_id is None


@pytest.mark.parametrize("final_status", [AssignmentStatus.REVOKED, AssignmentStatus.COMPLETED, AssignmentStatus.CANCELLED])
def test_terminal_assignments_cannot_be_renewed(assignment_context, final_status):
    c = assignment_context
    grant = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.PROCESS_ORDER,
        status=final_status,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    c["db"].add(grant)
    c["db"].commit()
    with pytest.raises(HTTPException) as exc:
        assignment_service.renew_assignment(c["db"], c["admin"], AssignmentType.LAB_ORDER, grant.id)
    assert exc.value.status_code == 409


def test_admin_revocation_updates_status_and_event(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.PROCESS_ORDER,
    )
    assignment_service.revoke_assignment(c["db"], c["admin"], AssignmentType.LAB_ORDER, grant.id)
    event = c["db"].query(LabAssignmentEvent).filter_by(event_type=AssignmentEventType.REVOKED).one()
    assert grant.status == AssignmentStatus.REVOKED
    assert event.reason_code == AssignmentReasonCode.ADMIN_REVOCATION
    assert event.actor_user_id == c["admin"].id


def test_assignee_can_complete_own_operational_assignment(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.PROCESS_ORDER,
    )
    assignment_service.complete_assignment(c["db"], c["lab"], AssignmentType.LAB_ORDER, grant.id)
    event = c["db"].query(LabAssignmentEvent).filter_by(event_type=AssignmentEventType.COMPLETED).one()
    assert grant.status == AssignmentStatus.COMPLETED
    assert event.reason_code == AssignmentReasonCode.WORK_COMPLETED
    assert event.actor_user_id == c["lab"].id


def test_assignee_can_cancel_own_operational_assignment(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_pharmacy_assignment(
        c["db"], c["admin"], c["prescription"].id, c["pharmacy"].id,
        PharmacyAssignmentPurpose.DISPENSE_PRESCRIPTION,
    )
    assignment_service.cancel_assignment(c["db"], c["pharmacy"], AssignmentType.PRESCRIPTION, grant.id)
    event = c["db"].query(PharmacyAssignmentEvent).filter_by(event_type=AssignmentEventType.CANCELLED).one()
    assert grant.status == AssignmentStatus.CANCELLED
    assert event.reason_code == AssignmentReasonCode.WORK_CANCELLED


def test_explicit_expiry_emits_system_actor_event(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 29, tzinfo=timezone.utc)
    grant = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.RELEASE_RESULTS,
        status=AssignmentStatus.ACTIVE,
        expires_at=now,
    )
    c["db"].add(grant)
    c["db"].commit()
    _freeze_clock(monkeypatch, now)
    assignment_service.expire_assignment(c["db"], AssignmentType.LAB_ORDER, grant.id)
    event = c["db"].query(LabAssignmentEvent).one()
    assert grant.status == AssignmentStatus.EXPIRED
    assert event.actor_user_id is None
    assert event.reason_code == AssignmentReasonCode.TIME_EXPIRY


def test_duplicate_active_grant_is_rejected(assignment_context):
    c = assignment_context
    assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 409
    assert c["db"].query(LabAssignment).count() == 1


def test_expired_active_grant_is_retired_before_replacement(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 29, tzinfo=timezone.utc)
    old = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=now - timedelta(seconds=1),
    )
    c["db"].add(old)
    c["db"].commit()
    _freeze_clock(monkeypatch, now)
    replacement = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    assert old.status == AssignmentStatus.EXPIRED
    assert replacement.status == AssignmentStatus.ACTIVE
    assert c["db"].query(LabAssignmentEvent).filter_by(event_type=AssignmentEventType.EXPIRED).count() == 1


def test_event_failure_rolls_back_new_assignment(assignment_context, monkeypatch):
    c = assignment_context
    original_add = c["db"].add

    def fail_on_event(instance):
        if isinstance(instance, LabAssignmentEvent):
            raise RuntimeError("simulated audit insert failure")
        return original_add(instance)

    monkeypatch.setattr(c["db"], "add", fail_on_event)
    with pytest.raises(RuntimeError, match="simulated audit insert failure"):
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.ENTER_RESULTS,
        )
    assert c["db"].query(LabAssignment).count() == 0
    assert c["db"].query(LabAssignmentEvent).count() == 0


def test_authorization_requires_exact_target_recipient_and_purpose(assignment_context):
    c = assignment_context
    assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    with pytest.raises(HTTPException) as wrong_target:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id + 1, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert wrong_target.value.status_code == 404
    with pytest.raises(HTTPException) as wrong_recipient:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab2"], c["lab_order"].id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert wrong_recipient.value.status_code == 403
    with pytest.raises(HTTPException) as wrong_purpose:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.PROCESS_ORDER
        )
    assert wrong_purpose.value.status_code == 403


def test_lab_authorization_rejects_pharmacy_historical_purpose(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id,
            PharmacyAssignmentPurpose.HISTORICAL_REVIEW,
        )
    assert exc.value.status_code == 422
    assert exc.value.detail == "Purpose is invalid for this assignment workflow."


def test_pharmacy_authorization_rejects_lab_historical_purpose(assignment_context):
    c = assignment_context
    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_pharmacy_assignment(
            c["db"], c["pharmacy"], c["prescription"].id,
            LabAssignmentPurpose.HISTORICAL_REVIEW,
        )
    assert exc.value.status_code == 422
    assert exc.value.detail == "Purpose is invalid for this assignment workflow."


@pytest.mark.parametrize(
    ("workflow", "wrong_purpose"),
    [
        ("lab", PharmacyAssignmentPurpose.DISPENSE_PRESCRIPTION),
        ("pharmacy", LabAssignmentPurpose.ENTER_RESULTS),
    ],
)
def test_authorization_rejects_wrong_workflow_operational_purpose(
    assignment_context, workflow, wrong_purpose
):
    c = assignment_context
    if workflow == "lab":
        authorize = assignment_service.authorize_lab_assignment
        recipient = c["lab"]
        target_id = c["lab_order"].id
    else:
        authorize = assignment_service.authorize_pharmacy_assignment
        recipient = c["pharmacy"]
        target_id = c["prescription"].id

    with pytest.raises(HTTPException) as exc:
        authorize(c["db"], recipient, target_id, wrong_purpose)
    assert exc.value.status_code == 422
    assert exc.value.detail == "Purpose is invalid for this assignment workflow."


def test_valid_historical_and_operational_authorizations_remain_available(assignment_context):
    c = assignment_context
    lab_historical = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.LAB_ORDER, c["lab_order"].id, c["lab"].id
    )
    pharmacy_historical = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.PRESCRIPTION, c["prescription"].id,
        c["pharmacy"].id,
    )
    lab_operational = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab2"].id,
        LabAssignmentPurpose.ENTER_RESULTS,
    )
    pharmacy_operational = assignment_service.grant_pharmacy_assignment(
        c["db"], c["admin"], c["prescription"].id, c["pharmacy"].id,
        PharmacyAssignmentPurpose.DISPENSE_PRESCRIPTION,
    )

    assert assignment_service.authorize_lab_assignment(
        c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.HISTORICAL_REVIEW
    ).id == lab_historical.id
    assert assignment_service.authorize_pharmacy_assignment(
        c["db"], c["pharmacy"], c["prescription"].id,
        PharmacyAssignmentPurpose.HISTORICAL_REVIEW,
    ).id == pharmacy_historical.id
    assert assignment_service.authorize_lab_assignment(
        c["db"], c["lab2"], c["lab_order"].id, LabAssignmentPurpose.ENTER_RESULTS
    ).id == lab_operational.id
    assert assignment_service.authorize_pharmacy_assignment(
        c["db"], c["pharmacy"], c["prescription"].id,
        PharmacyAssignmentPurpose.DISPENSE_PRESCRIPTION,
    ).id == pharmacy_operational.id


def test_assignment_expiring_at_current_time_is_denied(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 29, tzinfo=timezone.utc)
    grant = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=now,
    )
    c["db"].add(grant)
    c["db"].commit()
    _freeze_clock(monkeypatch, now)
    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert exc.value.status_code == 403


def test_naive_sqlite_expiry_is_normalized_against_aware_utc(assignment_context, monkeypatch):
    c = assignment_context
    now = datetime(2026, 10, 29, tzinfo=timezone.utc)
    old = LabAssignment(
        lab_order_id=c["lab_order"].id,
        assignee_user_id=c["lab"].id,
        granted_by_user_id=c["admin"].id,
        purpose=LabAssignmentPurpose.COLLECT_SAMPLE,
        status=AssignmentStatus.ACTIVE,
        expires_at=now - timedelta(minutes=1),
    )
    c["db"].add(old)
    c["db"].commit()
    assert old.expires_at.tzinfo is None
    _freeze_clock(monkeypatch, now)
    new = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    assert old.status == AssignmentStatus.EXPIRED
    assert _aware(new.expires_at) == now + timedelta(hours=24)


def test_reassignment_links_old_and_replacement_without_patient_identifiers(assignment_context):
    c = assignment_context
    old = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.PROCESS_ORDER,
    )
    replacement = assignment_service.reassign_assignment(
        c["db"], c["admin"], AssignmentType.LAB_ORDER, old.id, c["lab2"].id
    )
    old_event = c["db"].query(LabAssignmentEvent).filter_by(event_type=AssignmentEventType.REASSIGNED).one()
    new_event = c["db"].query(LabAssignmentEvent).filter_by(assignment_id=replacement.id).one()
    assert old.status == AssignmentStatus.REVOKED
    assert replacement.correlation_ref == old.correlation_ref
    assert old_event.related_assignment_ref == replacement.assignment_ref
    assert new_event.related_assignment_ref == old.assignment_ref
    assert old_event.assignment_id == old.id
    assert new_event.assignment_id == replacement.id
    assert not hasattr(old_event, "patient_id")
    assert not hasattr(new_event, "patient_id")


def test_unbound_admin_object_cannot_authorize_grant(assignment_context):
    c = assignment_context
    fabricated = User(id=c["admin"].id, role=UserRole.ADMIN, is_active=True)
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], fabricated, c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403


def test_unsaved_role_change_cannot_elevate_staff_to_admin(assignment_context):
    c = assignment_context
    c["lab"].role = UserRole.ADMIN
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403
    assert c["lab"].role == UserRole.LAB_TECHNICIAN


def test_unsaved_activation_cannot_elevate_persisted_inactive_admin(assignment_context):
    c = assignment_context
    inactive_admin = _new_user("inactive-assignment-admin@example.test", UserRole.ADMIN, active=False)
    c["db"].add(inactive_admin)
    c["db"].commit()
    inactive_admin.is_active = True

    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], inactive_admin, c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403
    assert inactive_admin.is_active is False


def test_mutated_authenticated_user_id_cannot_select_another_admin(assignment_context):
    c = assignment_context
    authenticated_lab = c["lab"]
    authenticated_lab.id = c["admin"].id
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], authenticated_lab, c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403


def test_unsaved_assignment_mutations_do_not_replace_persisted_authorization_state(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    persisted_expiry = _aware(grant.expires_at)
    grant.status = AssignmentStatus.REVOKED
    grant.expires_at = datetime(2000, 1, 1, tzinfo=timezone.utc)
    grant.assignee_user_id = c["lab2"].id
    grant.purpose = LabAssignmentPurpose.PROCESS_ORDER

    authorized = assignment_service.authorize_lab_assignment(
        c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.COLLECT_SAMPLE
    )
    assert authorized.id == grant.id
    assert authorized.status == AssignmentStatus.ACTIVE
    assert _aware(authorized.expires_at) == persisted_expiry
    assert authorized.assignee_user_id == c["lab"].id
    assert authorized.purpose == LabAssignmentPurpose.COLLECT_SAMPLE


def test_loaded_active_assignment_is_denied_after_persisted_status_change(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    loaded = c["db"].query(LabAssignment).filter_by(id=grant.id).one()
    assert loaded.status == AssignmentStatus.ACTIVE
    c["db"].query(LabAssignment).filter_by(id=grant.id).update(
        {LabAssignment.status: AssignmentStatus.REVOKED},
        synchronize_session=False,
    )
    assert loaded.status == AssignmentStatus.ACTIVE  # deliberately stale identity-map value

    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert exc.value.status_code == 403


def test_loaded_assignment_expiry_is_refreshed_before_authorization(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    loaded = c["db"].query(LabAssignment).filter_by(id=grant.id).one()
    now = datetime.now(timezone.utc)
    c["db"].query(LabAssignment).filter_by(id=grant.id).update(
        {LabAssignment.expires_at: now - timedelta(seconds=1)},
        synchronize_session=False,
    )
    assert _aware(loaded.expires_at) > now  # deliberately stale identity-map value

    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], c["lab_order"].id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert exc.value.status_code == 403
    assert _aware(loaded.expires_at) <= now


def test_stale_target_status_cannot_authorize_operational_assignment(assignment_context):
    c = assignment_context
    assignment_service.grant_lab_assignment(
        c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
        LabAssignmentPurpose.COLLECT_SAMPLE,
    )
    loaded_target = c["db"].query(LabOrder).filter_by(id=c["lab_order"].id).one()
    assert loaded_target.status == "ORDERED"
    c["db"].query(LabOrder).filter_by(id=loaded_target.id).update(
        {LabOrder.status: "CANCELLED"},
        synchronize_session=False,
    )
    assert loaded_target.status == "ORDERED"  # deliberately stale identity-map value

    with pytest.raises(HTTPException) as exc:
        assignment_service.authorize_lab_assignment(
            c["db"], c["lab"], loaded_target.id, LabAssignmentPurpose.COLLECT_SAMPLE
        )
    assert exc.value.status_code == 409
    assert loaded_target.status == "CANCELLED"


def test_recipient_role_and_activity_are_reloaded_from_database(assignment_context):
    c = assignment_context
    c["db"].query(User).filter_by(id=c["lab"].id).update(
        {User.role: UserRole.PATIENT, User.is_active: False},
        synchronize_session=False,
    )
    # The ORM object still looks eligible, but its persisted role and activity changed.
    assert c["lab"].role == UserRole.LAB_TECHNICIAN
    assert c["lab"].is_active is True
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.COLLECT_SAMPLE,
        )
    assert exc.value.status_code == 403
    # The service rollback also rolls back this test's simulated concurrent update.
    assert c["lab"].role == UserRole.LAB_TECHNICIAN
    assert c["lab"].is_active is True


def test_unexpected_database_error_is_rolled_back_and_reraised(assignment_context, monkeypatch):
    c = assignment_context

    def fail_commit():
        raise OperationalError("commit", {}, RuntimeError("unexpected database failure"))

    monkeypatch.setattr(c["db"], "commit", fail_commit)
    with pytest.raises(OperationalError, match="unexpected database failure"):
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.PROCESS_ORDER,
        )
    assert c["db"].is_active
    c["db"].rollback()
    assert c["db"].is_active


def test_result_author_cannot_verify_same_result(assignment_context):
    c = assignment_context
    test = LabTest(
        test_name="Fixture Test",
        test_code="ASSIGNMENT-TEST",
        category="Fixture",
        specimen_type="Blood",
    )
    c["db"].add(test)
    c["db"].flush()
    item = LabOrderItem(lab_order_id=c["lab_order"].id, lab_test_id=test.id)
    c["db"].add(item)
    c["db"].flush()
    result = LabResult(
        lab_order_item_id=item.id,
        test_name=test.test_name,
        entered_by_user_id=c["lab"].id,
    )
    c["db"].add(result)
    c["db"].commit()
    with pytest.raises(HTTPException) as exc:
        assignment_service.ensure_result_separation_of_duties(c["db"], result.id, c["lab"].id)
    assert exc.value.status_code == 403
    assert assignment_service.ensure_result_separation_of_duties(
        c["db"], result.id, c["lab2"].id
    ).id == result.id


def test_terminal_target_rejects_operational_but_allows_historical_assignment(assignment_context):
    c = assignment_context
    c["lab_order"].status = "CANCELLED"
    c["db"].commit()
    with pytest.raises(HTTPException) as exc:
        assignment_service.grant_lab_assignment(
            c["db"], c["admin"], c["lab_order"].id, c["lab"].id,
            LabAssignmentPurpose.PROCESS_ORDER,
        )
    assert exc.value.status_code == 409
    grant = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.LAB_ORDER, c["lab_order"].id, c["lab"].id
    )
    assert grant.purpose == LabAssignmentPurpose.HISTORICAL_REVIEW


def test_historical_grant_cannot_be_completed_or_cancelled(assignment_context):
    c = assignment_context
    grant = assignment_service.grant_historical_review(
        c["db"], c["admin"], AssignmentType.LAB_ORDER, c["lab_order"].id, c["lab"].id
    )
    with pytest.raises(HTTPException) as exc:
        assignment_service.complete_assignment(c["db"], c["lab"], AssignmentType.LAB_ORDER, grant.id)
    assert exc.value.status_code == 403
