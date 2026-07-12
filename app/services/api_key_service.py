"""
API Key service — create, list, revoke, and regenerate merchant API keys.
"""
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundException, PermissionDeniedException
from app.core.logging_config import get_logger
from app.core.security import generate_api_key, hash_api_key, mask_api_key
from app.models.api_key import ApiKey
from app.models.user import User

logger = get_logger(__name__)


def create_api_key(db: Session, merchant: User, label: str | None = None) -> tuple[ApiKey, str]:
    raw_key = generate_api_key()
    api_key = ApiKey(
        merchant_id=merchant.id,
        api_key_hash=hash_api_key(raw_key),
        key_preview=mask_api_key(raw_key),
        is_active=True,
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    logger.info("API key created for merchant_id=%s key_id=%s", merchant.id, api_key.id)
    return api_key, raw_key


def list_api_keys(db: Session, merchant: User) -> list[ApiKey]:
    return (
        db.query(ApiKey)
        .filter(ApiKey.merchant_id == merchant.id)
        .order_by(ApiKey.created_at.desc())
        .all()
    )


def _get_owned_key(db: Session, merchant: User, key_id: int) -> ApiKey:
    api_key = db.get(ApiKey, key_id)
    if api_key is None:
        raise NotFoundException("API key not found")
    if api_key.merchant_id != merchant.id:
        raise PermissionDeniedException("You do not own this API key")
    return api_key


def revoke_api_key(db: Session, merchant: User, key_id: int) -> ApiKey:
    api_key = _get_owned_key(db, merchant, key_id)
    api_key.is_active = False
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    logger.info("API key revoked: key_id=%s merchant_id=%s", key_id, merchant.id)
    return api_key


def regenerate_api_key(db: Session, merchant: User, key_id: int) -> tuple[ApiKey, str]:
    old_key = _get_owned_key(db, merchant, key_id)
    old_key.is_active = False
    db.add(old_key)

    new_key, raw_key = create_api_key(db, merchant, label=None)
    logger.info("API key regenerated: old_key_id=%s new_key_id=%s merchant_id=%s", key_id, new_key.id, merchant.id)
    return new_key, raw_key
