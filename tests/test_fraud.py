"""
Tests for the rule-based fraud detection engine.
"""
from app.services import fraud_service


def test_no_fraud_for_normal_payment(db_session):
    score, reasons = fraud_service.evaluate_fraud(db_session, merchant_id=1, amount=500)
    assert score == 0
    assert reasons == []
    assert not fraud_service.is_rejected(score)


def test_high_amount_triggers_fraud_rule(db_session):
    score, reasons = fraud_service.evaluate_fraud(db_session, merchant_id=1, amount=150000)
    assert score == 80
    assert any("exceeds threshold" in r for r in reasons)
    assert fraud_service.is_rejected(score)


def test_is_rejected_boundary():
    assert fraud_service.is_rejected(71) is True
    assert fraud_service.is_rejected(70) is False
    assert fraud_service.is_rejected(0) is False


def test_record_fraud_event_persists(db_session):
    from app.models.payment import Payment, PaymentStatus

    payment = Payment(merchant_id=1, amount=150000, currency="INR", status=PaymentStatus.PENDING)
    db_session.add(payment)
    db_session.commit()
    db_session.refresh(payment)

    event = fraud_service.record_fraud_event(
        db_session, payment.id, merchant_id=1, score=80, reasons=["Amount too high"], is_rejected=True
    )
    assert event.id is not None
    assert event.is_rejected is True
    assert event.score == 80
