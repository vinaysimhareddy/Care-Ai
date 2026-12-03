"""Authentication service handling registration, validation, and JWT generation."""
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, ProgrammingError
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.security import get_password_hash, verify_password, create_access_token
from app.models.user import User, UserRole
from app.models.patient import PatientProfile
from app.models.doctor import DoctorProfile, DoctorApprovalStatus
from app.models.facility_profiles import FacilityApprovalStatus, LabProfile, PharmacyProfile
from app.schemas.user import UserCreate, StaffCreate
from app.schemas.token import Token


class AuthService:
    """Business logic service handling registration, validation, and session tokens."""

    @staticmethod
    def _is_missing_relation_error(exc: OperationalError | ProgrammingError) -> bool:
        """Recognize missing-table errors without masking other database failures."""
        original = exc.orig
        if getattr(original, "pgcode", None) == "42P01":
            return True  # PostgreSQL undefined_table; this flow only accesses application tables.
        if getattr(original, "sqlstate", None) == "42P01":
            return True
        return "no such table:" in str(original).lower()  # SQLite test/development error.

    @staticmethod
    def _database_not_initialized_error() -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The database schema is not initialized. Verify that DATABASE_URL targets the intended "
                "local PostgreSQL database, then run `python -m alembic upgrade head` from the backend directory."
            ),
        )

    @staticmethod
    def register_user(db: Session, user_in: UserCreate) -> User:
        """Register a new user and initialize role-specific profile stub."""
        # Enforce secure role creation strategy: restrict public self-registration of ADMIN accounts
        if user_in.role == UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Public registration is restricted for administrator accounts. Accounts must be provisioned internally.",
            )

        if len(user_in.password or "") < 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password must be at least 6 characters long.",
            )

        if user_in.role in (UserRole.LAB_TECHNICIAN, UserRole.PHARMACY_STAFF):
            org_label = "Laboratory" if user_in.role == UserRole.LAB_TECHNICIAN else "Pharmacy"
            if not (user_in.organization_name and user_in.organization_name.strip()):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{org_label} name is required.",
                )
            if not (user_in.address and user_in.address.strip()):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{org_label} address is required.",
                )
            if not (user_in.license_number and user_in.license_number.strip()):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{org_label} license or registration number is required.",
                )

        try:
            existing_user = db.query(User).filter(User.email == user_in.email.lower()).first()
        except (OperationalError, ProgrammingError) as exc:
            if settings.ENVIRONMENT.lower() == "development" and AuthService._is_missing_relation_error(exc):
                db.rollback()
                raise AuthService._database_not_initialized_error() from exc
            raise
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email address already exists.",
            )

        if user_in.role == UserRole.LAB_TECHNICIAN:
            existing_license = (
                db.query(LabProfile)
                .filter(LabProfile.license_number == user_in.license_number.strip())
                .first()
            )
            if existing_license:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A laboratory with this license or registration number already exists.",
                )
        elif user_in.role == UserRole.PHARMACY_STAFF:
            existing_license = (
                db.query(PharmacyProfile)
                .filter(PharmacyProfile.license_number == user_in.license_number.strip())
                .first()
            )
            if existing_license:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A pharmacy with this license or registration number already exists.",
                )

        is_verified_init = (user_in.role == UserRole.PATIENT)

        db_user = User(
            email=user_in.email.lower(),
            hashed_password=get_password_hash(user_in.password),
            full_name=user_in.full_name,
            phone_number=user_in.phone_number,
            role=user_in.role,
            is_active=True,
            is_verified=is_verified_init,
        )
        db.add(db_user)
        db.flush()  # Populate db_user.id

        # Automatically create profile scaffold based on user role
        if user_in.role == UserRole.PATIENT:
            patient_profile = PatientProfile(user_id=db_user.id)
            db.add(patient_profile)
        elif user_in.role == UserRole.DOCTOR:
            doctor_profile = DoctorProfile(
                user_id=db_user.id,
                specialization="General Practice",
                license_number=f"LIC-PENDING-{db_user.id}",
                approval_status=DoctorApprovalStatus.PENDING,
            )
            db.add(doctor_profile)
        elif user_in.role == UserRole.LAB_TECHNICIAN:
            lab_profile = LabProfile(
                user_id=db_user.id,
                lab_name=user_in.organization_name.strip(),
                license_number=user_in.license_number.strip(),
                address=user_in.address.strip(),
                approval_status=FacilityApprovalStatus.PENDING.value,
            )
            db.add(lab_profile)
        elif user_in.role == UserRole.PHARMACY_STAFF:
            pharmacy_profile = PharmacyProfile(
                user_id=db_user.id,
                pharmacy_name=user_in.organization_name.strip(),
                license_number=user_in.license_number.strip(),
                address=user_in.address.strip(),
                approval_status=FacilityApprovalStatus.PENDING.value,
            )
            db.add(pharmacy_profile)

        db.commit()
        db.refresh(db_user)
        return db_user

    @staticmethod
    def provision_staff_user(db: Session, staff_in: StaffCreate) -> User:
        """Administratively provision a staff account (Lab Tech, Pharmacy Staff, Admin)."""
        existing_user = db.query(User).filter(User.email == staff_in.email.lower()).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email address already exists.",
            )

        db_user = User(
            email=staff_in.email.lower(),
            hashed_password=get_password_hash(staff_in.password),
            full_name=staff_in.full_name,
            phone_number=staff_in.phone_number,
            role=staff_in.role,
            is_active=True,
            is_verified=True,
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
        """Authenticate user credentials."""
        user = db.query(User).filter(User.email == email.lower()).first()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def create_token_for_user(user: User) -> Token:
        """Generate a signed JWT token response for an authenticated user."""
        access_token = create_access_token(
            subject=str(user.id),
            role=user.role.value,
        )
        approval_status = None
        if user.role == UserRole.DOCTOR and user.doctor_profile:
            approval_status = user.doctor_profile.approval_status.value
        elif user.role == UserRole.LAB_TECHNICIAN:
            if user.lab_profile:
                approval_status = user.lab_profile.approval_status
            else:
                approval_status = "APPROVED" if user.is_verified else "PENDING"
        elif user.role == UserRole.PHARMACY_STAFF:
            if user.pharmacy_profile:
                approval_status = user.pharmacy_profile.approval_status
            else:
                approval_status = "APPROVED" if user.is_verified else "PENDING"

        requires_approval = False
        if user.role == UserRole.DOCTOR:
            requires_approval = (approval_status != "APPROVED")
        elif user.role in [UserRole.LAB_TECHNICIAN, UserRole.PHARMACY_STAFF]:
            requires_approval = (approval_status != "APPROVED") or (not user.is_verified)

        return Token(
            access_token=access_token,
            token_type="bearer",
            role=user.role.value,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_verified=user.is_verified,
            requires_approval=requires_approval,
            approval_status=approval_status,
        )


auth_service = AuthService()
