"""Tests for authentication and registration endpoints."""
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import sessionmaker
from types import SimpleNamespace

from app.core.config import settings
from app.database.session import get_db
from app.main import app
from app.schemas.user import UserCreate
from app.services.auth_service import AuthService, auth_service
from app.models.user import UserRole


def test_register_patient(client: TestClient):
    """Test patient registration creates user, returns token, and sets role."""
    payload = {
        "email": "testpatient@example.com",
        "password": "SecurePassword123!",
        "full_name": "Jane Patient",
        "phone_number": "+1234567890",
        "role": "PATIENT",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["role"] == "PATIENT"
    assert data["email"] == "testpatient@example.com"


def test_register_reports_missing_schema_without_exposing_database_details(client, monkeypatch):
    """An uninitialized local database returns setup guidance instead of an opaque 500."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    missing_schema_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = missing_schema_session()
        try:
            yield db
        finally:
            db.close()

    prior_override = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "missing-schema@example.com",
                "password": "SafeTestPassword123!",
                "full_name": "Test Registration",
                "role": "PATIENT",
            },
        )
    finally:
        app.dependency_overrides[get_db] = prior_override
        engine.dispose()

    assert response.status_code == 503
    assert "python -m alembic upgrade head" in response.json()["detail"]
    assert "DATABASE_URL" in response.json()["detail"]
    assert "password" not in response.json()["detail"].lower()


def test_register_does_not_relabel_unrelated_database_errors(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    db = type("BrokenSession", (), {})()

    def query(*_args, **_kwargs):
        raise OperationalError("SELECT users", {}, RuntimeError("connection refused"))

    db.query = query
    request = UserCreate(
        email="database-error@example.com",
        password="SafeTestPassword123!",
        full_name="Test Registration",
        role=UserRole.PATIENT,
    )
    with pytest.raises(OperationalError, match="connection refused"):
        auth_service.register_user(db, request)


def test_missing_relation_classifier_recognizes_postgresql_sqlstate():
    error = ProgrammingError("SELECT users", {}, SimpleNamespace(pgcode="42P01"))
    assert AuthService._is_missing_relation_error(error)


def test_login_success(client: TestClient):
    """Test user login with valid credentials."""
    # First register
    register_payload = {
        "email": "doctorlogin@example.com",
        "password": "DoctorPassword123!",
        "full_name": "Dr. John Doe",
        "role": "DOCTOR",
    }
    client.post("/api/v1/auth/register", json=register_payload)

    # Now login
    login_payload = {
        "email": "doctorlogin@example.com",
        "password": "DoctorPassword123!",
    }
    response = client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["role"] == "DOCTOR"


def test_login_invalid_password(client: TestClient):
    """Test login with incorrect password returns 401."""
    login_payload = {
        "email": "nonexistent@example.com",
        "password": "WrongPassword!",
    }
    response = client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 401
