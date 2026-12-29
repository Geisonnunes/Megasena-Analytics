from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.types import JsonType


class PoolSession(Base):
    __tablename__ = "pool_sessions"
    __table_args__ = (
        CheckConstraint("total_budget > 0", name="ck_pool_sessions_budget"),
        CheckConstraint("participant_count > 0", name="ck_pool_sessions_participants"),
        CheckConstraint("ticket_price > 0", name="ck_pool_sessions_ticket_price"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    participant_count: Mapped[int] = mapped_column(Integer)
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    strategy: Mapped[dict] = mapped_column(JsonType)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PoolParticipant(Base):
    __tablename__ = "pool_participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    pool_id: Mapped[int] = mapped_column(ForeignKey("pool_sessions.id", ondelete="CASCADE"), index=True)
    participant_name: Mapped[str] = mapped_column(String(120))
    contribution: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    share_percentage: Mapped[Decimal] = mapped_column(Numeric(7, 4))


class PoolGame(Base):
    __tablename__ = "pool_games"
    __table_args__ = (UniqueConstraint("pool_id", "game_number", name="uq_pool_games_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pool_id: Mapped[int] = mapped_column(ForeignKey("pool_sessions.id", ondelete="CASCADE"), index=True)
    game_number: Mapped[int] = mapped_column(Integer)
    game_type: Mapped[str] = mapped_column(String(32))
    total_cost: Mapped[Decimal] = mapped_column(Numeric(8, 2))


class PoolGameNumber(Base):
    __tablename__ = "pool_game_numbers"
    __table_args__ = (
        UniqueConstraint("game_id", "number", name="uq_pool_game_numbers"),
        CheckConstraint("number BETWEEN 1 AND 60", name="ck_pool_game_numbers_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("pool_games.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(SmallInteger)
