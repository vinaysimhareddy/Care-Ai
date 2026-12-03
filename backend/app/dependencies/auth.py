"""Authentication and Role-Based Access Control (RBAC) dependencies."""
from typing import List, Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User, UserRole
from app.models.doctor import DoctorApprovalStatus
from app.models.facility_profiles import FacilityApprovalStatus
from app.schemas.token import TokenPayload

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    auto_error=False,
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate JWT token and return current authenticated User."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not token:
        raise credentials_exception

    payload = decode_access_token(token)
    if not payload:
        raise credentials_exception

    user_id_str: str = payload.get("sub")
    if not user_id_str:
        raise credentials_exception

    try:
        user_id = int(user_id_str)
    except ValueError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise credentials_exception

    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user is currently active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account",
        )
    return current_user


def require_role(*allowed_roles: UserRole) -> Callable:
    """Dependency factory requiring the current user to possess at least one of the allowed roles."""
    def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role(s): {[r.value for r in allowed_roles]}",
            )
        if current_user.role == UserRole.DOCTOR:
            if not current_user.is_verified or (
                current_user.doctor_profile
                and current_user.doctor_profile.approval_status != DoctorApprovalStatus.APPROVED
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Doctor account requires administrator approval before accessing this resource.",
                )
        elif current_user.role == UserRole.LAB_TECHNICIAN:
            if not current_user.is_verified or (
                current_user.lab_profile
                and current_user.lab_profile.approval_status != FacilityApprovalStatus.APPROVED.value
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Laboratory account requires administrator approval before accessing this resource.",
                )
        elif current_user.role == UserRole.PHARMACY_STAFF:
            if not current_user.is_verified or (
                current_user.pharmacy_profile
                and current_user.pharmacy_profile.approval_status != FacilityApprovalStatus.APPROVED.value
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Pharmacy account requires administrator approval before accessing this resource.",
                )
        return current_user

    return role_checker


get_current_patient_user = require_role(UserRole.PATIENT)
get_current_doctor_user = require_role(UserRole.DOCTOR)
get_current_admin_user = require_role(UserRole.ADMIN)
get_current_lab_technician_user = require_role(UserRole.LAB_TECHNICIAN)
get_current_pharmacy_staff_user = require_role(UserRole.PHARMACY_STAFF)
