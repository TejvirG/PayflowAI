"""
API Key management API — JWT protected (merchant dashboard).

Merchants use these endpoints to create, list, revoke, and regenerate the
API keys used to authenticate against the Payment APIs (X-API-Key header).
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_merchant
from app.core.logging_config import get_logger
from app.models.user import User
from app.schemas.api_key import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyListResponse,
    ApiKeyResponse,
)
from app.services import api_key_service

logger = get_logger(__name__)

router = APIRouter(prefix="/api-keys", tags=["API Key Management (JWT)"])


@router.post(
    "/",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new API key",
    description=(
        "Generates a new, cryptographically secure API key for the authenticated merchant. "
        "The raw key is returned ONLY in this response — store it securely, it cannot be retrieved again."
    ),
    responses={201: {"description": "API key created"}, 401: {"description": "Not authenticated"}},
)
def create_key(
    payload: ApiKeyCreateRequest,
    merchant: User = Depends(require_merchant),
    db: Session = Depends(get_db),
):
    api_key, raw_key = api_key_service.create_api_key(db, merchant, payload.label)
    return ApiKeyCreatedResponse(
        id=api_key.id,
        api_key=raw_key,
        key_preview=api_key.key_preview,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
    )


@router.get(
    "/",
    response_model=ApiKeyListResponse,
    summary="List API keys",
    description="Lists all API keys owned by the authenticated merchant (masked, never shows raw keys).",
)
def list_keys(merchant: User = Depends(require_merchant), db: Session = Depends(get_db)):
    keys = api_key_service.list_api_keys(db, merchant)
    return ApiKeyListResponse(
        total=len(keys),
        api_keys=[ApiKeyResponse.model_validate(k) for k in keys],
    )


@router.delete(
    "/{key_id}",
    response_model=ApiKeyResponse,
    summary="Revoke an API key",
    description="Deactivates an API key. Any future payment requests using it will be rejected with 401.",
    responses={200: {"description": "Key revoked"}, 404: {"description": "Key not found"}},
)
def revoke_key(key_id: int, merchant: User = Depends(require_merchant), db: Session = Depends(get_db)):
    api_key = api_key_service.revoke_api_key(db, merchant, key_id)
    return ApiKeyResponse.model_validate(api_key)


@router.post(
    "/{key_id}/regenerate",
    response_model=ApiKeyCreatedResponse,
    summary="Regenerate an API key",
    description="Revokes the given key and issues a brand new one. The old key stops working immediately.",
    responses={200: {"description": "New key issued"}, 404: {"description": "Key not found"}},
)
def regenerate_key(key_id: int, merchant: User = Depends(require_merchant), db: Session = Depends(get_db)):
    new_key, raw_key = api_key_service.regenerate_api_key(db, merchant, key_id)
    return ApiKeyCreatedResponse(
        id=new_key.id,
        api_key=raw_key,
        key_preview=new_key.key_preview,
        is_active=new_key.is_active,
        created_at=new_key.created_at,
    )
