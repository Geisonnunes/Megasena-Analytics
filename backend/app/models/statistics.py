from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Float, Integer, SmallInteger, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.types import JsonType


class NumberStatistic(Base):
    __tablename__ = "number_statistics"
    __table_args__ = (CheckConstraint("number BETWEEN 1 AND 60", name="ck_number_statistics_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(SmallInteger, unique=True)
    total_occurrences: Mapped[int] = mapped_column(Integer)
    frequency_percentage: Mapped[float] = mapped_column(Float)
    current_delay: Mapped[int] = mapped_column(Integer)
    last_occurrence: Mapped[int | None] = mapped_column(Integer)  # número do concurso
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NumberPair(Base):
    __tablename__ = "number_pairs"
    __table_args__ = (
        UniqueConstraint("number_a", "number_b", name="uq_number_pairs"),
        CheckConstraint("number_a < number_b", name="ck_number_pairs_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    number_a: Mapped[int] = mapped_column(SmallInteger)
    number_b: Mapped[int] = mapped_column(SmallInteger)
    occurrence_count: Mapped[int] = mapped_column(Integer)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NumberTriple(Base):
    __tablename__ = "number_triples"
    __table_args__ = (
        UniqueConstraint("number_a", "number_b", "number_c", name="uq_number_triples"),
        CheckConstraint("number_a < number_b AND number_b < number_c", name="ck_number_triples_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    number_a: Mapped[int] = mapped_column(SmallInteger)
    number_b: Mapped[int] = mapped_column(SmallInteger)
    number_c: Mapped[int] = mapped_column(SmallInteger)
    occurrence_count: Mapped[int] = mapped_column(Integer)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_type: Mapped[str] = mapped_column(String(64))
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    parameters: Mapped[dict] = mapped_column(JsonType)
    results: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
