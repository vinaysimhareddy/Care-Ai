"""Create purpose-scoped lab and pharmacy assignments with retained events.

Revision ID: f4b7c8d9e012
Revises: a7c3d91e5b20
Create Date: 2026-10-28 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f4b7c8d9e012"
down_revision: Union[str, None] = "a7c3d91e5b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


LAB_PURPOSES = (
    "COLLECT_SAMPLE",
    "PROCESS_ORDER",
    "ENTER_RESULTS",
    "VERIFY_RESULTS",
    "RELEASE_RESULTS",
    "HISTORICAL_REVIEW",
)
PHARMACY_PURPOSES = (
    "REVIEW_PRESCRIPTION",
    "DISPENSE_PRESCRIPTION",
    "HISTORICAL_REVIEW",
)
ASSIGNMENT_STATUSES = ("ACTIVE", "COMPLETED", "CANCELLED", "REVOKED", "EXPIRED")
EVENT_TYPES = (
    "GRANTED",
    "RENEWED",
    "REVOKED",
    "REASSIGNED",
    "COMPLETED",
    "CANCELLED",
    "EXPIRED",
)
ASSIGNMENT_TYPES = ("LAB_ORDER", "PRESCRIPTION")
REASON_CODES = (
    "ADMIN_GRANT",
    "HISTORICAL_REVIEW_GRANT",
    "ADMIN_RENEWAL",
    "ADMIN_REVOCATION",
    "ADMIN_REASSIGNMENT",
    "WORK_COMPLETED",
    "WORK_CANCELLED",
    "TIME_EXPIRY",
)


def _checked_enum(*labels: str, name: str) -> sa.Enum:
    return sa.Enum(
        *labels,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
    )


def upgrade() -> None:
    op.create_table(
        "lab_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("assignment_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("correlation_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("lab_order_id", sa.Integer(), nullable=False),
        sa.Column("assignee_user_id", sa.Integer(), nullable=False),
        sa.Column("granted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("purpose", _checked_enum(*LAB_PURPOSES, name="lab_assignment_purpose"), nullable=False),
        sa.Column(
            "status",
            _checked_enum(*ASSIGNMENT_STATUSES, name="lab_assignment_status"),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["assignee_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lab_order_id"], ["lab_orders.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assignment_ref"),
    )
    op.create_index("ix_lab_assignments_id", "lab_assignments", ["id"], unique=False)
    op.create_index("ix_lab_assignments_lab_order_id", "lab_assignments", ["lab_order_id"], unique=False)
    op.create_index("ix_lab_assignments_assignee_user_id", "lab_assignments", ["assignee_user_id"], unique=False)
    op.create_index("ix_lab_assignments_granted_by_user_id", "lab_assignments", ["granted_by_user_id"], unique=False)
    op.create_index("ix_lab_assignments_status", "lab_assignments", ["status"], unique=False)
    op.create_index("ix_lab_assignments_expires_at", "lab_assignments", ["expires_at"], unique=False)
    op.create_index("ix_lab_assignments_correlation_ref", "lab_assignments", ["correlation_ref"], unique=False)
    op.create_index(
        "uq_lab_assignment_active_scope",
        "lab_assignments",
        ["lab_order_id", "assignee_user_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
        sqlite_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index(
        "ix_lab_assignment_authorization_lookup",
        "lab_assignments",
        ["lab_order_id", "assignee_user_id", "purpose", "status", "expires_at"],
        unique=False,
    )

    op.create_table(
        "pharmacy_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("assignment_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("correlation_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("prescription_id", sa.Integer(), nullable=False),
        sa.Column("assignee_user_id", sa.Integer(), nullable=False),
        sa.Column("granted_by_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "purpose",
            _checked_enum(*PHARMACY_PURPOSES, name="pharmacy_assignment_purpose"),
            nullable=False,
        ),
        sa.Column(
            "status",
            _checked_enum(*ASSIGNMENT_STATUSES, name="pharmacy_assignment_status"),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["assignee_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["prescription_id"], ["prescriptions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assignment_ref"),
    )
    op.create_index("ix_pharmacy_assignments_id", "pharmacy_assignments", ["id"], unique=False)
    op.create_index("ix_pharmacy_assignments_prescription_id", "pharmacy_assignments", ["prescription_id"], unique=False)
    op.create_index("ix_pharmacy_assignments_assignee_user_id", "pharmacy_assignments", ["assignee_user_id"], unique=False)
    op.create_index("ix_pharmacy_assignments_granted_by_user_id", "pharmacy_assignments", ["granted_by_user_id"], unique=False)
    op.create_index("ix_pharmacy_assignments_status", "pharmacy_assignments", ["status"], unique=False)
    op.create_index("ix_pharmacy_assignments_expires_at", "pharmacy_assignments", ["expires_at"], unique=False)
    op.create_index("ix_pharmacy_assignments_correlation_ref", "pharmacy_assignments", ["correlation_ref"], unique=False)
    op.create_index(
        "uq_pharmacy_assignment_active_scope",
        "pharmacy_assignments",
        ["prescription_id", "assignee_user_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
        sqlite_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index(
        "ix_pharmacy_assignment_authorization_lookup",
        "pharmacy_assignments",
        ["prescription_id", "assignee_user_id", "purpose", "status", "expires_at"],
        unique=False,
    )

    op.create_table(
        "lab_assignment_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("event_type", _checked_enum(*EVENT_TYPES, name="assignment_event_type"), nullable=False),
        sa.Column("assignment_type", _checked_enum(*ASSIGNMENT_TYPES, name="assignment_type"), nullable=False),
        sa.Column("correlation_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("assignment_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("related_assignment_ref", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "reason_code",
            _checked_enum(*REASON_CODES, name="assignment_reason_code"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("previous_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assignment_id", sa.Integer(), nullable=True),
        sa.Column(
            "purpose_snapshot",
            _checked_enum(*LAB_PURPOSES, name="lab_assignment_event_purpose_snapshot"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assignment_id"], ["lab_assignments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lab_assignment_events_id", "lab_assignment_events", ["id"], unique=False)
    op.create_index("ix_lab_assignment_events_actor_user_id", "lab_assignment_events", ["actor_user_id"], unique=False)
    op.create_index("ix_lab_assignment_events_event_type", "lab_assignment_events", ["event_type"], unique=False)
    op.create_index("ix_lab_assignment_events_occurred_at", "lab_assignment_events", ["occurred_at"], unique=False)
    op.create_index("ix_lab_assignment_events_assignment_id", "lab_assignment_events", ["assignment_id"], unique=False)
    op.create_index("ix_lab_assignment_events_correlation_ref", "lab_assignment_events", ["correlation_ref"], unique=False)
    op.create_index("ix_lab_assignment_events_assignment_ref", "lab_assignment_events", ["assignment_ref"], unique=False)
    op.create_index("ix_lab_assignment_events_related_assignment_ref", "lab_assignment_events", ["related_assignment_ref"], unique=False)
    op.create_index("ix_lab_assignment_event_history", "lab_assignment_events", ["assignment_id", "occurred_at"], unique=False)

    op.create_table(
        "pharmacy_assignment_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("event_type", _checked_enum(*EVENT_TYPES, name="assignment_event_type"), nullable=False),
        sa.Column("assignment_type", _checked_enum(*ASSIGNMENT_TYPES, name="assignment_type"), nullable=False),
        sa.Column("correlation_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("assignment_ref", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("related_assignment_ref", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "reason_code",
            _checked_enum(*REASON_CODES, name="assignment_reason_code"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("previous_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assignment_id", sa.Integer(), nullable=True),
        sa.Column(
            "purpose_snapshot",
            _checked_enum(*PHARMACY_PURPOSES, name="pharmacy_assignment_event_purpose_snapshot"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assignment_id"], ["pharmacy_assignments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pharmacy_assignment_events_id", "pharmacy_assignment_events", ["id"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_actor_user_id", "pharmacy_assignment_events", ["actor_user_id"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_event_type", "pharmacy_assignment_events", ["event_type"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_occurred_at", "pharmacy_assignment_events", ["occurred_at"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_assignment_id", "pharmacy_assignment_events", ["assignment_id"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_correlation_ref", "pharmacy_assignment_events", ["correlation_ref"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_assignment_ref", "pharmacy_assignment_events", ["assignment_ref"], unique=False)
    op.create_index("ix_pharmacy_assignment_events_related_assignment_ref", "pharmacy_assignment_events", ["related_assignment_ref"], unique=False)
    op.create_index("ix_pharmacy_assignment_event_history", "pharmacy_assignment_events", ["assignment_id", "occurred_at"], unique=False)


def downgrade() -> None:
    raise RuntimeError(
        "This revision is intentionally forward-only. Dropping its tables would destroy "
        "retained assignment lifecycle events. Roll back application code independently; "
        "correct database state with a separately reviewed forward migration."
    )
