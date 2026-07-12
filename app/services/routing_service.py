"""
Smart routing engine.

Selects the best payment gateway based on a weighted score of recent
performance stats:

    score = 0.7 * success_rate - 0.3 * normalized_average_latency

The gateway with the highest score is selected. Logic is isolated in this
module so the scoring strategy can be swapped out later (e.g. ML-based
routing) without touching the payment service.
"""
from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.gateways import GATEWAY_REGISTRY
from app.models.gateway import GatewayStats

logger = get_logger(__name__)

# Used to normalize latency (seconds) into a roughly 0..1 range for scoring.
LATENCY_NORMALIZATION_FACTOR = 1.0


def ensure_gateway_stats_seeded(db: Session) -> None:
    """Create a GatewayStats row for every registered gateway if missing."""
    for name in GATEWAY_REGISTRY:
        existing = db.query(GatewayStats).filter(GatewayStats.gateway_name == name).first()
        if existing is None:
            db.add(GatewayStats(gateway_name=name, total_requests=0, successful_requests=0,
                                 failed_requests=0, average_latency=0.0, success_rate=1.0))
    db.commit()


def calculate_routing_score(success_rate: float, average_latency: float) -> float:
    normalized_latency = min(average_latency / LATENCY_NORMALIZATION_FACTOR, 1.0)
    return (0.7 * success_rate) - (0.3 * normalized_latency)


def select_best_gateway(db: Session) -> GatewayStats:
    """Pick the gateway with the highest routing score."""
    ensure_gateway_stats_seeded(db)
    all_stats = db.query(GatewayStats).all()

    best_stats = None
    best_score = float("-inf")
    for stats in all_stats:
        score = calculate_routing_score(stats.success_rate, stats.average_latency)
        logger.debug("Gateway %s routing score=%.4f", stats.gateway_name, score)
        if score > best_score:
            best_score = score
            best_stats = stats

    logger.info("Routing engine selected gateway=%s score=%.4f", best_stats.gateway_name, best_score)
    return best_stats


def update_gateway_stats(db: Session, gateway_name: str, success: bool, latency: float) -> GatewayStats:
    """Update rolling stats for a gateway after a payment attempt."""
    stats = db.query(GatewayStats).filter(GatewayStats.gateway_name == gateway_name).first()
    if stats is None:
        stats = GatewayStats(gateway_name=gateway_name)
        db.add(stats)
        db.flush()

    stats.total_requests += 1
    if success:
        stats.successful_requests += 1
    else:
        stats.failed_requests += 1

    # Rolling average latency
    stats.average_latency = (
        (stats.average_latency * (stats.total_requests - 1)) + latency
    ) / stats.total_requests

    stats.success_rate = stats.successful_requests / stats.total_requests

    db.add(stats)
    db.commit()
    db.refresh(stats)
    return stats
