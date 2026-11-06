"""Transactional service for explicit lab and pharmacy assignments.

Mutation methods own and commit their SQLAlchemy transaction, matching the
existing service-layer convention. Callers must pass the authenticated User
object from the application's auth dependency; the service additionally
revalidates that object against the database in the same Session.
"""
from datetime import datetime, timedelta, timezone
import sqlite3
from typing import Callable, Optional, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, object_session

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
from app.models.lab import LabOrder, LabOrderStatus, LabResult
from app.models.prescription import Prescription, PrescriptionStatus
from app.models.user import User, UserRole
from app.utils.helpers import get_utc_now


_T = TypeVar("_T")
_GRANT_DURATION = timedelta(hours=24)
_LAB_OPERATIONAL_PURPOSES = frozenset(LabAssignmentPurpose) - {
    LabAssignmentPurpose.HISTORICAL_REVIEW
}
_PHARMACY_OPERATIONAL_PURPOSES = frozenset(PharmacyAssignmentPurpose) - {
    PharmacyAssignmentPurpose.HISTORICAL_REVIEW
}
_TERMINAL_LAB_STATUSES = {LabOrderStatus.RELEASED, LabOrderStatus.CANCELLED}
_TERMINAL_PRESCRIPTION_STATUSES = {
    PrescriptionStatus.DISPENSED,
    PrescriptionStatus.CANCELLED,
}


def _utc(value: datetime) -> datetime:
    """Normalize SQLite-naive and aware timestamps to aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _http_error(code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


def _fresh_first(db: Session, query):
    """Refresh an identity-mapped row without flushing untrusted dirty state."""
    with db.no_autoflush:
        return query.populate_existing().with_for_update().first()


def _fresh_all(db: Session, query):
    """Refresh identity-mapped rows without flushing pending changes first."""
    with db.no_autoflush:
        return query.populate_existing().with_for_update().all()


def _expected_duplicate(exc: IntegrityError) -> bool:
    original = exc.orig
    pgcode = getattr(original, "pgcode", None)
    constraint = getattr(getattr(original, "diag", None), "constraint_name", None)
    if pgcode == "23505":
        return constraint in {
            "uq_lab_assignment_active_scope",
            "uq_pharmacy_assignment_active_scope",
        }

    code = getattr(original, "sqlite_errorcode", None)
    message = str(original)
    return bool(
        code is not None
        and code & 0xFF == sqlite3.SQLITE_CONSTRAINT
        and (
            "lab_assignments.lab_order_id, lab_assignments.assignee_user_id, lab_assignments.purpose"
            in message
            or "pharmacy_assignments.prescription_id, pharmacy_assignments.assignee_user_id, pharmacy_assignments.purpose"
            in message
        )
    )


def _sqlite_lock_conflict(exc: OperationalError) -> bool:
    original = exc.orig
    code = getattr(original, "sqlite_errorcode", None)
    return code is not None and (code & 0xFF) in {
        sqlite3.SQLITE_BUSY,
        sqlite3.SQLITE_LOCKED,
    }


def _retryable_database_conflict(exc: OperationalError) -> bool:
    original = exc.orig
    sqlstate = getattr(original, "pgcode", None)
    return sqlstate in {"40001", "40P01", "55P03"} or _sqlite_lock_conflict(exc)


def _run_mutation(db: Session, operation: Callable[[], _T]) -> _T:
    """Commit a complete state/event change, or leave the session rolled back."""
    try:
        result = operation()
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        if _expected_duplicate(exc):
            raise _http_error(
                status.HTTP_409_CONFLICT,
                "An active assignment already exists for this target, recipient, and purpose.",
            ) from exc
        raise
    except OperationalError as exc:
        db.rollback()
        if _retryable_database_conflict(exc):
            raise _http_error(
                status.HTTP_409_CONFLICT,
                "A concurrent assignment change is in progress; retry the operation.",
            ) from exc
        raise
    except Exception:
        db.rollback()
        raise


def _require_persistent_user(
    db: Session,
    actor: User,
    *,
    role: Optional[UserRole] = None,
) -> User:
    """Require the authenticated dependency's live, same-session user object."""
    if not isinstance(actor, User) or object_session(actor) is not db:
        raise _http_error(status.HTTP_403_FORBIDDEN, "Authenticated user context is required.")
    actor_state = inspect(actor)
    if (
        not actor_state.persistent
        or actor_state.identity is None
        or actor.id != actor_state.identity[0]
    ):
        raise _http_error(status.HTTP_403_FORBIDDEN, "Authenticated user identity is invalid.")

    query = db.query(User).filter(User.id == actor_state.identity[0])
    persisted = _fresh_first(db, query)
    if persisted is None or not persisted.is_active:
        raise _http_error(status.HTTP_403_FORBIDDEN, "Active user authorization is required.")
    if role is not None and persisted.role != role:
        raise _http_error(status.HTTP_403_FORBIDDEN, "The required user role is not present.")
    return persisted


def _require_admin(db: Session, current_admin: User) -> User:
    return _require_persistent_user(db, current_admin, role=UserRole.ADMIN)


def _require_recipient(db: Session, user_id: int, role: UserRole) -> User:
    recipient = _fresh_first(db, db.query(User).filter(User.id == user_id))
    if recipient is None:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment recipient not found.")
    if not recipient.is_active or recipient.role != role:
        raise _http_error(
            status.HTTP_403_FORBIDDEN,
            "Recipient must be active and have the required staff role.",
        )
    return recipient


def _locked_target(db: Session, assignment_type: AssignmentType, target_id: int):
    if assignment_type == AssignmentType.LAB_ORDER:
        target = _fresh_first(db, db.query(LabOrder).filter(LabOrder.id == target_id))
    elif assignment_type == AssignmentType.PRESCRIPTION:
        target = _fresh_first(
            db, db.query(Prescription).filter(Prescription.id == target_id)
        )
    else:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unsupported assignment type.")
    if target is None:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment target not found.")
    return target


def _validate_target_for_purpose(target, assignment_type: AssignmentType, purpose) -> None:
    expected_purpose_type = (
        LabAssignmentPurpose
        if assignment_type == AssignmentType.LAB_ORDER
        else PharmacyAssignmentPurpose
        if assignment_type == AssignmentType.PRESCRIPTION
        else None
    )
    if expected_purpose_type is None or not isinstance(purpose, expected_purpose_type):
        raise _http_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Purpose is invalid for this assignment workflow.",
        )
    historical_purpose = (
        LabAssignmentPurpose.HISTORICAL_REVIEW
        if assignment_type == AssignmentType.LAB_ORDER
        else PharmacyAssignmentPurpose.HISTORICAL_REVIEW
    )
    if purpose == historical_purpose:
        return
    terminal = (
        _TERMINAL_LAB_STATUSES
        if assignment_type == AssignmentType.LAB_ORDER
        else _TERMINAL_PRESCRIPTION_STATUSES
    )
    if target.status in terminal:
        raise _http_error(
            status.HTTP_409_CONFLICT,
            "The target is terminal and cannot receive an operational assignment.",
        )


def _assignment_model(assignment_type: AssignmentType):
    if assignment_type == AssignmentType.LAB_ORDER:
        return LabAssignment
    if assignment_type == AssignmentType.PRESCRIPTION:
        return PharmacyAssignment
    raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unsupported assignment type.")


def _event_model(assignment_type: AssignmentType):
    if assignment_type == AssignmentType.LAB_ORDER:
        return LabAssignmentEvent
    if assignment_type == AssignmentType.PRESCRIPTION:
        return PharmacyAssignmentEvent
    raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unsupported assignment type.")


def _target_key(assignment_type: AssignmentType) -> str:
    return "lab_order_id" if assignment_type == AssignmentType.LAB_ORDER else "prescription_id"


def _emit_event(
    db: Session,
    assignment,
    *,
    event_type: AssignmentEventType,
    reason_code: AssignmentReasonCode,
    occurred_at: datetime,
    actor_user_id: Optional[int],
    related_assignment_ref=None,
    previous_expires_at: Optional[datetime] = None,
    new_expires_at: Optional[datetime] = None,
) -> None:
    assignment_type = (
        AssignmentType.LAB_ORDER
        if isinstance(assignment, LabAssignment)
        else AssignmentType.PRESCRIPTION
    )
    event = _event_model(assignment_type)(
        actor_user_id=actor_user_id,
        event_type=event_type,
        assignment_type=assignment_type,
        correlation_ref=assignment.correlation_ref,
        assignment_ref=assignment.assignment_ref,
        related_assignment_ref=related_assignment_ref,
        reason_code=reason_code,
        occurred_at=occurred_at,
        previous_expires_at=previous_expires_at,
        new_expires_at=new_expires_at,
        assignment_id=assignment.id,
        purpose_snapshot=assignment.purpose,
    )
    db.add(event)


def _expire_assignment_row(db: Session, assignment, now: datetime) -> None:
    previous_expiry = assignment.expires_at
    assignment.status = AssignmentStatus.EXPIRED
    assignment.ended_at = now
    _emit_event(
        db,
        assignment,
        event_type=AssignmentEventType.EXPIRED,
        reason_code=AssignmentReasonCode.TIME_EXPIRY,
        occurred_at=now,
        actor_user_id=None,
        previous_expires_at=previous_expiry,
    )


def _retire_expired_scope(
    db: Session,
    assignment_type: AssignmentType,
    target_id: int,
    recipient_id: int,
    purpose,
    now: datetime,
) -> None:
    model = _assignment_model(assignment_type)
    key = _target_key(assignment_type)
    query = (
        db.query(model)
        .filter(
            getattr(model, key) == target_id,
            model.assignee_user_id == recipient_id,
            model.purpose == purpose,
            model.status == AssignmentStatus.ACTIVE,
        )
        .order_by(model.id)
    )
    rows = _fresh_all(db, query)
    for assignment in rows:
        if _utc(assignment.expires_at) <= now:
            _expire_assignment_row(db, assignment, now)


def _grant_in_transaction(
    db: Session,
    *,
    current_admin: User,
    assignment_type: AssignmentType,
    target_id: int,
    recipient_id: int,
    purpose,
    historical: bool = False,
    correlation_ref=None,
    related_assignment_ref=None,
    reason_code: Optional[AssignmentReasonCode] = None,
    now: Optional[datetime] = None,
):
    actor = _require_admin(db, current_admin)
    target = _locked_target(db, assignment_type, target_id)
    expected_role = (
        UserRole.LAB_TECHNICIAN
        if assignment_type == AssignmentType.LAB_ORDER
        else UserRole.PHARMACY_STAFF
    )
    _require_recipient(db, recipient_id, expected_role)

    if historical:
        expected_purpose = (
            LabAssignmentPurpose.HISTORICAL_REVIEW
            if assignment_type == AssignmentType.LAB_ORDER
            else PharmacyAssignmentPurpose.HISTORICAL_REVIEW
        )
        if purpose != expected_purpose:
            raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Historical review purpose is required.")
    else:
        allowed = (
            _LAB_OPERATIONAL_PURPOSES
            if assignment_type == AssignmentType.LAB_ORDER
            else _PHARMACY_OPERATIONAL_PURPOSES
        )
        if purpose not in allowed:
            raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "An operational purpose is required.")

    _validate_target_for_purpose(target, assignment_type, purpose)
    now = _utc(now or get_utc_now())
    _retire_expired_scope(db, assignment_type, target_id, recipient_id, purpose, now)
    # Persist expiry transitions before the active-status uniqueness check.
    # autoflush is disabled by the application's SessionLocal configuration.
    db.flush()

    model = _assignment_model(assignment_type)
    key = _target_key(assignment_type)
    query = (
        db.query(model)
        .filter(
            getattr(model, key) == target_id,
            model.assignee_user_id == recipient_id,
            model.purpose == purpose,
            model.status == AssignmentStatus.ACTIVE,
        )
    )
    duplicate = _fresh_first(db, query)
    if duplicate is not None:
        raise _http_error(
            status.HTTP_409_CONFLICT,
            "An active assignment already exists for this target, recipient, and purpose.",
        )

    assignment_kwargs = {
        key: target_id,
        "assignee_user_id": recipient_id,
        "granted_by_user_id": actor.id,
        "purpose": purpose,
        "status": AssignmentStatus.ACTIVE,
        "expires_at": now + _GRANT_DURATION,
    }
    if correlation_ref is not None:
        assignment_kwargs["correlation_ref"] = correlation_ref
    assignment = model(**assignment_kwargs)
    db.add(assignment)
    db.flush()
    _emit_event(
        db,
        assignment,
        event_type=AssignmentEventType.GRANTED,
        reason_code=reason_code
        or (
            AssignmentReasonCode.HISTORICAL_REVIEW_GRANT
            if historical
            else AssignmentReasonCode.ADMIN_GRANT
        ),
        occurred_at=now,
        actor_user_id=actor.id,
        related_assignment_ref=related_assignment_ref,
        new_expires_at=assignment.expires_at,
    )
    return assignment


class AssignmentService:
    """Business rules for assignment grants, lifecycle, and authorization."""

    @staticmethod
    def get_lab_assignment_scope(db: Session, recipient: User):
        """Return current, target-valid lab grants keyed by target ID and purpose.

        This read helper is used to constrain queues and aggregates before they
        are queried or paginated. Expired ACTIVE rows are excluded immediately;
        the lifecycle row is retired by a later mutation without relying on a
        cleanup job for authorization correctness.
        """
        user = _require_persistent_user(db, recipient, role=UserRole.LAB_TECHNICIAN)
        now = _utc(get_utc_now())
        query = (
            db.query(LabAssignment, LabOrder)
            .join(LabOrder, LabOrder.id == LabAssignment.lab_order_id)
            .filter(
                LabAssignment.assignee_user_id == user.id,
                LabAssignment.status == AssignmentStatus.ACTIVE,
            )
        )
        with db.no_autoflush:
            rows = query.populate_existing().all()

        scope = {}
        for assignment, target in rows:
            if _utc(assignment.expires_at) <= now:
                continue
            try:
                _validate_target_for_purpose(
                    target, AssignmentType.LAB_ORDER, assignment.purpose
                )
            except HTTPException:
                continue
            scope.setdefault(target.id, set()).add(assignment.purpose)
        return scope

    @staticmethod
    def get_pharmacy_assignment_scope(db: Session, recipient: User):
        """Return current, target-valid pharmacy grants keyed by target ID."""
        user = _require_persistent_user(db, recipient, role=UserRole.PHARMACY_STAFF)
        now = _utc(get_utc_now())
        query = (
            db.query(PharmacyAssignment, Prescription)
            .join(Prescription, Prescription.id == PharmacyAssignment.prescription_id)
            .filter(
                PharmacyAssignment.assignee_user_id == user.id,
                PharmacyAssignment.status == AssignmentStatus.ACTIVE,
            )
        )
        with db.no_autoflush:
            rows = query.populate_existing().all()

        scope = {}
        for assignment, target in rows:
            if _utc(assignment.expires_at) <= now:
                continue
            try:
                _validate_target_for_purpose(
                    target, AssignmentType.PRESCRIPTION, assignment.purpose
                )
            except HTTPException:
                continue
            scope.setdefault(target.id, set()).add(assignment.purpose)
        return scope

    @staticmethod
    def grant_lab_assignment(
        db: Session,
        current_admin: User,
        lab_order_id: int,
        recipient_user_id: int,
        purpose: LabAssignmentPurpose,
    ) -> LabAssignment:
        if not isinstance(purpose, LabAssignmentPurpose):
            raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid lab assignment purpose.")
        return _run_mutation(
            db,
            lambda: _grant_in_transaction(
                db,
                current_admin=current_admin,
                assignment_type=AssignmentType.LAB_ORDER,
                target_id=lab_order_id,
                recipient_id=recipient_user_id,
                purpose=purpose,
            ),
        )

    @staticmethod
    def grant_pharmacy_assignment(
        db: Session,
        current_admin: User,
        prescription_id: int,
        recipient_user_id: int,
        purpose: PharmacyAssignmentPurpose,
    ) -> PharmacyAssignment:
        if not isinstance(purpose, PharmacyAssignmentPurpose):
            raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid pharmacy assignment purpose.")
        return _run_mutation(
            db,
            lambda: _grant_in_transaction(
                db,
                current_admin=current_admin,
                assignment_type=AssignmentType.PRESCRIPTION,
                target_id=prescription_id,
                recipient_id=recipient_user_id,
                purpose=purpose,
            ),
        )

    @staticmethod
    def grant_historical_review(
        db: Session,
        current_admin: User,
        assignment_type: AssignmentType,
        target_id: int,
        recipient_user_id: int,
    ):
        if assignment_type == AssignmentType.LAB_ORDER:
            purpose = LabAssignmentPurpose.HISTORICAL_REVIEW
        elif assignment_type == AssignmentType.PRESCRIPTION:
            purpose = PharmacyAssignmentPurpose.HISTORICAL_REVIEW
        else:
            raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unsupported assignment type.")
        return _run_mutation(
            db,
            lambda: _grant_in_transaction(
                db,
                current_admin=current_admin,
                assignment_type=assignment_type,
                target_id=target_id,
                recipient_id=recipient_user_id,
                purpose=purpose,
                historical=True,
            ),
        )

    @staticmethod
    def renew_assignment(db: Session, current_admin: User, assignment_type: AssignmentType, assignment_id: int):
        def operation():
            actor = _require_admin(db, current_admin)
            model = _assignment_model(assignment_type)
            assignment = _fresh_first(
                db, db.query(model).filter(model.id == assignment_id)
            )
            if assignment is None:
                raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment not found.")
            now = _utc(get_utc_now())
            if assignment.status != AssignmentStatus.ACTIVE:
                raise _http_error(status.HTTP_409_CONFLICT, "Only active assignments may be renewed.")
            if _utc(assignment.expires_at) <= now:
                _expire_assignment_row(db, assignment, now)
                return assignment, True

            target_id = getattr(assignment, _target_key(assignment_type))
            target = _locked_target(db, assignment_type, target_id)
            _validate_target_for_purpose(target, assignment_type, assignment.purpose)
            previous_expiry = assignment.expires_at
            assignment.expires_at = _utc(assignment.expires_at) + _GRANT_DURATION
            assignment.ended_at = None
            _emit_event(
                db,
                assignment,
                event_type=AssignmentEventType.RENEWED,
                reason_code=AssignmentReasonCode.ADMIN_RENEWAL,
                occurred_at=now,
                actor_user_id=actor.id,
                previous_expires_at=previous_expiry,
                new_expires_at=assignment.expires_at,
            )
            return assignment, False

        assignment, expired = _run_mutation(db, operation)
        if expired:
            raise _http_error(status.HTTP_409_CONFLICT, "Expired assignments cannot be renewed.")
        return assignment

    @staticmethod
    def revoke_assignment(db: Session, current_admin: User, assignment_type: AssignmentType, assignment_id: int):
        def operation():
            actor = _require_admin(db, current_admin)
            model = _assignment_model(assignment_type)
            assignment = _fresh_first(
                db, db.query(model).filter(model.id == assignment_id)
            )
            if assignment is None:
                raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment not found.")
            if assignment.status != AssignmentStatus.ACTIVE:
                raise _http_error(status.HTTP_409_CONFLICT, "Only active assignments may be revoked.")
            now = _utc(get_utc_now())
            if _utc(assignment.expires_at) <= now:
                _expire_assignment_row(db, assignment, now)
                return assignment, True

            previous_expiry = assignment.expires_at
            assignment.status = AssignmentStatus.REVOKED
            assignment.ended_at = now
            _emit_event(
                db,
                assignment,
                event_type=AssignmentEventType.REVOKED,
                reason_code=AssignmentReasonCode.ADMIN_REVOCATION,
                occurred_at=now,
                actor_user_id=actor.id,
                previous_expires_at=previous_expiry,
            )
            return assignment, False

        assignment, expired = _run_mutation(db, operation)
        if expired:
            raise _http_error(status.HTTP_409_CONFLICT, "Expired assignments cannot be revoked.")
        return assignment

    @staticmethod
    def _finish_assignment(
        db: Session,
        actor: User,
        assignment_type: AssignmentType,
        assignment_id: int,
        final_status: AssignmentStatus,
        event_type: AssignmentEventType,
        reason_code: AssignmentReasonCode,
    ):
        def operation():
            actor_role = (
                UserRole.LAB_TECHNICIAN
                if assignment_type == AssignmentType.LAB_ORDER
                else UserRole.PHARMACY_STAFF
            )
            persisted_actor = _require_persistent_user(db, actor, role=actor_role)
            model = _assignment_model(assignment_type)
            assignment = _fresh_first(
                db, db.query(model).filter(model.id == assignment_id)
            )
            if assignment is None:
                raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment not found.")
            if assignment.assignee_user_id != persisted_actor.id:
                raise _http_error(status.HTTP_403_FORBIDDEN, "Only the assigned staff member may end this assignment.")
            if assignment.purpose.name == "HISTORICAL_REVIEW":
                raise _http_error(status.HTTP_403_FORBIDDEN, "Historical-review grants are read-only.")
            if assignment.status != AssignmentStatus.ACTIVE:
                raise _http_error(status.HTTP_409_CONFLICT, "Only active assignments may be ended.")
            now = _utc(get_utc_now())
            if _utc(assignment.expires_at) <= now:
                _expire_assignment_row(db, assignment, now)
                return assignment, True

            assignment.status = final_status
            assignment.ended_at = now
            _emit_event(
                db,
                assignment,
                event_type=event_type,
                reason_code=reason_code,
                occurred_at=now,
                actor_user_id=persisted_actor.id,
                previous_expires_at=assignment.expires_at,
            )
            return assignment, False

        assignment, expired = _run_mutation(db, operation)
        if expired:
            raise _http_error(status.HTTP_409_CONFLICT, "Expired assignments cannot be completed or cancelled.")
        return assignment

    @staticmethod
    def complete_assignment(db: Session, assigned_staff: User, assignment_type: AssignmentType, assignment_id: int):
        return AssignmentService._finish_assignment(
            db,
            assigned_staff,
            assignment_type,
            assignment_id,
            AssignmentStatus.COMPLETED,
            AssignmentEventType.COMPLETED,
            AssignmentReasonCode.WORK_COMPLETED,
        )

    @staticmethod
    def cancel_assignment(db: Session, assigned_staff: User, assignment_type: AssignmentType, assignment_id: int):
        return AssignmentService._finish_assignment(
            db,
            assigned_staff,
            assignment_type,
            assignment_id,
            AssignmentStatus.CANCELLED,
            AssignmentEventType.CANCELLED,
            AssignmentReasonCode.WORK_CANCELLED,
        )

    @staticmethod
    def finish_target_operational_assignments(
        db: Session,
        assignment_type: AssignmentType,
        target_id: int,
        actor_user_id: Optional[int],
        *,
        completed: bool,
    ) -> None:
        """Close operational grants in the caller's workflow transaction.

        Historical-review grants are intentionally preserved because they are
        separately scoped, read-only authorizations.
        """
        model = _assignment_model(assignment_type)
        historical_purpose = (
            LabAssignmentPurpose.HISTORICAL_REVIEW
            if assignment_type == AssignmentType.LAB_ORDER
            else PharmacyAssignmentPurpose.HISTORICAL_REVIEW
        )
        query = (
            db.query(model)
            .filter(
                getattr(model, _target_key(assignment_type)) == target_id,
                model.status == AssignmentStatus.ACTIVE,
                model.purpose != historical_purpose,
            )
            .order_by(model.id)
        )
        now = _utc(get_utc_now())
        event_type = (
            AssignmentEventType.COMPLETED
            if completed
            else AssignmentEventType.CANCELLED
        )
        final_status = (
            AssignmentStatus.COMPLETED if completed else AssignmentStatus.CANCELLED
        )
        reason_code = (
            AssignmentReasonCode.WORK_COMPLETED
            if completed
            else AssignmentReasonCode.WORK_CANCELLED
        )

        for assignment in _fresh_all(db, query):
            if _utc(assignment.expires_at) <= now:
                _expire_assignment_row(db, assignment, now)
                continue
            previous_expiry = assignment.expires_at
            assignment.status = final_status
            assignment.ended_at = now
            _emit_event(
                db,
                assignment,
                event_type=event_type,
                reason_code=reason_code,
                occurred_at=now,
                actor_user_id=actor_user_id,
                previous_expires_at=previous_expiry,
            )

    @staticmethod
    def reassign_assignment(
        db: Session,
        current_admin: User,
        assignment_type: AssignmentType,
        assignment_id: int,
        replacement_user_id: int,
    ):
        def operation():
            actor = _require_admin(db, current_admin)
            model = _assignment_model(assignment_type)
            old = _fresh_first(
                db, db.query(model).filter(model.id == assignment_id)
            )
            if old is None:
                raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment not found.")
            now = _utc(get_utc_now())
            if old.status != AssignmentStatus.ACTIVE:
                raise _http_error(status.HTTP_409_CONFLICT, "Only active assignments may be reassigned.")
            if _utc(old.expires_at) <= now:
                _expire_assignment_row(db, old, now)
                return old, None, True
            if old.assignee_user_id == replacement_user_id:
                raise _http_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Replacement recipient must be different.")

            target_id = getattr(old, _target_key(assignment_type))
            target = _locked_target(db, assignment_type, target_id)
            _validate_target_for_purpose(target, assignment_type, old.purpose)
            expected_role = (
                UserRole.LAB_TECHNICIAN
                if assignment_type == AssignmentType.LAB_ORDER
                else UserRole.PHARMACY_STAFF
            )
            _require_recipient(db, replacement_user_id, expected_role)
            _retire_expired_scope(db, assignment_type, target_id, replacement_user_id, old.purpose, now)
            db.flush()
            duplicate_query = (
                db.query(model)
                .filter(
                    getattr(model, _target_key(assignment_type)) == target_id,
                    model.assignee_user_id == replacement_user_id,
                    model.purpose == old.purpose,
                    model.status == AssignmentStatus.ACTIVE,
                )
            )
            duplicate = _fresh_first(db, duplicate_query)
            if duplicate is not None:
                raise _http_error(status.HTTP_409_CONFLICT, "Replacement recipient already has this active assignment.")

            old.status = AssignmentStatus.REVOKED
            old.ended_at = now
            replacement = model(
                **{
                    _target_key(assignment_type): target_id,
                    "assignee_user_id": replacement_user_id,
                    "granted_by_user_id": actor.id,
                    "purpose": old.purpose,
                    "status": AssignmentStatus.ACTIVE,
                    "expires_at": now + _GRANT_DURATION,
                    "correlation_ref": old.correlation_ref,
                }
            )
            db.add(replacement)
            db.flush()
            _emit_event(
                db,
                old,
                event_type=AssignmentEventType.REASSIGNED,
                reason_code=AssignmentReasonCode.ADMIN_REASSIGNMENT,
                occurred_at=now,
                actor_user_id=actor.id,
                related_assignment_ref=replacement.assignment_ref,
                previous_expires_at=old.expires_at,
            )
            _emit_event(
                db,
                replacement,
                event_type=AssignmentEventType.GRANTED,
                reason_code=AssignmentReasonCode.ADMIN_REASSIGNMENT,
                occurred_at=now,
                actor_user_id=actor.id,
                related_assignment_ref=old.assignment_ref,
                new_expires_at=replacement.expires_at,
            )
            return old, replacement, False

        old, replacement, expired = _run_mutation(db, operation)
        if expired:
            raise _http_error(status.HTTP_409_CONFLICT, "Expired assignments cannot be reassigned.")
        return replacement

    @staticmethod
    def expire_assignment(db: Session, assignment_type: AssignmentType, assignment_id: int):
        def operation():
            model = _assignment_model(assignment_type)
            assignment = _fresh_first(
                db, db.query(model).filter(model.id == assignment_id)
            )
            if assignment is None:
                raise _http_error(status.HTTP_404_NOT_FOUND, "Assignment not found.")
            if assignment.status == AssignmentStatus.EXPIRED:
                return assignment
            if assignment.status != AssignmentStatus.ACTIVE:
                raise _http_error(status.HTTP_409_CONFLICT, "Only active assignments can expire.")
            now = _utc(get_utc_now())
            if _utc(assignment.expires_at) > now:
                raise _http_error(status.HTTP_409_CONFLICT, "Assignment has not expired.")
            _expire_assignment_row(db, assignment, now)
            return assignment

        return _run_mutation(db, operation)

    @staticmethod
    def authorize_lab_assignment(
        db: Session,
        recipient: User,
        lab_order_id: int,
        purpose: LabAssignmentPurpose,
    ) -> LabAssignment:
        if not isinstance(purpose, LabAssignmentPurpose):
            raise _http_error(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Purpose is invalid for this assignment workflow.",
            )
        user = _require_persistent_user(db, recipient, role=UserRole.LAB_TECHNICIAN)
        target = _locked_target(db, AssignmentType.LAB_ORDER, lab_order_id)
        _validate_target_for_purpose(target, AssignmentType.LAB_ORDER, purpose)
        assignment_query = (
            db.query(LabAssignment)
            .filter(
                LabAssignment.lab_order_id == lab_order_id,
                LabAssignment.assignee_user_id == user.id,
                LabAssignment.purpose == purpose,
                LabAssignment.status == AssignmentStatus.ACTIVE,
            )
            .order_by(LabAssignment.id.desc())
        )
        assignment = _fresh_first(db, assignment_query)
        if assignment is None or _utc(assignment.expires_at) <= _utc(get_utc_now()):
            raise _http_error(status.HTTP_403_FORBIDDEN, "A current assignment for this exact operation is required.")
        return assignment

    @staticmethod
    def authorize_pharmacy_assignment(
        db: Session,
        recipient: User,
        prescription_id: int,
        purpose: PharmacyAssignmentPurpose,
    ) -> PharmacyAssignment:
        if not isinstance(purpose, PharmacyAssignmentPurpose):
            raise _http_error(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Purpose is invalid for this assignment workflow.",
            )
        user = _require_persistent_user(db, recipient, role=UserRole.PHARMACY_STAFF)
        target = _locked_target(db, AssignmentType.PRESCRIPTION, prescription_id)
        _validate_target_for_purpose(target, AssignmentType.PRESCRIPTION, purpose)
        assignment_query = (
            db.query(PharmacyAssignment)
            .filter(
                PharmacyAssignment.prescription_id == prescription_id,
                PharmacyAssignment.assignee_user_id == user.id,
                PharmacyAssignment.purpose == purpose,
                PharmacyAssignment.status == AssignmentStatus.ACTIVE,
            )
            .order_by(PharmacyAssignment.id.desc())
        )
        assignment = _fresh_first(db, assignment_query)
        if assignment is None or _utc(assignment.expires_at) <= _utc(get_utc_now()):
            raise _http_error(status.HTTP_403_FORBIDDEN, "A current assignment for this exact operation is required.")
        return assignment

    @staticmethod
    def ensure_result_separation_of_duties(
        db: Session,
        lab_result_id: int,
        verifier_user_id: int,
    ) -> LabResult:
        """Reject verification by the technician who entered that result."""
        result = _fresh_first(db, db.query(LabResult).filter(LabResult.id == lab_result_id))
        if result is None:
            raise _http_error(status.HTTP_404_NOT_FOUND, "Lab result not found.")
        if result.entered_by_user_id == verifier_user_id:
            raise _http_error(
                status.HTTP_403_FORBIDDEN,
                "The result author cannot verify the same result.",
            )
        return result


assignment_service = AssignmentService()
