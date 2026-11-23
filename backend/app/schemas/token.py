"""Authentication Token schemas."""
from typing import Optional
from pydantic import BaseModel


class Token(BaseModel):
    """JWT Access Token response payload."""
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: int
    email: str
    full_name: str
    is_verified: Optional[bool] = None
    requires_approval: Optional[bool] = None
    approval_status: Optional[str] = None


class TokenPayload(BaseModel):
    """Decoded JWT payload structure."""
    sub: Optional[str] = None
    role: Optional[str] = None
    exp: Optional[int] = None
