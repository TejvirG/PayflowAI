"""
Pydantic schemas for fraud events (admin visibility).
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FraudEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: int
    merchant_id: int
    score: float
    reason: str
    is_rejected: bool
    created_at: datetime


class FraudEventListResponse(BaseModel):
    total: int
    fraud_events: list[FraudEventResponse]
