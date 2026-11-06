"""Add role-scoped approved knowledge sources and embeddings.

Revision ID: e8f1c6a9d204
Revises: f4b7c8d9e012
Create Date: 2026-10-31 18:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8f1c6a9d204"
down_revision: Union[str, None] = "f4b7c8d9e012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "knowledge_sources",
        sa.Column("source_key", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("citation", sa.String(length=1000), nullable=False),
        sa.Column("approval_basis", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("allowed_roles", sa.JSON(), nullable=False),
        sa.Column("approved_by_user_id", sa.Integer(), nullable=True),
        sa.Column("deactivated_by_user_id", sa.Integer(), nullable=True),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deactivated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_sources_source_key", "knowledge_sources", ["source_key"], unique=True)
    op.create_index("ix_knowledge_sources_approved_by_user_id", "knowledge_sources", ["approved_by_user_id"], unique=False)
    op.create_index("ix_knowledge_sources_id", "knowledge_sources", ["id"], unique=False)

    op.create_table(
        "knowledge_chunks",
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(length=255), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.Column("embedding_model", sa.String(length=120), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id", "chunk_index", name="uq_knowledge_chunk_source_index"),
    )
    op.create_index("ix_knowledge_chunks_source_id", "knowledge_chunks", ["source_id"], unique=False)
    op.create_index("ix_knowledge_chunks_id", "knowledge_chunks", ["id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    source_count = bind.execute(sa.text("SELECT COUNT(*) FROM knowledge_sources")).scalar_one()
    if source_count:
        raise RuntimeError(
            "Refusing to drop approved RAG sources during downgrade; archive or export the corpus first."
        )
    op.drop_index("ix_knowledge_chunks_id", table_name="knowledge_chunks")
    op.drop_index("ix_knowledge_chunks_source_id", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    op.drop_index("ix_knowledge_sources_approved_by_user_id", table_name="knowledge_sources")
    op.drop_index("ix_knowledge_sources_source_key", table_name="knowledge_sources")
    op.drop_index("ix_knowledge_sources_id", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
