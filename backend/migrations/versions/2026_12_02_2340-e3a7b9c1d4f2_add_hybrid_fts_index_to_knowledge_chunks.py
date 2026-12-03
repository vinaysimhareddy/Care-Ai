"""Add PostgreSQL full-text GIN index for hybrid RAG retrieval on knowledge_chunks.

Revision ID: e3a7b9c1d4f2
Revises: d9e4f2a1b3c5
Create Date: 2026-12-02 23:40:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e3a7b9c1d4f2"
down_revision: Union[str, None] = "d9e4f2a1b3c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            sa.text(
                "CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_fts_gin "
                "ON knowledge_chunks USING gin "
                "(to_tsvector('english', coalesce(section, '') || ' ' || content))"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("DROP INDEX IF EXISTS ix_knowledge_chunks_fts_gin"))
