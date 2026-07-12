"""
GatewayStats ORM model — tracks rolling performance stats per payment gateway,
used by the routing engine to select the best gateway.
"""
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class GatewayStats(Base):
    __tablename__ = "gateway_stats"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    gateway_name: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)

    total_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    successful_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    average_latency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # seconds
    success_rate: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)  # 0..1

    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<GatewayStats {self.gateway_name} success_rate={self.success_rate:.2f}>"
