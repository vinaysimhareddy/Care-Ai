"""End-to-end tests for Laboratory and Pharmacy signup, Admin approval, login, and RBAC."""
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.facility_profiles import FacilityApprovalStatus, LabProfile, PharmacyProfile
from app.models.user import User, UserRole


def _create_admin(db: Session, email: str = "admin.approval@careai.com") -> User:
    admin = User(
        email=email,
        hashed_password=get_password_hash("AdminPass123!"),
        full_name="System Admin",
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def _login(client: TestClient, email: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


class TestLaboratoryAuthAndApproval:
    """Complete Laboratory signup -> pending -> Admin approve/reject -> login -> RBAC tests."""

    def test_laboratory_full_approval_and_rbac_workflow(
        self, client: TestClient, db_session: Session
    ):
        _create_admin(db_session)

        # 1. Register Laboratory account
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "apex.lab@careai.com",
                "password": "LabPassword123!",
                "full_name": "Dr. Priya Nair",
                "phone_number": "+91 9876543210",
                "role": "LAB_TECHNICIAN",
                "organization_name": "Apex Clinical Diagnostics",
                "address": "120 Health Park, Bengaluru",
                "license_number": "LAB-KA-2026-101",
            },
        )
        assert reg_resp.status_code == status.HTTP_201_CREATED
        reg_data = reg_resp.json()
        assert reg_data["role"] == "LAB_TECHNICIAN"
        assert reg_data["is_verified"] is False
        assert reg_data["requires_approval"] is True
        assert reg_data["approval_status"] == "PENDING"
        lab_user_id = reg_data["user_id"]

        # 2. Verify DB status is PENDING
        lab_profile = (
            db_session.query(LabProfile).filter(LabProfile.user_id == lab_user_id).first()
        )
        assert lab_profile is not None
        assert lab_profile.lab_name == "Apex Clinical Diagnostics"
        assert lab_profile.approval_status == FacilityApprovalStatus.PENDING.value

        # 3. Attempt login before approval -> blocked (403)
        pending_login = _login(client, "apex.lab@careai.com", "LabPassword123!")
        assert pending_login.status_code == status.HTTP_403_FORBIDDEN
        assert "pending administrator approval" in pending_login.json()["detail"].lower()

        # 4. Direct API call with pre-approval token -> blocked (403)
        pending_headers = {"Authorization": f"Bearer {reg_data['access_token']}"}
        direct_dash = client.get("/api/v1/dashboard/lab-technician", headers=pending_headers)
        assert direct_dash.status_code == status.HTTP_403_FORBIDDEN

        # 5. Admin sees registration in pending-staff
        admin_token = _login(client, "admin.approval@careai.com", "AdminPass123!").json()[
            "access_token"
        ]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        pending_list = client.get("/api/v1/admin/pending-staff", headers=admin_headers)
        assert pending_list.status_code == status.HTTP_200_OK
        matching = [u for u in pending_list.json() if u["id"] == lab_user_id]
        assert len(matching) == 1
        assert matching[0]["lab_profile"]["lab_name"] == "Apex Clinical Diagnostics"
        assert matching[0]["lab_profile"]["license_number"] == "LAB-KA-2026-101"

        # 6. Admin approves Laboratory registration
        approve_resp = client.put(
            f"/api/v1/admin/staff/{lab_user_id}/approval",
            json={"approval_status": "APPROVED"},
            headers=admin_headers,
        )
        assert approve_resp.status_code == status.HTTP_200_OK
        assert approve_resp.json()["is_verified"] is True
        assert approve_resp.json()["lab_profile"]["approval_status"] == "APPROVED"

        # 7. Incorrect password still fails (401)
        bad_pw = _login(client, "apex.lab@careai.com", "WrongPassword!")
        assert bad_pw.status_code == status.HTTP_401_UNAUTHORIZED

        # 8. Login after approval succeeds
        login_resp = _login(client, "apex.lab@careai.com", "LabPassword123!")
        assert login_resp.status_code == status.HTTP_200_OK
        lab_token = login_resp.json()["access_token"]
        lab_headers = {"Authorization": f"Bearer {lab_token}"}

        # 9. Laboratory dashboard access allowed, Pharmacy & Admin dashboards blocked
        assert (
            client.get("/api/v1/dashboard/lab-technician", headers=lab_headers).status_code
            == status.HTTP_200_OK
        )
        assert (
            client.get("/api/v1/dashboard/pharmacy", headers=lab_headers).status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            client.get("/api/v1/dashboard/admin", headers=lab_headers).status_code
            == status.HTTP_403_FORBIDDEN
        )

        # 10. Duplicate email registration rejected
        dup_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "apex.lab@careai.com",
                "password": "LabPassword123!",
                "full_name": "Duplicate Lab",
                "role": "LAB_TECHNICIAN",
                "organization_name": "Other Lab",
                "address": "1 Main St",
                "license_number": "LAB-KA-2026-999",
            },
        )
        assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_laboratory_rejection_workflow(self, client: TestClient, db_session: Session):
        _create_admin(db_session, "admin.labrej@careai.com")
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "rejected.lab@careai.com",
                "password": "LabPassword123!",
                "full_name": "Rejected Lab",
                "role": "LAB_TECHNICIAN",
                "organization_name": "Unverified Lab",
                "address": "42 Unknown Rd",
                "license_number": "LAB-REJ-001",
            },
        )
        assert reg_resp.status_code == status.HTTP_201_CREATED
        user_id = reg_resp.json()["user_id"]

        admin_token = _login(client, "admin.labrej@careai.com", "AdminPass123!").json()[
            "access_token"
        ]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        rej_resp = client.put(
            f"/api/v1/admin/staff/{user_id}/approval",
            json={
                "approval_status": "REJECTED",
                "rejection_reason": "Invalid NABL accreditation ID",
            },
            headers=admin_headers,
        )
        assert rej_resp.status_code == status.HTTP_200_OK
        assert rej_resp.json()["is_verified"] is False
        assert rej_resp.json()["lab_profile"]["approval_status"] == "REJECTED"

        # Login blocked with rejection message
        login_resp = _login(client, "rejected.lab@careai.com", "LabPassword123!")
        assert login_resp.status_code == status.HTTP_403_FORBIDDEN
        assert "rejected" in login_resp.json()["detail"].lower()


class TestPharmacyAuthAndApproval:
    """Complete Pharmacy signup -> pending -> Admin approve/reject -> login -> RBAC tests."""

    def test_pharmacy_full_approval_and_rbac_workflow(
        self, client: TestClient, db_session: Session
    ):
        _create_admin(db_session, "admin.pharm@careai.com")

        # 1. Register Pharmacy account
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "careplus.pharmacy@careai.com",
                "password": "PharmPassword123!",
                "full_name": "Rohan Mehta",
                "phone_number": "+91 9988776655",
                "role": "PHARMACY_STAFF",
                "organization_name": "CarePlus Pharmacy & Dispensary",
                "address": "88 Residency Rd, Bengaluru",
                "license_number": "PHARM-KA-2026-202",
            },
        )
        assert reg_resp.status_code == status.HTTP_201_CREATED
        reg_data = reg_resp.json()
        assert reg_data["role"] == "PHARMACY_STAFF"
        assert reg_data["is_verified"] is False
        assert reg_data["requires_approval"] is True
        assert reg_data["approval_status"] == "PENDING"
        pharm_user_id = reg_data["user_id"]

        # 2. Verify DB status is PENDING
        pharm_profile = (
            db_session.query(PharmacyProfile)
            .filter(PharmacyProfile.user_id == pharm_user_id)
            .first()
        )
        assert pharm_profile is not None
        assert pharm_profile.pharmacy_name == "CarePlus Pharmacy & Dispensary"
        assert pharm_profile.approval_status == FacilityApprovalStatus.PENDING.value

        # 3. Attempt login before approval -> blocked (403)
        pending_login = _login(client, "careplus.pharmacy@careai.com", "PharmPassword123!")
        assert pending_login.status_code == status.HTTP_403_FORBIDDEN
        assert "pending administrator approval" in pending_login.json()["detail"].lower()

        # 4. Direct API call with pre-approval token -> blocked (403)
        pending_headers = {"Authorization": f"Bearer {reg_data['access_token']}"}
        direct_dash = client.get("/api/v1/dashboard/pharmacy", headers=pending_headers)
        assert direct_dash.status_code == status.HTTP_403_FORBIDDEN

        # 5. Admin sees registration in pending-staff
        admin_token = _login(client, "admin.pharm@careai.com", "AdminPass123!").json()[
            "access_token"
        ]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        pending_list = client.get("/api/v1/admin/pending-staff", headers=admin_headers)
        assert pending_list.status_code == status.HTTP_200_OK
        matching = [u for u in pending_list.json() if u["id"] == pharm_user_id]
        assert len(matching) == 1
        assert (
            matching[0]["pharmacy_profile"]["pharmacy_name"]
            == "CarePlus Pharmacy & Dispensary"
        )
        assert matching[0]["pharmacy_profile"]["license_number"] == "PHARM-KA-2026-202"

        # 6. Admin approves Pharmacy registration
        approve_resp = client.put(
            f"/api/v1/admin/staff/{pharm_user_id}/approval",
            json={"approval_status": "APPROVED"},
            headers=admin_headers,
        )
        assert approve_resp.status_code == status.HTTP_200_OK
        assert approve_resp.json()["is_verified"] is True
        assert approve_resp.json()["pharmacy_profile"]["approval_status"] == "APPROVED"

        # 7. Incorrect password still fails (401)
        bad_pw = _login(client, "careplus.pharmacy@careai.com", "WrongPassword!")
        assert bad_pw.status_code == status.HTTP_401_UNAUTHORIZED

        # 8. Login after approval succeeds
        login_resp = _login(client, "careplus.pharmacy@careai.com", "PharmPassword123!")
        assert login_resp.status_code == status.HTTP_200_OK
        pharm_token = login_resp.json()["access_token"]
        pharm_headers = {"Authorization": f"Bearer {pharm_token}"}

        # 9. Pharmacy dashboard access allowed, Laboratory & Admin dashboards blocked
        assert (
            client.get("/api/v1/dashboard/pharmacy", headers=pharm_headers).status_code
            == status.HTTP_200_OK
        )
        assert (
            client.get("/api/v1/dashboard/lab-technician", headers=pharm_headers).status_code
            == status.HTTP_403_FORBIDDEN
        )
        assert (
            client.get("/api/v1/dashboard/admin", headers=pharm_headers).status_code
            == status.HTTP_403_FORBIDDEN
        )

        # 10. Duplicate email registration rejected
        dup_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "careplus.pharmacy@careai.com",
                "password": "PharmPassword123!",
                "full_name": "Duplicate Pharm",
                "role": "PHARMACY_STAFF",
                "organization_name": "Other Pharm",
                "address": "2 Main St",
                "license_number": "PHARM-KA-2026-999",
            },
        )
        assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_pharmacy_rejection_workflow(self, client: TestClient, db_session: Session):
        _create_admin(db_session, "admin.pharmrej@careai.com")
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "rejected.pharm@careai.com",
                "password": "PharmPassword123!",
                "full_name": "Rejected Pharm",
                "role": "PHARMACY_STAFF",
                "organization_name": "Unverified Pharmacy",
                "address": "99 Unknown Ave",
                "license_number": "PHARM-REJ-001",
            },
        )
        assert reg_resp.status_code == status.HTTP_201_CREATED
        user_id = reg_resp.json()["user_id"]

        admin_token = _login(client, "admin.pharmrej@careai.com", "AdminPass123!").json()[
            "access_token"
        ]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        rej_resp = client.put(
            f"/api/v1/admin/staff/{user_id}/approval",
            json={
                "approval_status": "REJECTED",
                "rejection_reason": "Expired drug license",
            },
            headers=admin_headers,
        )
        assert rej_resp.status_code == status.HTTP_200_OK
        assert rej_resp.json()["is_verified"] is False
        assert rej_resp.json()["pharmacy_profile"]["approval_status"] == "REJECTED"

        # Login blocked with rejection message
        login_resp = _login(client, "rejected.pharm@careai.com", "PharmPassword123!")
        assert login_resp.status_code == status.HTTP_403_FORBIDDEN
        assert "rejected" in login_resp.json()["detail"].lower()
