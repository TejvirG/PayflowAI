"""
Health check endpoint — used by Docker healthchecks and uptime monitors.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Health check",
    description="Returns service status and verifies database connectivity.",
    responses={200: {"description": "Service is healthy"}},
)
def health_check(db: Session = Depends(get_db)):
    db_status = "up"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "down"

    return {
        "status": "ok",
        "service": "PayFlow AI",
        "database": db_status,
    }
