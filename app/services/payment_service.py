"""
Payment service — orchestrates the full payment flow:

    Merchant -> Fraud Detection -> Routing Engine -> Gateway -> Database
"""
from sqlalchemy.orm import Session

from app.core.exceptions import FraudDetectedException, NotFoundException, PermissionDeniedException
from app.core.logging_config import get_logger
from app.gateways import GATEWAY_REGISTRY
from app.models.payment import Payment, PaymentStatus
from app.models.user import User
from app.services import fraud_service, routing_service

logger = get_logger(__name__)


async def create_payment(db: Session, merchant: User, amount: float, currency: str, description: str | None) -> Payment:
    logger.info("Creating payment for merchant_id=%s amount=%s", merchant.id, amount)

    # Step 1: create a PENDING payment row up front so velocity/failure rules see it
    payment = Payment(
        merchant_id=merchant.id,
        amount=amount,
        currency=currency,
        description=description,
        status=PaymentStatus.PENDING,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    # Step 2: Fraud detection
    score, reasons = fraud_service.evaluate_fraud(db, merchant.id, amount)
    payment.fraud_score = score

    if fraud_service.is_rejected(score):
        payment.status = PaymentStatus.REJECTED
        db.add(payment)
        db.commit()
        db.refresh(payment)
        fraud_service.record_fraud_event(db, payment.id, merchant.id, score, reasons, is_rejected=True)
        logger.warning("Payment REJECTED by fraud engine: payment_id=%s score=%s", payment.id, score)
        raise FraudDetectedException(
            message=f"Payment rejected due to suspected fraud (score={score})", fraud_score=score
        )

    if score > 0:
        fraud_service.record_fraud_event(db, payment.id, merchant.id, score, reasons, is_rejected=False)

    # Step 3: Routing engine picks the best gateway
    best_stats = routing_service.select_best_gateway(db)
    gateway = GATEWAY_REGISTRY[best_stats.gateway_name]

    # Step 4: Call the gateway
    result = await gateway.process_payment(amount)

    # Step 5: Update gateway stats based on outcome
    routing_service.update_gateway_stats(db, gateway.name, result.success, result.latency)

    # Step 6: Persist final payment state
    payment.gateway_used = gateway.name
    payment.gateway_transaction_id = result.transaction_id
    payment.status = PaymentStatus.SUCCESS if result.success else PaymentStatus.FAILED
    db.add(payment)
    db.commit()
    db.refresh(payment)

    logger.info(
        "Payment %s: id=%s gateway=%s txn_id=%s",
        payment.status.value, payment.id, gateway.name, result.transaction_id,
    )
    return payment


def _get_owned_payment(db: Session, merchant: User, payment_id: int) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise NotFoundException("Payment not found")
    if payment.merchant_id != merchant.id:
        raise PermissionDeniedException("You do not own this payment")
    return payment


def get_payment(db: Session, merchant: User, payment_id: int) -> Payment:
    return _get_owned_payment(db, merchant, payment_id)


def list_payments(db: Session, merchant: User, limit: int = 50, offset: int = 0) -> tuple[int, list[Payment]]:
    query = db.query(Payment).filter(Payment.merchant_id == merchant.id).order_by(Payment.created_at.desc())
    total = query.count()
    payments = query.offset(offset).limit(limit).all()
    return total, payments


def cancel_payment(db: Session, merchant: User, payment_id: int) -> Payment:
    payment = _get_owned_payment(db, merchant, payment_id)
    if payment.status != PaymentStatus.PENDING:
        raise PermissionDeniedException(f"Cannot cancel a payment in status={payment.status.value}")
    payment.status = PaymentStatus.CANCELLED
    db.add(payment)
    db.commit()
    db.refresh(payment)
    logger.info("Payment cancelled: payment_id=%s merchant_id=%s", payment.id, merchant.id)
    return payment


def refund_payment(db: Session, merchant: User, payment_id: int) -> Payment:
    payment = _get_owned_payment(db, merchant, payment_id)
    if payment.status != PaymentStatus.SUCCESS:
        raise PermissionDeniedException("Only successful payments can be refunded")
    payment.status = PaymentStatus.REFUNDED
    db.add(payment)
    db.commit()
    db.refresh(payment)
    logger.info("Payment refunded: payment_id=%s merchant_id=%s", payment.id, merchant.id)
    return payment
