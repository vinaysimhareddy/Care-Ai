"""Authentication endpoints: Register, Login, Current User."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User, UserRole
from app.models.doctor import DoctorApprovalStatus
from app.models.facility_profiles import FacilityApprovalStatus
from app.schemas.user import UserCreate, UserLogin, UserRead
from app.schemas.token import Token
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user (Patient or Doctor)",
)
def register(
    user_in: UserCreate,
    db: Session = Depends(get_db),
) -> Token:
    """Register a new user account and return an access token."""
    user = auth_service.register_user(db=db, user_in=user_in)
    return auth_service.create_token_for_user(user)


@router.post(
    "/login",
    response_model=Token,
    summary="Authenticate user and obtain JWT token",
)
def login(
    credentials: UserLogin,
    db: Session = Depends(get_db),
) -> Token:
    """Authenticate user with email and password."""
    user = auth_service.authenticate_user(
        db=db, email=credentials.email, password=credentials.password
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is deactivated",
        )
    if user.role == UserRole.DOCTOR:
        if user.doctor_profile and user.doctor_profile.approval_status == DoctorApprovalStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your doctor account is pending administrator approval. Please wait for an administrator to review and approve your request.",
            )
        elif user.doctor_profile and user.doctor_profile.approval_status == DoctorApprovalStatus.REJECTED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your doctor application has been rejected by the administrator.",
            )
    elif user.role == UserRole.LAB_TECHNICIAN:
        if user.lab_profile:
            if user.lab_profile.approval_status == FacilityApprovalStatus.PENDING.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Your laboratory account is pending administrator approval. Please wait for an administrator to review and approve your request.",
                )
            elif user.lab_profile.approval_status == FacilityApprovalStatus.REJECTED.value:
                reason = user.lab_profile.rejection_reason
                detail = "Your laboratory application has been rejected by the administrator."
                if reason:
                    detail = f"{detail} Reason: {reason}"
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=detail,
                )
        if not user.is_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your laboratory account is pending administrator approval. Please wait for an administrator to review and approve your request.",
            )
    elif user.role == UserRole.PHARMACY_STAFF:
        if user.pharmacy_profile:
            if user.pharmacy_profile.approval_status == FacilityApprovalStatus.PENDING.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Your pharmacy account is pending administrator approval. Please wait for an administrator to review and approve your request.",
                )
            elif user.pharmacy_profile.approval_status == FacilityApprovalStatus.REJECTED.value:
                reason = user.pharmacy_profile.rejection_reason
                detail = "Your pharmacy application has been rejected by the administrator."
                if reason:
                    detail = f"{detail} Reason: {reason}"
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=detail,
                )
        if not user.is_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your pharmacy account is pending administrator approval. Please wait for an administrator to review and approve your request.",
            )
    return auth_service.create_token_for_user(user)


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get current authenticated user profile",
)
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
) -> User:
    """Return the profile data of the currently logged-in user."""
    return current_user
