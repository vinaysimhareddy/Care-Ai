"""Pydantic schemas for the centralized role-aware CareAI Assistant."""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole


class AIChatRequest(BaseModel):
    """Payload for user interaction with the CareAI Assistant."""
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="The message or inquiry sent to the CareAI Assistant.",
    )
    conversation_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional existing conversation thread ID to continue context.",
    )

    @field_validator("message")
    @classmethod
    def require_nonblank_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message must not be blank")
        return value


class AIMessageRead(BaseModel):
    """Schema representing an individual stored message turn."""
    id: int
    conversation_id: int
    sender: str
    content: str
    model_name: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIConversationSummary(BaseModel):
    """Summary overview of a user conversation thread for navigation lists."""
    id: int
    user_id: int
    role: UserRole
    title: str
    message_count: int = 0
    last_message_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIConversationRead(BaseModel):
    """Detailed conversation thread including all ordered message history."""
    id: int
    user_id: int
    role: UserRole
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[AIMessageRead] = []

    model_config = ConfigDict(from_attributes=True)


class AIChatResponse(BaseModel):
    """Response returned by the CareAI Assistant after processing an interaction turn."""
    conversation_id: int
    assistant_response: str
    role: str
    model_name: str
    created_at: datetime
    safety_metadata: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


class AIConfigRead(BaseModel):
    """Schema representing active AI subsystem status."""
    provider: str
    model_name: str
    has_live_credentials: bool
    active_engine: str
    is_live_ai: bool


class AIConfigUpdate(BaseModel):
    """Payload to configure or update the Gemini API key at runtime."""
    api_key: str = Field(default="", description="Google Gemini API key from Google AI Studio")

