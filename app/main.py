"""
PayFlow AI — Intelligent Payment Routing & Fraud Detection Backend.

FastAPI application entrypoint. Wires together routers, middleware,
exception handlers, and startup/shutdown events.
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, api_keys, auth, health, payments
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import AppException, app_exception_handler, unhandled_exception_handler
from app.core.logging_config import configure_logging, get_logger
from app.services.routing_service import ensure_gateway_stats_seeded

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Starting %s (%s environment)", settings.APP_NAME, settings.APP_ENV)
    db = SessionLocal()
    try:
        ensure_gateway_stats_seeded(db)
        logger.info("Gateway stats seeded successfully")
    except Exception as exc:  # pragma: no cover
        logger.error("Failed to seed gateway stats on startup: %s", exc)
    finally:
        db.close()

    yield

    # --- Shutdown ---
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "PayFlow AI is an intelligent payment backend that authenticates merchants, "
        "routes payments through the best-performing gateway, detects fraud in real "
        "time, and exposes admin analytics — all documented below via Swagger."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
origins = ["*"] if settings.CORS_ORIGINS == "*" else settings.CORS_ORIGINS.split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request logging middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    logger.info("Incoming request: %s %s", request.method, request.url.path)
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000
    logger.info(
        "Completed request: %s %s -> %s (%.2fms)",
        request.method, request.url.path, response.status_code, duration_ms,
    )
    return response


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(health.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(api_keys.router, prefix=settings.API_V1_PREFIX)
app.include_router(payments.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Health"], summary="Root", description="Basic service info.")
def root():
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
    }
