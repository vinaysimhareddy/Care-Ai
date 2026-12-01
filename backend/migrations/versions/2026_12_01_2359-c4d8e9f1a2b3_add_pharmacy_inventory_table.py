"""Add pharmacy_inventory table for medicine stock tracking.

Revision ID: c4d8e9f1a2b3
Revises: e8f1c6a9d204
Create Date: 2026-12-01 23:59:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4d8e9f1a2b3"
down_revision: Union[str, None] = "e8f1c6a9d204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pharmacy_inventory",
        sa.Column("medicine_name", sa.String(length=200), nullable=False),
        sa.Column("generic_name", sa.String(length=200), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=False),
        sa.Column("dosage_form", sa.String(length=80), nullable=False),
        sa.Column("strength", sa.String(length=80), nullable=False),
        sa.Column("stock_quantity", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("unit", sa.String(length=40), server_default=sa.text("'units'"), nullable=False),
        sa.Column("reorder_level", sa.Integer(), server_default=sa.text("20"), nullable=False),
        sa.Column("storage_instructions", sa.String(length=255), nullable=True),
        sa.Column("precautions", sa.Text(), nullable=True),
        sa.Column("requires_prescription", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pharmacy_inventory_medicine_name", "pharmacy_inventory", ["medicine_name"], unique=True)
    op.create_index("ix_pharmacy_inventory_generic_name", "pharmacy_inventory", ["generic_name"], unique=False)
    op.create_index("ix_pharmacy_inventory_category", "pharmacy_inventory", ["category"], unique=False)
    op.create_index("ix_pharmacy_inventory_is_active", "pharmacy_inventory", ["is_active"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_pharmacy_inventory_is_active", table_name="pharmacy_inventory")
    op.drop_index("ix_pharmacy_inventory_category", table_name="pharmacy_inventory")
    op.drop_index("ix_pharmacy_inventory_generic_name", table_name="pharmacy_inventory")
    op.drop_index("ix_pharmacy_inventory_medicine_name", table_name="pharmacy_inventory")
    op.drop_table("pharmacy_inventory")
