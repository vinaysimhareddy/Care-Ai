"""Add lab_profiles and pharmacy_profiles tables for role registration and admin approval.

Revision ID: 9a8b7c6d5e4f
Revises: f1b2c3d4e5a6
Create Date: 2026-12-03 12:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9a8b7c6d5e4f"
down_revision: Union[str, None] = "f1b2c3d4e5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lab_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("lab_name", sa.String(length=255), nullable=False),
        sa.Column("license_number", sa.String(length=100), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("approval_status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
        sa.UniqueConstraint("license_number"),
    )
    op.create_index("ix_lab_profiles_id", "lab_profiles", ["id"], unique=False)
    op.create_index("ix_lab_profiles_user_id", "lab_profiles", ["user_id"], unique=True)
    op.create_index("ix_lab_profiles_approval_status", "lab_profiles", ["approval_status"], unique=False)

    op.create_table(
        "pharmacy_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_name", sa.String(length=255), nullable=False),
        sa.Column("license_number", sa.String(length=100), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("approval_status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
        sa.UniqueConstraint("license_number"),
    )
    op.create_index("ix_pharmacy_profiles_id", "pharmacy_profiles", ["id"], unique=False)
    op.create_index("ix_pharmacy_profiles_user_id", "pharmacy_profiles", ["user_id"], unique=True)
    op.create_index("ix_pharmacy_profiles_approval_status", "pharmacy_profiles", ["approval_status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_pharmacy_profiles_approval_status", table_name="pharmacy_profiles")
    op.drop_index("ix_pharmacy_profiles_user_id", table_name="pharmacy_profiles")
    op.drop_index("ix_pharmacy_profiles_id", table_name="pharmacy_profiles")
    op.drop_table("pharmacy_profiles")

    op.drop_index("ix_lab_profiles_approval_status", table_name="lab_profiles")
    op.drop_index("ix_lab_profiles_user_id", table_name="lab_profiles")
    op.drop_index("ix_lab_profiles_id", table_name="lab_profiles")
    op.drop_table("lab_profiles")
