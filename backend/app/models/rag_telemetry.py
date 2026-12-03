"""Non-PHI RAG evaluation and production observability telemetry model."""
from sqlalchemy import Boolean, Column, Float, Integer, JSON, String

from app.database.base import Base
from app.models.base import TimeStampedModel


class RAGTelemetry(Base, TimeStampedModel):
    """Stores anonymized performance, token, retrieval metadata, and guardrail flags (never PHI)."""

    __tablename__ = "rag_telemetry"

    pipeline_config = Column(String(64), nullable=False, index=True, default="E1_baseline")
    user_role = Column(String(32), nullable=False, index=True)
    channel = Column(String(32), nullable=False, index=True)
    model_name = Column(String(100), nullable=False)
    embedding_model = Column(String(100), nullable=False)

    retrieval_ms = Column(Float, nullable=False, default=0.0)
    embedding_ms = Column(Float, nullable=False, default=0.0)
    generation_ms = Column(Float, nullable=False, default=0.0)
    total_ms = Column(Float, nullable=False, default=0.0)

    # Strictly non-PHI chunk identifiers & similarity scores: [{"chunk_id": int|None, "source_key": str, "score": float}]
    retrieved_chunks_meta = Column(JSON, nullable=False, default=list)
    retrieved_count = Column(Integer, nullable=False, default=0)
    top_score = Column(Float, nullable=True)

    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    embedding_tokens = Column(Integer, nullable=False, default=0)
    estimated_cost_usd = Column(Float, nullable=False, default=0.0)

    abstained = Column(Boolean, nullable=False, default=False)
    guardrail_triggered = Column(Boolean, nullable=False, default=False)
    guardrail_reason = Column(String(100), nullable=True)
    citation_count = Column(Integer, nullable=False, default=0)
    valid_citation_count = Column(Integer, nullable=False, default=0)
    fallback_used = Column(Boolean, nullable=False, default=False)
