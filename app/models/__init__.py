"""
Import all models here so Alembic's autogenerate and Base.metadata
can discover every table.
"""
from app.models.api_key import ApiKey  # noqa: F401
from app.models.fraud import FraudEvent  # noqa: F401
from app.models.gateway import GatewayStats  # noqa: F401
from app.models.payment import Payment, PaymentStatus  # noqa: F401
from app.models.user import User, UserRole  # noqa: F401

__all__ = [
    "User",
    "UserRole",
    "ApiKey",
    "Payment",
    "PaymentStatus",
    "FraudEvent",
    "GatewayStats",
]
