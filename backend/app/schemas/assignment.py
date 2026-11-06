"""Request and minimal response schemas for assignment workflows."""
from datetime import datetime
from typing import Union

from pydantic import BaseModel, ConfigDict, Field

from app.models.assignment import (
    AssignmentStatus,
    AssignmentType,
    LabAssignmentPurpose,
    PharmacyAssignmentPurpose,
)


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LabAssignmentGrantRequest(_StrictRequest):
    recipient_user_id: int = Field(..., ge=1)
    purpose: LabAssignmentPurpose


class PharmacyAssignmentGrantRequest(_StrictRequest):
    recipient_user_id: int = Field(..., ge=1)
    purpose: PharmacyAssignmentPurpose


class HistoricalReviewGrantRequest(_StrictRequest):
    assignment_type: AssignmentType
    target_id: int = Field(..., ge=1)
    recipient_user_id: int = Field(..., ge=1)


class AssignmentReassignRequest(_StrictRequest):
    replacement_user_id: int = Field(..., ge=1)


class AssignmentRead(BaseModel):
    """Minimal assignment lifecycle response; deliberately omits clinical and audit data."""

    id: int
    assignment_type: AssignmentType
    target_id: int
    assignee_user_id: int
    purpose: Union[LabAssignmentPurpose, PharmacyAssignmentPurpose]
    status: AssignmentStatus
    expires_at: datetime
    ended_at: datetime | None = None

