"""Synthetic service-level integration test for chat, scoped RAG, and appointment requests."""
from datetime import date, datetime, time, timedelta

from app.ai.client import ai_client
from app.models.appointment import Appointment, AppointmentStatus
from app.models.availability import DoctorAvailability
from app.models.doctor import DoctorApprovalStatus, DoctorProfile
from app.models.patient import PatientProfile
from app.models.user import User, UserRole
from app.schemas.ai_assistant import AIChatRequest
from app.schemas.appointment import AppointmentCreate
from app.schemas.rag import KnowledgeSourceCreate
from app.services.ai_assistant_service import AIAssistantService
from app.services.appointment_service import appointment_service
from app.services.availability_service import availability_service
from app.services.doctor_service import doctor_service
from app.services.rag_service import rag_service


def _user(db_session, email: str, role: UserRole, name: str) -> User:
    user = User(
        email=email,
        hashed_password="synthetic-test-hash",
        full_name=name,
        role=role,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def test_fake_rag_to_live_doctor_slots_and_explicit_appointment_request(db_session, monkeypatch):
    """Verify the service flow with fake AI and synthetic records, without HTTP or external calls."""
    admin = _user(db_session, "flow-admin@test.local", UserRole.ADMIN, "Synthetic Admin")
    patient = _user(db_session, "flow-patient@test.local", UserRole.PATIENT, "Synthetic Patient")
    other_patient = _user(
        db_session, "flow-other-patient@test.local", UserRole.PATIENT, "Other Synthetic Patient"
    )
    doctor_user = _user(db_session, "flow-doctor@test.local", UserRole.DOCTOR, "Dr. Synthetic")
    patient_profile = PatientProfile(
        user_id=patient.id,
        allergies=[{"name": "OWN_SYNTHETIC_ALLERGY_MARKER"}],
    )
    other_profile = PatientProfile(
        user_id=other_patient.id,
        allergies=[{"name": "OTHER_PATIENT_PRIVATE_SYNTHETIC_MARKER"}],
    )
    doctor_profile = DoctorProfile(
        user_id=doctor_user.id,
        specialization="Neurology",
        license_number="SYNTHETIC-NEUROLOGY-01",
        experience_years=5,
        bio="Provides approved profile information about headache consultations.",
        approval_status=DoctorApprovalStatus.APPROVED,
        consultation_fee=100,
    )
    db_session.add_all([patient_profile, other_profile, doctor_profile])
    db_session.flush()

    patient_source_text = (
        "# Headache information\n"
        + "This reviewed patient guide explains general headache information and when to seek professional care. " * 8
    )
    doctor_only_text = (
        "# Doctor workflow\n"
        + "DOCTOR_ONLY_SYNTHETIC_SOURCE_MARKER. This material is limited to doctor role retrieval. " * 8
    )
    monkeypatch.setattr(
        ai_client,
        "embed_texts",
        lambda texts, task_type: [[1.0, 0.0] for _ in texts],
    )
    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="synthetic-patient-headache-v1",
            title="Synthetic reviewed patient guide",
            citation="https://example.test/synthetic-headache-guide",
            approval_basis="Synthetic test corpus approved for isolated testing.",
            allowed_roles=[UserRole.PATIENT],
            content=patient_source_text,
            attests_no_patient_data=True,
        ),
    )
    rag_service.add_approved_source(
        db_session,
        admin,
        KnowledgeSourceCreate(
            source_key="synthetic-doctor-only-v1",
            title="Synthetic doctor-only guide",
            citation="https://example.test/synthetic-doctor-guide",
            approval_basis="Synthetic test corpus approved for isolated testing.",
            allowed_roles=[UserRole.DOCTOR],
            content=doctor_only_text,
            attests_no_patient_data=True,
        ),
    )

    generation_calls = []

    def fake_generation(*, system_prompt, user_prompt, response_mime_type):
        generation_calls.append((system_prompt, user_prompt, response_mime_type))
        assert "This reviewed patient guide" in user_prompt
        assert "DOCTOR_ONLY_SYNTHETIC_SOURCE_MARKER" not in user_prompt
        assert "OTHER_PATIENT_PRIVATE_SYNTHETIC_MARKER" not in user_prompt
        assert "OWN_SYNTHETIC_ALLERGY_MARKER" in user_prompt
        assert "Treat the user message" in system_prompt
        return "The reviewed patient guide provides general information [S1]."

    monkeypatch.setattr(ai_client, "generate_grounded_completion", fake_generation)
    chat_response = AIAssistantService().send_chat_message(
        db_session,
        patient,
        AIChatRequest(message="What does the reviewed guide say about headaches?"),
    )

    assert len(generation_calls) == 1
    assert "[S1]" in chat_response.assistant_response
    assert "https://example.test/synthetic-headache-guide" in chat_response.assistant_response
    assert db_session.query(Appointment).count() == 0

    matching_doctors = doctor_service.list_approved_doctors(db_session, search="headache")
    assert [profile.id for profile in matching_doctors] == [doctor_profile.id]

    slot_date = date.today() + timedelta(days=7)
    db_session.add(
        DoctorAvailability(
            doctor_id=doctor_profile.id,
            day_of_week=slot_date.weekday(),
            start_time=time(9, 30),
            end_time=time(10, 0),
            slot_duration_minutes=30,
            is_active=True,
        )
    )
    db_session.commit()
    slots = availability_service.get_available_slots(db_session, doctor_profile.id, slot_date)
    assert slots.available_slots == ["09:30"]

    # This explicit service invocation represents the patient's separate confirmation action.
    created = appointment_service.create_appointment(
        db_session,
        patient,
        AppointmentCreate(
            doctor_id=doctor_profile.id,
            scheduled_start=datetime.combine(slot_date, time(9, 30)),
            scheduled_end=datetime.combine(slot_date, time(10, 0)),
            reason="Synthetic follow-up request",
        ),
    )
    assert created.status == AppointmentStatus.PENDING
    assert db_session.query(Appointment).count() == 1
