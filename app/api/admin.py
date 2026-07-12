"""
Admin API — JWT protected, ADMIN role only.

Provides visibility into gateway performance, fraud events, and an overall
dashboard summary.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin
from app.core.logging_config import get_logger
from app.models.fraud import FraudEvent
from app.models.gateway import GatewayStats
from app.models.payment import Payment, PaymentStatus
from app.models.user import User, UserRole
from app.schemas.admin import DashboardSummaryResponse, GatewayStatsListResponse, GatewayStatsResponse
from app.schemas.fraud import FraudEventListResponse, FraudEventResponse
from app.services.routing_service import calculate_routing_score, ensure_gateway_stats_seeded

logger = get_logger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin (JWT)"])


def _gateway_stats_to_response(stats: GatewayStats) -> GatewayStatsResponse:
    return GatewayStatsResponse(
        id=stats.id,
        gateway_name=stats.gateway_name,
        total_requests=stats.total_requests,
        successful_requests=stats.successful_requests,
        failed_requests=stats.failed_requests,
        average_latency=stats.average_latency,
        success_rate=stats.success_rate,
        routing_score=calculate_routing_score(stats.success_rate, stats.average_latency),
        last_updated=stats.last_updated,
    )


@router.get(
    "/gateway-stats",
    response_model=GatewayStatsListResponse,
    summary="View gateway statistics",
    description="Returns performance statistics for every payment gateway, including live routing scores.",
    responses={200: {"description": "Stats returned"}, 403: {"description": "Admin privileges required"}},
)
def gateway_stats(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    ensure_gateway_stats_seeded(db)
    stats = db.query(GatewayStats).all()
    return GatewayStatsListResponse(gateways=[_gateway_stats_to_response(s) for s in stats])


@router.get(
    "/fraud-events",
    response_model=FraudEventListResponse,
    summary="View fraud events",
    description="Lists all recorded fraud detection events across all merchants, most recent first.",
)
def fraud_events(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(FraudEvent).order_by(FraudEvent.created_at.desc())
    total = query.count()
    events = query.offset(offset).limit(limit).all()
    return FraudEventListResponse(total=total, fraud_events=[FraudEventResponse.model_validate(e) for e in events])


@router.get(
    "/dashboard",
    response_model=DashboardSummaryResponse,
    summary="Admin dashboard summary",
    description="High-level platform metrics: merchant count, payment volume, fraud stats, and gateway health.",
)
def dashboard_summary(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    ensure_gateway_stats_seeded(db)

    total_merchants = db.query(User).filter(User.role == UserRole.MERCHANT).count()
    total_payments = db.query(Payment).count()
    total_successful = db.query(Payment).filter(Payment.status == PaymentStatus.SUCCESS).count()
    total_failed = db.query(Payment).filter(Payment.status == PaymentStatus.FAILED).count()
    total_fraud_events = db.query(FraudEvent).count()
    total_rejected = db.query(FraudEvent).filter(FraudEvent.is_rejected.is_(True)).count()

    volume_result = (
        db.query(Payment)
        .filter(Payment.status == PaymentStatus.SUCCESS)
        .with_entities(Payment.amount)
        .all()
    )
    total_volume = sum(row[0] for row in volume_result) if volume_result else 0.0

    gateways = db.query(GatewayStats).all()

    return DashboardSummaryResponse(
        total_merchants=total_merchants,
        total_payments=total_payments,
        total_successful_payments=total_successful,
        total_failed_payments=total_failed,
        total_fraud_events=total_fraud_events,
        total_rejected_by_fraud=total_rejected,
        total_volume_processed=total_volume,
        gateways=[_gateway_stats_to_response(s) for s in gateways],
    )
