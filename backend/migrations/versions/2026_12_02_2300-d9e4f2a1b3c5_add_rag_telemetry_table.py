"""Add rag_telemetry table for non-PHI RAG latency, cost, and guardrail telemetry.

Revision ID: d9e4f2a1b3c5
Revises: c4d8e9f1a2b3
Create Date: 2026-12-02 23:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d9e4f2a1b3c5"
down_revision: Union[str, None] = "c4d8e9f1a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rag_telemetry",
        sa.Column("pipeline_config", sa.String(length=64), server_default=sa.text("'E1_baseline'"), nullable=False),
        sa.Column("user_role", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column("retrieval_ms", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("embedding_ms", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("generation_ms", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_ms", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("retrieved_chunks_meta", sa.JSON(), nullable=False),
        sa.Column("retrieved_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("top_score", sa.Float(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("embedding_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("abstained", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("guardrail_triggered", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("guardrail_reason", sa.String(length=100), nullable=True),
        sa.Column("citation_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("valid_citation_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rag_telemetry_pipeline_config", "rag_telemetry", ["pipeline_config"], unique=False)
    op.create_index("ix_rag_telemetry_user_role", "rag_telemetry", ["user_role"], unique=False)
    op.create_index("ix_rag_telemetry_channel", "rag_telemetry", ["channel"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_rag_telemetry_channel", table_name="rag_telemetry")
    op.drop_index("ix_rag_telemetry_user_role", table_name="rag_telemetry")
    op.drop_index("ix_rag_telemetry_pipeline_config", table_name="rag_telemetry")
    op.drop_table("rag_telemetry")
