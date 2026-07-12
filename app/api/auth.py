"""
Authentication API — merchant registration, login, refresh, and profile.

These endpoints issue and consume JWT tokens and are used for DASHBOARD
access (not for Payment APIs, which use X-API-Key).
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.logging_config import get_logger
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    MerchantRegisterRequest,
    RefreshRequest,
    RegisterResponse,
    TokenResponse,
    UserProfileResponse,
)
from app.services import api_key_service, auth_service

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication (JWT)"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new merchant",
    description=(
        "Creates a new merchant account, hashes the password with bcrypt, "
        "automatically provisions a live API key for Payment APIs, and "
        "returns JWT access & refresh tokens for dashboard access."
    ),
    responses={
        201: {"description": "Merchant registered successfully"},
        409: {"description": "Email already registered"},
    },
)
def register(payload: MerchantRegisterRequest, db: Session = Depends(get_db)):
    logger.info("Register request received for email=%s", payload.email)
    user = auth_service.register_merchant(db, payload.email, payload.password, payload.business_name)
    access_token, refresh_token = auth_service.issue_tokens(user)
    _, raw_api_key = api_key_service.create_api_key(db, user, label="Default key")

    return RegisterResponse(
        user=UserProfileResponse.model_validate(user),
        tokens=TokenResponse(access_token=access_token, refresh_token=refresh_token),
        api_key=raw_api_key,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login (merchant or admin)",
    description="Authenticates a user with email & password and returns JWT access & refresh tokens.",
    responses={
        200: {"description": "Login successful"},
        401: {"description": "Incorrect email or password"},
    },
)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, payload.email, payload.password)
    access_token, refresh_token = auth_service.issue_tokens(user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchanges a valid refresh token for a new short-lived access token.",
    responses={
        200: {"description": "New access token issued"},
        401: {"description": "Invalid or expired refresh token"},
    },
)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    new_access_token = auth_service.refresh_access_token(db, payload.refresh_token)
    return TokenResponse(access_token=new_access_token, refresh_token=payload.refresh_token)


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get current merchant/admin profile",
    description="Returns the profile of the currently authenticated user (JWT protected).",
    responses={200: {"description": "Profile returned"}, 401: {"description": "Not authenticated"}},
)
def get_profile(current_user: User = Depends(get_current_user)):
    return UserProfileResponse.model_validate(current_user)
