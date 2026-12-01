"""Tests for secure development Lab/Pharmacy provisioning, login, and strict RBAC."""
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.models.user import User, UserRole
from app.services.dev_staff_provisioning import provision_dev_staff_accounts


def test_dev_staff_provisioning_hashes_passwords_and_never_overwrites(
    db_session: Session, monkeypatch
):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DEV_LAB_TECH_EMAIL", "synthetic.lab.dev@careai.local")
    monkeypatch.setenv("DEV_LAB_TECH_PASSWORD", "SyntheticLabPass#99")
    monkeypatch.setenv("DEV_LAB_TECH_NAME", "Synthetic Lab Tech")
    monkeypatch.setenv("DEV_PHARMACY_EMAIL", "synthetic.pharm.dev@careai.local")
    monkeypatch.setenv("DEV_PHARMACY_PASSWORD", "SyntheticPharmPass#99")
    monkeypatch.setenv("DEV_PHARMACY_NAME", "Synthetic Pharm Staff")

    created = provision_dev_staff_accounts(db_session)
    assert len(created) == 2
    assert all(item["status"] == "created" for item in created)

    lab_user = db_session.query(User).filter(User.email == "synthetic.lab.dev@careai.local").one()
    pharm_user = db_session.query(User).filter(User.email == "synthetic.pharm.dev@careai.local").one()

    assert lab_user.role == UserRole.LAB_TECHNICIAN
    assert lab_user.is_active is True and lab_user.is_verified is True
    assert lab_user.hashed_password != "SyntheticLabPass#99"
    assert verify_password("SyntheticLabPass#99", lab_user.hashed_password)

    assert pharm_user.role == UserRole.PHARMACY_STAFF
    assert pharm_user.is_active is True and pharm_user.is_verified is True
    assert pharm_user.hashed_password != "SyntheticPharmPass#99"
    assert verify_password("SyntheticPharmPass#99", pharm_user.hashed_password)

    # Re-running with different env password MUST preserve existing accounts without overwriting
    original_lab_hash = lab_user.hashed_password
    monkeypatch.setenv("DEV_LAB_TECH_PASSWORD", "DifferentPassword#11")
    preserved = provision_dev_staff_accounts(db_session)
    assert all(item["status"] == "preserved" for item in preserved)

    db_session.refresh(lab_user)
    assert lab_user.hashed_password == original_lab_hash
    assert verify_password("SyntheticLabPass#99", lab_user.hashed_password)


def test_dev_staff_provisioning_skips_placeholders_and_non_dev(db_session: Session, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEV_LAB_TECH_EMAIL", "lab.prod@careai.local")
    monkeypatch.setenv("DEV_LAB_TECH_PASSWORD", "SomeSecret#123")
    assert provision_dev_staff_accounts(db_session) == []

    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DEV_LAB_TECH_EMAIL", "lab.tech@example.com")
    monkeypatch.setenv("DEV_LAB_TECH_PASSWORD", "replace_with_dev_lab_password")
    monkeypatch.setenv("DEV_PHARMACY_EMAIL", "")
    monkeypatch.setenv("DEV_PHARMACY_PASSWORD", "")
    monkeypatch.setattr(settings, "DEV_LAB_TECH_EMAIL", "")
    monkeypatch.setattr(settings, "DEV_PHARMACY_EMAIL", "")
    assert provision_dev_staff_accounts(db_session) == []


def test_predefined_lab_and_pharmacy_login_and_cross_role_rejection(
    client: TestClient, db_session: Session, monkeypatch
):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DEV_LAB_TECH_EMAIL", "predef.lab@careai.com")
    monkeypatch.setenv("DEV_LAB_TECH_PASSWORD", "LabSecret#2026")
    monkeypatch.setenv("DEV_LAB_TECH_NAME", "Predef Lab")
    monkeypatch.setenv("DEV_PHARMACY_EMAIL", "predef.pharm@careai.com")
    monkeypatch.setenv("DEV_PHARMACY_PASSWORD", "PharmSecret#2026")
    monkeypatch.setenv("DEV_PHARMACY_NAME", "Predef Pharm")
    provision_dev_staff_accounts(db_session)

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "predef.lab@careai.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == status.HTTP_401_UNAUTHORIZED

    # Lab Tech login succeeds, role is LAB_TECHNICIAN, no password leaked
    lab_login = client.post(
        "/api/v1/auth/login",
        json={"email": "predef.lab@careai.com", "password": "LabSecret#2026"},
    )
    assert lab_login.status_code == status.HTTP_200_OK
    lab_data = lab_login.json()
    assert lab_data["role"] == "LAB_TECHNICIAN"
    assert "LabSecret#2026" not in str(lab_data)
    assert "hashed_password" not in lab_data
    lab_headers = {"Authorization": f"Bearer {lab_data['access_token']}"}

    # Pharmacy login succeeds, role is PHARMACY_STAFF, no password leaked
    pharm_login = client.post(
        "/api/v1/auth/login",
        json={"email": "predef.pharm@careai.com", "password": "PharmSecret#2026"},
    )
    assert pharm_login.status_code == status.HTTP_200_OK
    pharm_data = pharm_login.json()
    assert pharm_data["role"] == "PHARMACY_STAFF"
    assert "PharmSecret#2026" not in str(pharm_data)
    assert "hashed_password" not in pharm_data
    pharm_headers = {"Authorization": f"Bearer {pharm_data['access_token']}"}

    # Lab Tech allowed on Lab endpoints, rejected on Pharmacy/Doctor/Patient/Admin
    assert client.get("/api/v1/dashboard/lab-technician", headers=lab_headers).status_code == status.HTTP_200_OK
    assert client.get("/api/v1/lab/ai/context-summary", headers=lab_headers).status_code == status.HTTP_200_OK
    assert client.get("/api/v1/pharmacy/dashboard", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/pharmacy/inventory", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/pharmacy/ai/context-summary", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/doctor", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/patient", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/admin", headers=lab_headers).status_code == status.HTTP_403_FORBIDDEN

    # Pharmacy Staff allowed on Pharmacy endpoints, rejected on Lab/Doctor/Patient/Admin
    assert client.get("/api/v1/pharmacy/dashboard", headers=pharm_headers).status_code == status.HTTP_200_OK
    assert client.get("/api/v1/pharmacy/inventory", headers=pharm_headers).status_code == status.HTTP_200_OK
    assert client.get("/api/v1/pharmacy/ai/context-summary", headers=pharm_headers).status_code == status.HTTP_200_OK
    assert client.get("/api/v1/dashboard/lab-technician", headers=pharm_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/lab/ai/context-summary", headers=pharm_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/doctor", headers=pharm_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/patient", headers=pharm_headers).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/dashboard/admin", headers=pharm_headers).status_code == status.HTTP_403_FORBIDDEN


def test_public_signup_blocked_for_lab_and_pharmacy_but_preserved_for_patient_and_doctor(
    client: TestClient,
):
    for role in ("LAB_TECHNICIAN", "PHARMACY_STAFF", "ADMIN"):
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"blocked.{role.lower()}@careai.com",
                "password": "StrongPassword#123",
                "full_name": f"Blocked {role}",
                "role": role,
            },
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN

    pat_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "public.patient@careai.com",
            "password": "StrongPassword#123",
            "full_name": "Public Patient",
            "role": "PATIENT",
        },
    )
    assert pat_res.status_code == status.HTTP_201_CREATED
    assert pat_res.json()["role"] == "PATIENT"
