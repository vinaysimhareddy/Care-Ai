"""Approved, role-scoped knowledge sources and their retrieval chunks."""
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import relationship

from app.database.base import Base
from app.models.base import TimeStampedModel


class KnowledgeSource(Base, TimeStampedModel):
    """An explicitly approved non-patient source available to role-scoped retrieval."""

    __tablename__ = "knowledge_sources"

    source_key = Column(String(120), nullable=False, unique=True, index=True)
    title = Column(String(255), nullable=False)
    citation = Column(String(1000), nullable=False)
    approval_basis = Column(Text, nullable=False)
    content_sha256 = Column(String(64), nullable=False)
    allowed_roles = Column(JSON, nullable=False)
    approved_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    deactivated_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    deactivated_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, server_default=text("true"))

    chunks = relationship(
        "KnowledgeChunk",
        back_populates="source",
        cascade="all, delete-orphan",
        order_by="KnowledgeChunk.chunk_index.asc()",
    )


class KnowledgeChunk(Base, TimeStampedModel):
    """A bounded source excerpt and its Gemini embedding."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("source_id", "chunk_index", name="uq_knowledge_chunk_source_index"),
        Index("ix_knowledge_chunks_source_id", "source_id"),
    )

    source_id = Column(
        Integer,
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index = Column(Integer, nullable=False)
    parent_chunk_index = Column(Integer, nullable=True)
    chunk_role = Column(String(24), nullable=False, default="standard", server_default=text("'standard'"))
    section = Column(String(255), nullable=True)
    context_prefix = Column(Text, nullable=True)
    content = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=False)
    embedding_model = Column(String(120), nullable=False)

    source = relationship("KnowledgeSource", back_populates="chunks")
