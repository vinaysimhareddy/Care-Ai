"""Pydantic schemas for Laboratory Dashboard AI & RAG Assistant."""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class LabAIChatRequest(BaseModel):
    """Validated request payload for Laboratory AI Assistant chat."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Laboratory staff question or workflow inquiry.",
    )
    conversation_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional existing conversation thread ID.",
    )
    order_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional assigned lab order ID for focused context.",
    )

    @field_validator("message")
    @classmethod
    def require_nonblank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank")
        return cleaned


class LabAISourceReference(BaseModel):
    """Structured RAG citation metadata returned to the Laboratory dashboard UI."""

    source_token: str
    source_key: str
    title: str
    section: Optional[str] = None
    citation: str
    score: float


class LabAIChatResponse(BaseModel):
    """Structured response for Laboratory AI & RAG chat turns."""

    conversation_id: int
    assistant_response: str
    role: str
    model_name: str
    created_at: datetime
    sources: List[LabAISourceReference] = []
    evidence_sufficient: bool = True
    assigned_orders_count: int = 0
    catalog_tests_referenced: List[str] = []
    safety_metadata: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


class LabAIContextSummary(BaseModel):
    """Authorized operational & RAG availability summary for Lab Technician panel."""

    assigned_orders_count: int = 0
    assigned_order_ids: List[int] = []
    pending_collection_count: int = 0
    awaiting_verification_count: int = 0
    critical_alerts_count: int = 0
    active_catalog_tests_count: int = 0
    approved_rag_sources_count: int = 0
