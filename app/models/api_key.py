"""
ApiKey ORM model — used for authenticating Payment APIs (X-API-Key header).
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    # SHA-256 hash of the raw key — used for O(1) lookup without storing plaintext.
    api_key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    # Safe-to-display preview, e.g. "pf_live_3d8a5c7f********f9c2"
    key_preview: Mapped[str] = mapped_column(String(64), nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    merchant = relationship("User", back_populates="api_keys")

    def __repr__(self) -> str:
        return f"<ApiKey id={self.id} merchant_id={self.merchant_id} active={self.is_active}>"
