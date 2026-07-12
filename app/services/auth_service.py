"""
Auth service — merchant registration, login, and token refresh logic.
"""
from sqlalchemy.orm import Session

from app.core.exceptions import CredentialsException, DuplicateResourceException
from app.core.logging_config import get_logger
from app.core.security import (
    JWTError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole

logger = get_logger(__name__)


def register_merchant(db: Session, email: str, password: str, business_name: str) -> User:
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        logger.warning("Registration attempted with existing email=%s", email)
        raise DuplicateResourceException("An account with this email already exists")

    user = User(
        email=email,
        hashed_password=hash_password(password),
        business_name=business_name,
        role=UserRole.MERCHANT,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("New merchant registered: id=%s email=%s", user.id, user.email)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(password, user.hashed_password):
        logger.warning("Failed login attempt for email=%s", email)
        raise CredentialsException("Incorrect email or password")
    if not user.is_active:
        raise CredentialsException("Account is inactive")
    logger.info("User authenticated: id=%s email=%s", user.id, user.email)
    return user


def issue_tokens(user: User) -> tuple[str, str]:
    access_token = create_access_token(subject=str(user.id), role=user.role.value)
    refresh_token = create_refresh_token(subject=str(user.id), role=user.role.value)
    return access_token, refresh_token


def refresh_access_token(db: Session, refresh_token: str) -> str:
    try:
        payload = decode_token(refresh_token)
    except JWTError:
        raise CredentialsException("Invalid or expired refresh token")

    if payload.get("type") != "refresh":
        raise CredentialsException("Invalid token type — refresh token required")

    user_id = payload.get("sub")
    user = db.get(User, int(user_id)) if user_id else None
    if user is None or not user.is_active:
        raise CredentialsException("User not found or inactive")

    return create_access_token(subject=str(user.id), role=user.role.value)
