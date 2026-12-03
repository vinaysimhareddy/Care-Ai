"""Add nullable contextual and parent-child metadata columns to knowledge_chunks.

Revision ID: f1b2c3d4e5a6
Revises: e3a7b9c1d4f2
Create Date: 2026-12-03 00:10:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1b2c3d4e5a6"
down_revision: Union[str, None] = "e3a7b9c1d4f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "knowledge_chunks",
        sa.Column("parent_chunk_index", sa.Integer(), nullable=True),
    )
    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "chunk_role",
            sa.String(length=24),
            server_default=sa.text("'standard'"),
            nullable=False,
        ),
    )
    op.add_column(
        "knowledge_chunks",
        sa.Column("context_prefix", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("knowledge_chunks", "context_prefix")
    op.drop_column("knowledge_chunks", "chunk_role")
    op.drop_column("knowledge_chunks", "parent_chunk_index")
