"""Explicit lab and pharmacy work assignments and their lifecycle audit events."""
import enum
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import relationship

from app.database.base import Base
from app.models.base import TimeStampedModel


class LabAssignmentPurpose(str, enum.Enum):
    """A specific permitted operation on a laboratory order."""

    COLLECT_SAMPLE = "COLLECT_SAMPLE"
    PROCESS_ORDER = "PROCESS_ORDER"
    ENTER_RESULTS = "ENTER_RESULTS"
    VERIFY_RESULTS = "VERIFY_RESULTS"
    RELEASE_RESULTS = "RELEASE_RESULTS"
    HISTORICAL_REVIEW = "HISTORICAL_REVIEW"


class PharmacyAssignmentPurpose(str, enum.Enum):
    """A specific permitted operation on a prescription."""

    REVIEW_PRESCRIPTION = "REVIEW_PRESCRIPTION"
    DISPENSE_PRESCRIPTION = "DISPENSE_PRESCRIPTION"
    HISTORICAL_REVIEW = "HISTORICAL_REVIEW"


class AssignmentStatus(str, enum.Enum):
    """Terminal states are retained and cannot be reactivated."""

    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class AssignmentEventType(str, enum.Enum):
    """Lifecycle events retained independently from operational status."""

    GRANTED = "GRANTED"
    RENEWED = "RENEWED"
    REVOKED = "REVOKED"
    REASSIGNED = "REASSIGNED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class AssignmentType(str, enum.Enum):
    """Nonclinical workflow target category retained in audit snapshots."""

    LAB_ORDER = "LAB_ORDER"
    PRESCRIPTION = "PRESCRIPTION"


class AssignmentReasonCode(str, enum.Enum):
    """Controlled, nonclinical reasons; free-form clinical text is not stored."""

    ADMIN_GRANT = "ADMIN_GRANT"
    HISTORICAL_REVIEW_GRANT = "HISTORICAL_REVIEW_GRANT"
    ADMIN_RENEWAL = "ADMIN_RENEWAL"
    ADMIN_REVOCATION = "ADMIN_REVOCATION"
    ADMIN_REASSIGNMENT = "ADMIN_REASSIGNMENT"
    WORK_COMPLETED = "WORK_COMPLETED"
    WORK_CANCELLED = "WORK_CANCELLED"
    TIME_EXPIRY = "TIME_EXPIRY"


def _enum(enum_class: type[enum.Enum], name: str) -> SQLEnum:
    """Use checked VARCHAR enums for consistent PostgreSQL and SQLite behavior."""
    return SQLEnum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
    )


class LabAssignment(Base, TimeStampedModel):
    """Purpose-scoped grant for an explicitly authorized laboratory staff member."""

    __tablename__ = "lab_assignments"

    assignment_ref = Column(Uuid(as_uuid=True), default=uuid4, unique=True, nullable=False)
    correlation_ref = Column(Uuid(as_uuid=True), default=uuid4, nullable=False, index=True)
    lab_order_id = Column(
        Integer,
        ForeignKey("lab_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assignee_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    granted_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purpose = Column(_enum(LabAssignmentPurpose, "lab_assignment_purpose"), nullable=False)
    status = Column(
        _enum(AssignmentStatus, "lab_assignment_status"),
        default=AssignmentStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
        nullable=False,
        index=True,
    )
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    lab_order = relationship("LabOrder")
    assignee = relationship("User", foreign_keys=[assignee_user_id])
    granted_by = relationship("User", foreign_keys=[granted_by_user_id])

    __table_args__ = (
        Index(
            "uq_lab_assignment_active_scope",
            "lab_order_id",
            "assignee_user_id",
            "purpose",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
        Index(
            "ix_lab_assignment_authorization_lookup",
            "lab_order_id",
            "assignee_user_id",
            "purpose",
            "status",
            "expires_at",
        ),
    )


class PharmacyAssignment(Base, TimeStampedModel):
    """Purpose-scoped grant for an explicitly authorized pharmacy staff member."""

    __tablename__ = "pharmacy_assignments"

    assignment_ref = Column(Uuid(as_uuid=True), default=uuid4, unique=True, nullable=False)
    correlation_ref = Column(Uuid(as_uuid=True), default=uuid4, nullable=False, index=True)
    prescription_id = Column(
        Integer,
        ForeignKey("prescriptions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assignee_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    granted_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purpose = Column(
        _enum(PharmacyAssignmentPurpose, "pharmacy_assignment_purpose"),
        nullable=False,
    )
    status = Column(
        _enum(AssignmentStatus, "pharmacy_assignment_status"),
        default=AssignmentStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
        nullable=False,
        index=True,
    )
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    prescription = relationship("Prescription")
    assignee = relationship("User", foreign_keys=[assignee_user_id])
    granted_by = relationship("User", foreign_keys=[granted_by_user_id])

    __table_args__ = (
        Index(
            "uq_pharmacy_assignment_active_scope",
            "prescription_id",
            "assignee_user_id",
            "purpose",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
        Index(
            "ix_pharmacy_assignment_authorization_lookup",
            "prescription_id",
            "assignee_user_id",
            "purpose",
            "status",
            "expires_at",
        ),
    )


class _AssignmentAuditEvent:
    """Shared lifecycle columns; concrete tables keep target FKs enforceable."""

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    actor_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type = Column(
        _enum(AssignmentEventType, "assignment_event_type"),
        nullable=False,
    )
    assignment_type = Column(_enum(AssignmentType, "assignment_type"), nullable=False)
    correlation_ref = Column(Uuid(as_uuid=True), nullable=False, index=True)
    assignment_ref = Column(Uuid(as_uuid=True), nullable=False, index=True)
    related_assignment_ref = Column(Uuid(as_uuid=True), nullable=True, index=True)
    reason_code = Column(
        _enum(AssignmentReasonCode, "assignment_reason_code"),
        nullable=False,
    )
    occurred_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=text("CURRENT_TIMESTAMP"),
        nullable=False,
        index=True,
    )
    previous_expires_at = Column(DateTime(timezone=True), nullable=True)
    new_expires_at = Column(DateTime(timezone=True), nullable=True)


class LabAssignmentEvent(Base, _AssignmentAuditEvent):
    """Immutable lifecycle event for a laboratory assignment."""

    __tablename__ = "lab_assignment_events"

    assignment_id = Column(
        Integer,
        ForeignKey("lab_assignments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purpose_snapshot = Column(
        _enum(LabAssignmentPurpose, "lab_assignment_event_purpose_snapshot"),
        nullable=False,
    )

    assignment = relationship("LabAssignment")
    actor = relationship(
        "User", foreign_keys=lambda: [LabAssignmentEvent.actor_user_id]
    )

    __table_args__ = (
        Index("ix_lab_assignment_event_history", "assignment_id", "occurred_at"),
    )


class PharmacyAssignmentEvent(Base, _AssignmentAuditEvent):
    """Immutable lifecycle event for a pharmacy assignment."""

    __tablename__ = "pharmacy_assignment_events"

    assignment_id = Column(
        Integer,
        ForeignKey("pharmacy_assignments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purpose_snapshot = Column(
        _enum(PharmacyAssignmentPurpose, "pharmacy_assignment_event_purpose_snapshot"),
        nullable=False,
    )

    assignment = relationship("PharmacyAssignment")
    actor = relationship(
        "User", foreign_keys=lambda: [PharmacyAssignmentEvent.actor_user_id]
    )

    __table_args__ = (
        Index("ix_pharmacy_assignment_event_history", "assignment_id", "occurred_at"),
    )
