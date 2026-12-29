from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class PrizeTierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    tier: int
    winners: int
    prize_amount: Decimal


class ContestOut(BaseModel):
    contest_number: int
    draw_date: date
    numbers: list[int]
    accumulated: bool
    prize_tiers: list[PrizeTierOut]

    @classmethod
    def from_orm_contest(cls, c) -> "ContestOut":
        return cls(
            contest_number=c.contest_number, draw_date=c.draw_date, accumulated=c.accumulated,
            numbers=[n.number for n in c.numbers],
            prize_tiers=[PrizeTierOut.model_validate(t) for t in c.prize_tiers],
        )


class ContestPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ContestOut]


class SyncHealthOut(BaseModel):
    """Estado agregado da base: última execução, defasagem em relação à fonte e inconsistências."""

    last_run: "SyncRunOut | None"
    total_contests: int
    latest_contest: int | None
    remote_latest: int | None
    behind_remote: bool
    open_errors: int
    open_warnings: int


class SyncRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    remote_latest: int | None
    attempted: int
    inserted: int
    rejected: int
    message: str | None


SyncHealthOut.model_rebuild()
