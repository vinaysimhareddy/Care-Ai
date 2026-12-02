"""Pydantic schemas for Pharmacy medicine inventory & AI/RAG Assistant."""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PharmacyInventoryRead(BaseModel):
    """Read schema for live pharmacy inventory records."""

    id: int
    medicine_name: str
    generic_name: Optional[str] = None
    category: str
    dosage_form: str
    strength: str
    stock_quantity: int
    unit: str
    reorder_level: int
    is_low_stock: bool
    storage_instructions: Optional[str] = None
    precautions: Optional[str] = None
    requires_prescription: bool
    is_active: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PharmacyAIChatRequest(BaseModel):
    """Validated request payload for Pharmacy AI Assistant chat."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Pharmacy staff question or dispensary workflow inquiry.",
    )
    conversation_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional existing conversation thread ID.",
    )
    prescription_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional assigned prescription ID for focused review.",
    )

    @field_validator("message")
    @classmethod
    def require_nonblank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank")
        return cleaned


class PharmacyAISourceReference(BaseModel):
    """Structured RAG citation metadata returned to the Pharmacy dashboard UI."""

    source_token: str
    source_key: str
    title: str
    section: Optional[str] = None
    citation: str
    score: float


class PharmacyAIChatResponse(BaseModel):
    """Structured response for Pharmacy AI & RAG chat turns."""

    conversation_id: int
    assistant_response: str
    role: str
    model_name: str
    created_at: datetime
    sources: List[PharmacyAISourceReference] = []
    evidence_sufficient: bool = True
    assigned_prescriptions_count: int = 0
    inventory_items_referenced: List[str] = []
    safety_metadata: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


class PharmacyAIContextSummary(BaseModel):
    """Authorized dispensary, inventory, and RAG availability summary for Pharmacy Staff."""

    assigned_prescriptions_count: int = 0
    assigned_prescription_ids: List[int] = []
    awaiting_review_count: int = 0
    ready_for_dispensing_count: int = 0
    inventory_items_count: int = 0
    low_stock_count: int = 0
    approved_rag_sources_count: int = 0
