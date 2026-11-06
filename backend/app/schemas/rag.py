"""Request and response schemas for approved knowledge source management."""
import re
from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole


class KnowledgeSourceCreate(BaseModel):
    """Admin-submitted, explicitly approved general or operational knowledge."""

    model_config = ConfigDict(extra="forbid")

    source_key: str = Field(min_length=3, max_length=120)
    title: str = Field(min_length=1, max_length=255)
    citation: str = Field(min_length=1, max_length=1000)
    approval_basis: str = Field(min_length=8, max_length=2000)
    allowed_roles: List[UserRole] = Field(min_length=1, max_length=5)
    content: str = Field(min_length=100, max_length=200_000)
    attests_no_patient_data: Literal[True]

    @field_validator("source_key")
    @classmethod
    def validate_source_key(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,118}[a-z0-9]", value):
            raise ValueError("source_key must use only lowercase letters, numbers, '.', '_' or '-'.")
        return value

    @field_validator("title", "citation", "approval_basis", "content")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value

    @field_validator("allowed_roles")
    @classmethod
    def require_unique_roles(cls, value: List[UserRole]) -> List[UserRole]:
        if len(set(value)) != len(value):
            raise ValueError("allowed_roles must not contain duplicates")
        return value


class KnowledgeSourceRead(BaseModel):
    source_key: str
    title: str
    citation: str
    approval_basis: str
    content_sha256: str
    allowed_roles: List[UserRole]
    approved_by_user_id: int | None = None
    deactivated_by_user_id: int | None = None
    is_active: bool
    deactivated_at: datetime | None = None
    created_at: datetime
    chunk_count: int

