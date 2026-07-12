"""
Pydantic schemas for authentication & merchant profile endpoints.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class MerchantRegisterRequest(BaseModel):
    email: EmailStr = Field(..., examples=["merchant@example.com"])
    password: str = Field(..., min_length=8, examples=["StrongPass123!"])
    business_name: str = Field(..., min_length=2, max_length=255, examples=["Acme Retail Pvt Ltd"])


class LoginRequest(BaseModel):
    email: EmailStr = Field(..., examples=["merchant@example.com"])
    password: str = Field(..., examples=["StrongPass123!"])


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    business_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class RegisterResponse(BaseModel):
    user: UserProfileResponse
    tokens: TokenResponse
    api_key: str = Field(..., description="Plaintext API key — shown only once, store it securely.")
