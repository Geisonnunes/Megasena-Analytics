from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, SmallInteger, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.types import JsonType


class Contest(Base):
    __tablename__ = "contests"
    __table_args__ = (CheckConstraint("contest_number > 0", name="ck_contests_number_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    draw_date: Mapped[date] = mapped_column(Date, index=True)
    accumulated: Mapped[bool] = mapped_column(Boolean)
    raw_response: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    numbers: Mapped[list["DrawnNumber"]] = relationship(
        back_populates="contest", cascade="all, delete-orphan", order_by="DrawnNumber.number"
    )
    prize_tiers: Mapped[list["PrizeTier"]] = relationship(
        back_populates="contest", cascade="all, delete-orphan", order_by="PrizeTier.tier"
    )


class DrawnNumber(Base):
    __tablename__ = "drawn_numbers"
    __table_args__ = (
        UniqueConstraint("contest_id", "number", name="uq_drawn_numbers_contest_number"),
        CheckConstraint("number BETWEEN 1 AND 60", name="ck_drawn_numbers_range"),
        Index("ix_drawn_numbers_number", "number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(ForeignKey("contests.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(SmallInteger)

    contest: Mapped[Contest] = relationship(back_populates="numbers")


class PrizeTier(Base):
    __tablename__ = "prize_tiers"
    __table_args__ = (
        UniqueConstraint("contest_id", "tier", name="uq_prize_tiers_contest_tier"),
        CheckConstraint("winners >= 0", name="ck_prize_tiers_winners"),
        CheckConstraint("prize_amount >= 0", name="ck_prize_tiers_amount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(ForeignKey("contests.id", ondelete="CASCADE"), index=True)
    tier: Mapped[int] = mapped_column(SmallInteger)  # 1=sena, 2=quina, 3=quadra
    winners: Mapped[int] = mapped_column(Integer)
    prize_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))

    contest: Mapped[Contest] = relationship(back_populates="prize_tiers")


class SyncRun(Base):
    """Registro de cada execução de sincronização (última sincronização = maior id)."""

    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))  # running | success | partial | failed
    remote_latest: Mapped[int | None] = mapped_column(Integer)
    attempted: Mapped[int] = mapped_column(Integer, default=0)
    inserted: Mapped[int] = mapped_column(Integer, default=0)
    rejected: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text)


class ContestIssue(Base):
    """Inconsistência detectada em um concurso (nunca descartada em silêncio)."""

    __tablename__ = "contest_issues"
    __table_args__ = (Index("ix_contest_issues_open", "contest_number", "code", "resolved_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_number: Mapped[int] = mapped_column(Integer, index=True)
    severity: Mapped[str] = mapped_column(String(8))  # error | warning
    code: Mapped[str] = mapped_column(String(48))
    message: Mapped[str] = mapped_column(Text)
    raw_response: Mapped[dict | None] = mapped_column(JsonType)
    sync_run_id: Mapped[int | None] = mapped_column(ForeignKey("sync_runs.id", ondelete="SET NULL"))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
