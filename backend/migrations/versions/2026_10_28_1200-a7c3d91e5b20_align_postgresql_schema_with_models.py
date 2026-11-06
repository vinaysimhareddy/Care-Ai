"""Align PostgreSQL schema with current SQLAlchemy models.

Revision ID: a7c3d91e5b20
Revises: e1f2a3b4c5d6
Create Date: 2026-10-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "a7c3d91e5b20"
down_revision: Union[str, None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PRESCRIPTION_STATUS_LABELS = (
    "PRESCRIBED",
    "UNDER_REVIEW",
    "READY",
    "DISPENSED",
    "CANCELLED",
)
PRESCRIPTION_STATUS_TYPE = "prescriptionstatus"
PATIENT_REPORT_INDEX = "ix_ai_analysis_reports_patient_id"
PATIENT_REPORT_FK = "ai_analysis_reports_patient_id_fkey"


def _enum_labels(bind, schema: str, type_name: str) -> list[str]:
    return list(
        bind.execute(
            sa.text(
                """
                SELECT e.enumlabel
                FROM pg_type AS t
                JOIN pg_namespace AS n ON n.oid = t.typnamespace
                JOIN pg_enum AS e ON e.enumtypid = t.oid
                WHERE n.nspname = :schema AND t.typname = :type_name
                ORDER BY e.enumsortorder
                """
            ),
            {"schema": schema, "type_name": type_name},
        ).scalars()
    )


def _preflight(bind) -> tuple[object, str, bool, bool, bool]:
    inspector = sa.inspect(bind)
    table_names = set(inspector.get_table_names())
    required_tables = {"prescriptions", "ai_analysis_reports", "patient_profiles"}
    missing_tables = required_tables - table_names
    if missing_tables:
        raise RuntimeError(
            "Cannot align schema; required tables are missing: "
            + ", ".join(sorted(missing_tables))
        )

    prescription_columns = {
        column["name"]: column for column in inspector.get_columns("prescriptions")
    }
    report_columns = {
        column["name"]: column
        for column in inspector.get_columns("ai_analysis_reports")
    }
    patient_columns = {
        column["name"]: column
        for column in inspector.get_columns("patient_profiles")
    }
    if "status" not in prescription_columns:
        raise RuntimeError("Cannot align schema; prescriptions.status is missing.")
    for column_name in ("patient_id", "total_findings", "analysis_status"):
        if column_name not in report_columns:
            raise RuntimeError(
                f"Cannot align schema; ai_analysis_reports.{column_name} is missing."
            )
    if "id" not in patient_columns:
        raise RuntimeError("Cannot align schema; patient_profiles.id is missing.")

    if not isinstance(report_columns["patient_id"]["type"], sa.Integer):
        raise RuntimeError(
            "Cannot add the patient foreign key; ai_analysis_reports.patient_id is not an integer."
        )
    if not isinstance(report_columns["total_findings"]["type"], sa.Integer):
        raise RuntimeError(
            "Cannot align ai_analysis_reports.total_findings; its type is not an integer."
        )
    if not isinstance(report_columns["analysis_status"]["type"], sa.String):
        raise RuntimeError(
            "Cannot align ai_analysis_reports.analysis_status; its type is not a string."
        )

    unexpected_status = bind.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM prescriptions
            WHERE status IS NULL OR status::text NOT IN (
                'PRESCRIBED', 'UNDER_REVIEW', 'READY', 'DISPENSED', 'CANCELLED'
            )
            """
        )
    ).scalar_one()
    if unexpected_status:
        raise RuntimeError(
            "Cannot convert prescriptions.status; NULL or unexpected status values exist."
        )

    status_column = prescription_columns["status"]
    status_type = status_column["type"]
    if isinstance(status_type, postgresql.ENUM):
        if status_type.name != PRESCRIPTION_STATUS_TYPE:
            raise RuntimeError(
                "Cannot convert prescriptions.status; it uses an unexpected PostgreSQL enum."
            )
        enum_schema = status_type.schema
        if enum_schema is None:
            enum_schema = bind.execute(sa.text("SELECT current_schema()")).scalar_one()
        labels = _enum_labels(bind, enum_schema, PRESCRIPTION_STATUS_TYPE)
        if tuple(labels) != PRESCRIPTION_STATUS_LABELS:
            raise RuntimeError(
                "Cannot use prescriptionstatus; its labels do not match PrescriptionStatus."
            )
        convert_status_type = False
    elif isinstance(status_type, sa.String):
        enum_schema = bind.execute(sa.text("SELECT current_schema()")).scalar_one()
        existing_labels = _enum_labels(bind, enum_schema, PRESCRIPTION_STATUS_TYPE)
        if existing_labels and tuple(existing_labels) != PRESCRIPTION_STATUS_LABELS:
            raise RuntimeError(
                "Cannot create prescriptionstatus; a PostgreSQL enum with different labels exists."
            )
        convert_status_type = True
    else:
        raise RuntimeError(
            "Cannot convert prescriptions.status; its current database type is unsupported."
        )

    orphan_count = bind.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM ai_analysis_reports AS report
            LEFT JOIN patient_profiles AS patient ON patient.id = report.patient_id
            WHERE report.patient_id IS NOT NULL AND patient.id IS NULL
            """
        )
    ).scalar_one()
    if orphan_count:
        raise RuntimeError(
            "Cannot add the patient foreign key; orphan AI report patient references exist."
        )

    report_indexes = inspector.get_indexes("ai_analysis_reports")
    named_index = next(
        (index for index in report_indexes if index.get("name") == PATIENT_REPORT_INDEX),
        None,
    )
    if named_index and (
        named_index.get("column_names") != ["patient_id"] or named_index.get("unique")
    ):
        raise RuntimeError(
            f"Cannot create {PATIENT_REPORT_INDEX}; an incompatible index uses that name."
        )
    equivalent_indexes = [
        index
        for index in report_indexes
        if index.get("column_names") == ["patient_id"] and not index.get("unique")
    ]
    if equivalent_indexes and named_index is None:
        raise RuntimeError(
            "Cannot create the patient report index; an equivalent index has another name."
        )

    patient_fks = [
        fk
        for fk in inspector.get_foreign_keys("ai_analysis_reports")
        if "patient_id" in (fk.get("constrained_columns") or [])
    ]
    expected_fk_exists = False
    for fk in patient_fks:
        is_expected = (
            fk.get("referred_table") == "patient_profiles"
            and fk.get("constrained_columns") == ["patient_id"]
            and fk.get("referred_columns") == ["id"]
            and ((fk.get("options") or {}).get("ondelete") or "").upper() == "CASCADE"
        )
        if not is_expected:
            raise RuntimeError(
                "Cannot add the patient foreign key; a conflicting patient_id constraint exists."
            )
        expected_fk_exists = True

    return (
        inspector,
        enum_schema,
        convert_status_type,
        expected_fk_exists,
        status_column["nullable"],
    )


def upgrade() -> None:
    bind = op.get_bind()
    (
        inspector,
        enum_schema,
        convert_status_type,
        expected_fk_exists,
        status_was_nullable,
    ) = _preflight(bind)

    status_enum = postgresql.ENUM(
        *PRESCRIPTION_STATUS_LABELS,
        name=PRESCRIPTION_STATUS_TYPE,
        schema=enum_schema,
        create_type=False,
    )
    labels = _enum_labels(bind, enum_schema, PRESCRIPTION_STATUS_TYPE)
    if not labels:
        status_enum.create(bind, checkfirst=True)
        labels = _enum_labels(bind, enum_schema, PRESCRIPTION_STATUS_TYPE)
    if tuple(labels) != PRESCRIPTION_STATUS_LABELS:
        raise RuntimeError(
            "Cannot convert prescriptions.status; prescriptionstatus labels changed during upgrade."
        )

    if convert_status_type:
        status_column = next(
            column
            for column in inspector.get_columns("prescriptions")
            if column["name"] == "status"
        )
        op.alter_column(
            "prescriptions",
            "status",
            existing_type=sa.String(length=50),
            existing_nullable=status_column["nullable"],
            server_default=None,
        )
        preparer = bind.dialect.identifier_preparer
        qualified_enum = (
            f"{preparer.quote_schema(enum_schema)}."
            f"{preparer.quote(PRESCRIPTION_STATUS_TYPE)}"
        )
        op.alter_column(
            "prescriptions",
            "status",
            existing_type=sa.String(length=50),
            type_=status_enum,
            postgresql_using=f"status::text::{qualified_enum}",
        )

    preparer = bind.dialect.identifier_preparer
    qualified_enum = (
        f"{preparer.quote_schema(enum_schema)}."
        f"{preparer.quote(PRESCRIPTION_STATUS_TYPE)}"
    )
    op.alter_column(
        "prescriptions",
        "status",
        existing_type=status_enum,
        nullable=False,
        server_default=sa.text(f"'PRESCRIBED'::{qualified_enum}"),
        existing_nullable=status_was_nullable,
    )

    bind.execute(
        sa.text(
            "UPDATE ai_analysis_reports "
            "SET total_findings = 0 WHERE total_findings IS NULL"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE ai_analysis_reports "
            "SET analysis_status = 'COMPLETED' WHERE analysis_status IS NULL"
        )
    )
    report_columns = {
        column["name"]: column
        for column in inspector.get_columns("ai_analysis_reports")
    }
    op.alter_column(
        "ai_analysis_reports",
        "total_findings",
        existing_type=sa.Integer(),
        nullable=False,
        server_default=sa.text("0"),
        existing_nullable=report_columns["total_findings"]["nullable"],
    )
    op.alter_column(
        "ai_analysis_reports",
        "analysis_status",
        existing_type=sa.String(length=50),
        nullable=False,
        server_default=sa.text("'COMPLETED'"),
        existing_nullable=report_columns["analysis_status"]["nullable"],
    )

    if not expected_fk_exists:
        op.create_foreign_key(
            PATIENT_REPORT_FK,
            "ai_analysis_reports",
            "patient_profiles",
            ["patient_id"],
            ["id"],
            ondelete="CASCADE",
        )
    if not any(
        index.get("name") == PATIENT_REPORT_INDEX
        for index in inspector.get_indexes("ai_analysis_reports")
    ):
        op.create_index(
            PATIENT_REPORT_INDEX,
            "ai_analysis_reports",
            ["patient_id"],
            unique=False,
        )


def downgrade() -> None:
    raise RuntimeError(
        "This revision is forward-only: it backfills nullable values and changes "
        "prescriptions.status to a PostgreSQL enum. Recover with a reviewed forward migration."
    )
