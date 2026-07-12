"""
Pydantic schemas for Admin dashboard & gateway statistics endpoints.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GatewayStatsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    gateway_name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_latency: float
    success_rate: float
    routing_score: float
    last_updated: datetime


class GatewayStatsListResponse(BaseModel):
    gateways: list[GatewayStatsResponse]


class DashboardSummaryResponse(BaseModel):
    total_merchants: int
    total_payments: int
    total_successful_payments: int
    total_failed_payments: int
    total_fraud_events: int
    total_rejected_by_fraud: int
    total_volume_processed: float
    gateways: list[GatewayStatsResponse]
