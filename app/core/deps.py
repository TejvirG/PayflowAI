"""
FastAPI dependency-injection helpers.

Two independent authentication mechanisms are provided:

1. JWT (Bearer token) — used for dashboard / admin endpoints.
   -> get_current_user / require_admin

2. API Key (X-API-Key header) — used for Payment APIs.
   -> get_merchant_from_api_key
"""
from datetime import datetime, timezone

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import CredentialsException, InvalidApiKeyException, PermissionDeniedException
from app.core.logging_config import get_logger
from app.core.security import JWTError, decode_token, hash_api_key
from app.models.api_key import ApiKey
from app.models.user import User, UserRole

logger = get_logger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate JWT access token and return the associated User (dashboard auth)."""
    if credentials is None:
        logger.warning("Missing Authorization header on protected route")
        raise CredentialsException("Missing bearer token")

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except JWTError:
        logger.warning("Invalid or expired JWT presented")
        raise CredentialsException("Invalid or expired token")

    if payload.get("type") != "access":
        raise CredentialsException("Invalid token type — access token required")

    user_id = payload.get("sub")
    if user_id is None:
        raise CredentialsException("Token payload missing subject")

    user = db.get(User, int(user_id))
    if user is None or not user.is_active:
        raise CredentialsException("User not found or inactive")

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Restrict an endpoint to ADMIN role users only."""
    if current_user.role != UserRole.ADMIN:
        logger.warning("Merchant %s attempted to access an admin-only route", current_user.email)
        raise PermissionDeniedException("Admin privileges required")
    return current_user


def require_merchant(current_user: User = Depends(get_current_user)) -> User:
    """Restrict an endpoint to MERCHANT role users only."""
    if current_user.role != UserRole.MERCHANT:
        raise PermissionDeniedException("Merchant privileges required")
    return current_user


def get_merchant_from_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> User:
    """
    Validate the X-API-Key header used by Payment APIs, identify the merchant,
    and update the key's last_used_at timestamp.
    """
    if not x_api_key:
        logger.warning("Payment API called without X-API-Key header")
        raise InvalidApiKeyException("X-API-Key header is required")

    key_hash = hash_api_key(x_api_key)
    api_key_row = db.query(ApiKey).filter(ApiKey.api_key_hash == key_hash).first()

    if api_key_row is None or not api_key_row.is_active:
        logger.warning("Invalid or revoked API key attempted")
        raise InvalidApiKeyException("Invalid, inactive, or revoked API key")

    merchant = db.get(User, api_key_row.merchant_id)
    if merchant is None or not merchant.is_active:
        raise InvalidApiKeyException("Merchant account not found or inactive")

    api_key_row.last_used_at = datetime.now(timezone.utc)
    db.add(api_key_row)
    db.commit()

    logger.info("API key authenticated for merchant_id=%s", merchant.id)
    return merchant
