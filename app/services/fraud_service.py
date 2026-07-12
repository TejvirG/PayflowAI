"""
Fraud detection service.

Rule-based scoring engine. Each triggered rule contributes points toward a
0-100 fraud score. A payment is rejected if the total score exceeds the
configured threshold (default: 70).

Rules:
  1. Amount greater than ₹100,000               -> +80 points
  2. More than 5 payments in the last 60 seconds -> +50 points
  3. More than 3 previously failed payments      -> +40 points

Score is capped at 100. A single strong signal (e.g. an unusually large
amount) can exceed the reject threshold (70) on its own, while weaker
signals typically require stacking with another rule to trigger rejection.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging_config import get_logger
from app.models.fraud import FraudEvent
from app.models.payment import Payment, PaymentStatus

logger = get_logger(__name__)

RULE_AMOUNT_POINTS = 80
RULE_VELOCITY_POINTS = 50
RULE_FAILED_PAYMENTS_POINTS = 40


def evaluate_fraud(db: Session, merchant_id: int, amount: float) -> tuple[float, list[str]]:
    """Run all fraud rules and return (score, reasons)."""
    score = 0.0
    reasons: list[str] = []

    # Rule 1: High amount
    if amount > settings.FRAUD_AMOUNT_THRESHOLD:
        score += RULE_AMOUNT_POINTS
        reasons.append(f"Amount {amount} exceeds threshold of {settings.FRAUD_AMOUNT_THRESHOLD}")

    # Rule 2: Velocity check — more than N payments in the last window
    window_start = datetime.now(timezone.utc) - timedelta(seconds=settings.FRAUD_VELOCITY_WINDOW_SECONDS)
    recent_count = (
        db.query(Payment)
        .filter(Payment.merchant_id == merchant_id, Payment.created_at >= window_start)
        .count()
    )
    if recent_count > settings.FRAUD_VELOCITY_MAX_PAYMENTS:
        score += RULE_VELOCITY_POINTS
        reasons.append(
            f"{recent_count} payments in the last {settings.FRAUD_VELOCITY_WINDOW_SECONDS}s "
            f"exceeds limit of {settings.FRAUD_VELOCITY_MAX_PAYMENTS}"
        )

    # Rule 3: Too many previously failed payments
    failed_count = (
        db.query(Payment)
        .filter(Payment.merchant_id == merchant_id, Payment.status == PaymentStatus.FAILED)
        .count()
    )
    if failed_count > settings.FRAUD_MAX_FAILED_PAYMENTS:
        score += RULE_FAILED_PAYMENTS_POINTS
        reasons.append(
            f"{failed_count} previously failed payments exceeds limit of {settings.FRAUD_MAX_FAILED_PAYMENTS}"
        )

    score = min(score, 100.0)
    return score, reasons


def record_fraud_event(db: Session, payment_id: int, merchant_id: int, score: float, reasons: list[str], is_rejected: bool) -> FraudEvent:
    event = FraudEvent(
        payment_id=payment_id,
        merchant_id=merchant_id,
        score=score,
        reason="; ".join(reasons) if reasons else "No fraud indicators detected",
        is_rejected=is_rejected,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    if is_rejected:
        logger.warning("Fraud event RECORDED (rejected): payment_id=%s score=%s", payment_id, score)
    else:
        logger.info("Fraud event recorded: payment_id=%s score=%s", payment_id, score)
    return event


def is_rejected(score: float) -> bool:
    return score > settings.FRAUD_REJECT_SCORE
