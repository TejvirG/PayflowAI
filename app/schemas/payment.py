"""
Pydantic schemas for the Payments API.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.payment import PaymentStatus


class PaymentCreateRequest(BaseModel):
    amount: float = Field(..., gt=0, examples=[2500.00])
    currency: str = Field(default="INR", examples=["INR"])
    description: str | None = Field(default=None, examples=["Order #4521 payment"])


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_id: str
    amount: float
    currency: str
    status: PaymentStatus
    gateway_used: str | None = None
    gateway_transaction_id: str | None = None
    fraud_score: float
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class PaymentListResponse(BaseModel):
    total: int
    payments: list[PaymentResponse]


class PaymentActionResponse(BaseModel):
    message: str
    payment: PaymentResponse
