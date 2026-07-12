"""
Pydantic schemas for API Key management endpoints.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ApiKeyCreateRequest(BaseModel):
    label: str | None = Field(default=None, examples=["Production key - backend server"])


class ApiKeyCreatedResponse(BaseModel):
    """Returned ONLY at creation time — includes the raw plaintext key."""
    id: int
    api_key: str = Field(..., description="Raw plaintext key. Shown only once.")
    key_preview: str
    is_active: bool
    created_at: datetime


class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key_preview: str
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None = None


class ApiKeyListResponse(BaseModel):
    total: int
    api_keys: list[ApiKeyResponse]
