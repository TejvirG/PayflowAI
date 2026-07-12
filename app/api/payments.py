"""
Payments API — protected by X-API-Key header (NOT JWT).

Flow: Fraud Detection -> Routing Engine -> Gateway -> Database -> Response
"""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_merchant_from_api_key
from app.core.logging_config import get_logger
from app.models.user import User
from app.schemas.payment import (
    PaymentActionResponse,
    PaymentCreateRequest,
    PaymentListResponse,
    PaymentResponse,
)
from app.services import payment_service

logger = get_logger(__name__)

router = APIRouter(prefix="/payments", tags=["Payments (API Key)"])


@router.post(
    "/",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a payment",
    description=(
        "Creates and processes a payment. The request flows through fraud detection, "
        "the smart routing engine, and a simulated payment gateway.\n\n"
        "**Authentication:** requires `X-API-Key` header."
    ),
    responses={
        201: {"description": "Payment processed (may be SUCCESS or FAILED depending on gateway outcome)"},
        401: {"description": "Missing or invalid API key"},
        403: {"description": "Payment rejected due to suspected fraud"},
    },
)
async def create_payment(
    payload: PaymentCreateRequest,
    merchant: User = Depends(get_merchant_from_api_key),
    db: Session = Depends(get_db),
):
    payment = await payment_service.create_payment(
        db, merchant, payload.amount, payload.currency, payload.description
    )
    return PaymentResponse.model_validate(payment)


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    summary="Get payment status",
    description="Fetches the current status and details of a single payment by ID.",
    responses={200: {"description": "Payment found"}, 404: {"description": "Payment not found"}},
)
def get_payment(payment_id: int, merchant: User = Depends(get_merchant_from_api_key), db: Session = Depends(get_db)):
    payment = payment_service.get_payment(db, merchant, payment_id)
    return PaymentResponse.model_validate(payment)


@router.get(
    "/",
    response_model=PaymentListResponse,
    summary="List payments",
    description="Lists all payments created by the authenticated merchant, most recent first.",
)
def list_payments(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    merchant: User = Depends(get_merchant_from_api_key),
    db: Session = Depends(get_db),
):
    total, payments = payment_service.list_payments(db, merchant, limit, offset)
    return PaymentListResponse(total=total, payments=[PaymentResponse.model_validate(p) for p in payments])


@router.post(
    "/{payment_id}/cancel",
    response_model=PaymentActionResponse,
    summary="Cancel a payment",
    description="Cancels a payment that is still in PENDING status.",
    responses={200: {"description": "Payment cancelled"}, 403: {"description": "Payment cannot be cancelled"}},
)
def cancel_payment(payment_id: int, merchant: User = Depends(get_merchant_from_api_key), db: Session = Depends(get_db)):
    payment = payment_service.cancel_payment(db, merchant, payment_id)
    return PaymentActionResponse(message="Payment cancelled successfully", payment=PaymentResponse.model_validate(payment))


@router.post(
    "/{payment_id}/refund",
    response_model=PaymentActionResponse,
    summary="Refund a payment",
    description="Refunds a payment that is currently in SUCCESS status.",
    responses={200: {"description": "Payment refunded"}, 403: {"description": "Payment cannot be refunded"}},
)
def refund_payment(payment_id: int, merchant: User = Depends(get_merchant_from_api_key), db: Session = Depends(get_db)):
    payment = payment_service.refund_payment(db, merchant, payment_id)
    return PaymentActionResponse(message="Payment refunded successfully", payment=PaymentResponse.model_validate(payment))
