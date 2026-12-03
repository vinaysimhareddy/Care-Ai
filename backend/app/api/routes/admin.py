"""Administrator endpoints for system metrics and doctor profile approvals."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.models.doctor import DoctorProfile
from app.models.facility_profiles import FacilityApprovalStatus, LabProfile, PharmacyProfile
from app.schemas.doctor import DoctorProfileRead, DoctorApprovalUpdate
from app.schemas.user import UserRead, StaffCreate, StaffApprovalUpdate
from app.services.doctor_service import doctor_service
from app.services.user_service import user_service
from app.services.auth_service import auth_service

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post(
    "/staff",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a privileged staff user account",
)
def provision_staff_user(
    staff_in: StaffCreate,
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    """Administratively provision a verified Lab Technician, Pharmacy Staff, or Admin account."""
    return auth_service.provision_staff_user(db=db, staff_in=staff_in)


@router.get(
    "/pending-doctors",
    response_model=List[DoctorProfileRead],
    summary="List doctor applications pending approval",
)
def get_pending_doctors(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[DoctorProfile]:
    """Retrieve all doctor profiles awaiting administrative credential review."""
    return doctor_service.list_pending_doctors(db=db, skip=skip, limit=limit)


@router.put(
    "/doctors/{doctor_id}/approval",
    response_model=DoctorProfileRead,
    summary="Approve or reject doctor credentials",
)
def update_doctor_approval_status(
    doctor_id: int,
    approval_data: DoctorApprovalUpdate,
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DoctorProfile:
    """Approve or reject a doctor application with justification."""
    profile = doctor_service.get_by_id(db=db, doctor_id=doctor_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor profile not found.",
        )
    return doctor_service.review_approval(
        db=db, profile=profile, approval_data=approval_data
    )


@router.get(
    "/pending-staff",
    response_model=List[UserRead],
    summary="List laboratory technician and pharmacy staff applications pending approval",
)
def get_pending_staff(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[User]:
    """Retrieve all Lab Technician and Pharmacy Staff accounts awaiting administrator approval."""
    return (
        db.query(User)
        .options(joinedload(User.lab_profile), joinedload(User.pharmacy_profile))
        .outerjoin(LabProfile, LabProfile.user_id == User.id)
        .outerjoin(PharmacyProfile, PharmacyProfile.user_id == User.id)
        .filter(
            User.role.in_([UserRole.LAB_TECHNICIAN, UserRole.PHARMACY_STAFF]),
            User.is_verified == False,
            User.is_active == True,
            or_(LabProfile.id.is_(None), LabProfile.approval_status == FacilityApprovalStatus.PENDING.value),
            or_(PharmacyProfile.id.is_(None), PharmacyProfile.approval_status == FacilityApprovalStatus.PENDING.value),
        )
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.put(
    "/staff/{user_id}/approval",
    response_model=UserRead,
    summary="Approve or reject a staff user account",
)
def update_staff_approval_status(
    user_id: int,
    approval_data: StaffApprovalUpdate,
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    """Approve or reject a staff registration application."""
    staff_user = db.query(User).filter(User.id == user_id).first()
    if not staff_user or staff_user.role not in [UserRole.LAB_TECHNICIAN, UserRole.PHARMACY_STAFF]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff account not found.",
        )

    normalized_status = (approval_data.approval_status or "").strip().upper()
    if normalized_status not in (
        FacilityApprovalStatus.APPROVED.value,
        FacilityApprovalStatus.REJECTED.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="approval_status must be APPROVED or REJECTED.",
        )

    is_approved = normalized_status == FacilityApprovalStatus.APPROVED.value
    try:
        if is_approved:
            staff_user.is_verified = True
            staff_user.is_active = True
            if staff_user.lab_profile:
                staff_user.lab_profile.approval_status = FacilityApprovalStatus.APPROVED.value
                staff_user.lab_profile.rejection_reason = None
            if staff_user.pharmacy_profile:
                staff_user.pharmacy_profile.approval_status = FacilityApprovalStatus.APPROVED.value
                staff_user.pharmacy_profile.rejection_reason = None
        else:
            staff_user.is_verified = False
            staff_user.is_active = True
            if staff_user.lab_profile:
                staff_user.lab_profile.approval_status = FacilityApprovalStatus.REJECTED.value
                staff_user.lab_profile.rejection_reason = approval_data.rejection_reason
            if staff_user.pharmacy_profile:
                staff_user.pharmacy_profile.approval_status = FacilityApprovalStatus.REJECTED.value
                staff_user.pharmacy_profile.rejection_reason = approval_data.rejection_reason

        db.commit()
        db.refresh(staff_user)
    except Exception:
        db.rollback()
        raise

    from app.services.notification_service import notification_service
    from app.models.notification import NotificationType, NotificationPriority

    role_name = "Laboratory Technician" if staff_user.role == UserRole.LAB_TECHNICIAN else "Pharmacy Staff"
    if is_approved:
        notification_service.create_notification(
            db=db,
            user_id=staff_user.id,
            title=f"{role_name} Account Approved",
            message="Your account application has been approved by the administrator. You now have full access to your workspace.",
            notification_type=NotificationType.SYSTEM,
            priority=NotificationPriority.HIGH,
        )
    else:
        notification_service.create_notification(
            db=db,
            user_id=staff_user.id,
            title=f"{role_name} Account Application Declined",
            message=approval_data.rejection_reason or "Your staff application could not be verified by the administrator.",
            notification_type=NotificationType.SYSTEM,
            priority=NotificationPriority.NORMAL,
        )

    return staff_user


@router.get(
    "/users",
    response_model=List[UserRead],
    summary="List all registered platform users",
)
def list_all_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[User]:
    """Administrator audit list of all platform user accounts."""
    return user_service.get_all(db=db, skip=skip, limit=limit)
