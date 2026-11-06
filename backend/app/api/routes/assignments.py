"""Admin-managed lab/pharmacy assignments and assigned-staff lifecycle routes."""
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import (
    get_current_admin_user,
    require_role,
)
from app.models.assignment import (
    AssignmentType,
    LabAssignment,
    PharmacyAssignment,
)
from app.models.user import User, UserRole
from app.schemas.assignment import (
    AssignmentRead,
    AssignmentReassignRequest,
    HistoricalReviewGrantRequest,
    LabAssignmentGrantRequest,
    PharmacyAssignmentGrantRequest,
)
from app.services.assignment_service import assignment_service


router = APIRouter(prefix="/assignments", tags=["Assignments"])
_staff_user = require_role(UserRole.LAB_TECHNICIAN, UserRole.PHARMACY_STAFF)


def _read(assignment, assignment_type: AssignmentType, target_id: int) -> AssignmentRead:
    return AssignmentRead(
        id=assignment.id,
        assignment_type=assignment_type,
        target_id=target_id,
        assignee_user_id=assignment.assignee_user_id,
        purpose=assignment.purpose,
        status=assignment.status,
        expires_at=assignment.expires_at,
        ended_at=assignment.ended_at,
    )


@router.post(
    "/lab-orders/{lab_order_id}",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Grant a purpose-scoped lab assignment (Admin)",
)
def grant_lab_assignment(
    body: LabAssignmentGrantRequest,
    lab_order_id: int = Path(..., ge=1),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.grant_lab_assignment(
        db, current_admin, lab_order_id, body.recipient_user_id, body.purpose
    )
    return _read(assignment, AssignmentType.LAB_ORDER, assignment.lab_order_id)


@router.post(
    "/prescriptions/{prescription_id}",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Grant a purpose-scoped pharmacy assignment (Admin)",
)
def grant_pharmacy_assignment(
    body: PharmacyAssignmentGrantRequest,
    prescription_id: int = Path(..., ge=1),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.grant_pharmacy_assignment(
        db, current_admin, prescription_id, body.recipient_user_id, body.purpose
    )
    return _read(assignment, AssignmentType.PRESCRIPTION, assignment.prescription_id)


@router.post(
    "/historical-review",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Grant target-scoped historical review access (Admin)",
)
def grant_historical_review(
    body: HistoricalReviewGrantRequest,
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.grant_historical_review(
        db,
        current_admin,
        body.assignment_type,
        body.target_id,
        body.recipient_user_id,
    )
    return _read(assignment, body.assignment_type, body.target_id)


@router.post(
    "/{assignment_type}/{assignment_id}/renew",
    response_model=AssignmentRead,
    summary="Renew an active assignment (Admin)",
)
def renew_assignment(
    assignment_type: AssignmentType,
    assignment_id: int = Path(..., ge=1),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.renew_assignment(
        db, current_admin, assignment_type, assignment_id
    )
    return _read(assignment, assignment_type, _target_id(assignment, assignment_type))


@router.post(
    "/{assignment_type}/{assignment_id}/revoke",
    response_model=AssignmentRead,
    summary="Revoke an active assignment (Admin)",
)
def revoke_assignment(
    assignment_type: AssignmentType,
    assignment_id: int = Path(..., ge=1),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.revoke_assignment(
        db, current_admin, assignment_type, assignment_id
    )
    return _read(assignment, assignment_type, _target_id(assignment, assignment_type))


@router.post(
    "/{assignment_type}/{assignment_id}/reassign",
    response_model=AssignmentRead,
    summary="Reassign active work to another staff member (Admin)",
)
def reassign_assignment(
    body: AssignmentReassignRequest,
    assignment_type: AssignmentType,
    assignment_id: int = Path(..., ge=1),
    current_admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.reassign_assignment(
        db, current_admin, assignment_type, assignment_id, body.replacement_user_id
    )
    return _read(assignment, assignment_type, _target_id(assignment, assignment_type))


@router.post(
    "/{assignment_type}/{assignment_id}/complete",
    response_model=AssignmentRead,
    summary="Complete your own operational assignment",
)
def complete_assignment(
    assignment_type: AssignmentType,
    assignment_id: int = Path(..., ge=1),
    current_staff: User = Depends(_staff_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.complete_assignment(
        db, current_staff, assignment_type, assignment_id
    )
    return _read(assignment, assignment_type, _target_id(assignment, assignment_type))


@router.post(
    "/{assignment_type}/{assignment_id}/cancel",
    response_model=AssignmentRead,
    summary="Cancel your own operational assignment",
)
def cancel_assignment(
    assignment_type: AssignmentType,
    assignment_id: int = Path(..., ge=1),
    current_staff: User = Depends(_staff_user),
    db: Session = Depends(get_db),
) -> AssignmentRead:
    assignment = assignment_service.cancel_assignment(
        db, current_staff, assignment_type, assignment_id
    )
    return _read(assignment, assignment_type, _target_id(assignment, assignment_type))


def _target_id(assignment: LabAssignment | PharmacyAssignment, assignment_type: AssignmentType) -> int:
    if assignment_type == AssignmentType.LAB_ORDER:
        return assignment.lab_order_id
    return assignment.prescription_id

