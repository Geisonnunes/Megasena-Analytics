from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.types import JsonType


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy: Mapped[str] = mapped_column(String(64))  # chaves das estratégias, separadas por vírgula
    historical_start: Mapped[date] = mapped_column(Date)
    historical_end: Mapped[date] = mapped_column(Date)
    parameters: Mapped[dict] = mapped_column(JsonType)
    metrics: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    name: Mapped[str] = mapped_column(String(120), server_default="Simulação")
    status: Mapped[str] = mapped_column(String(16), server_default="done")  # running | done | failed
    progress: Mapped[float] = mapped_column(Float, server_default="1")
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    message: Mapped[str | None] = mapped_column(Text)
