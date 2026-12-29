from datetime import date, datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.models import Contest, ContestIssue, DrawnNumber, PrizeTier, SyncRun
from app.schemas.contest import ContestRecord


def strip_nul(value):
    """Remove U+0000 (rejeitado pelo JSONB). Devolve (valor_limpo, houve_alteração)."""
    if isinstance(value, str):
        return (value.replace("\x00", ""), "\x00" in value)
    if isinstance(value, list):
        pairs = [strip_nul(v) for v in value]
        return [p[0] for p in pairs], any(p[1] for p in pairs)
    if isinstance(value, dict):
        pairs = {k: strip_nul(v) for k, v in value.items()}
        return {k: p[0] for k, p in pairs.items()}, any(p[1] for p in pairs.values())
    return value, False


def existing_numbers(session: Session) -> set[int]:
    return set(session.scalars(select(Contest.contest_number)))


def get_contest(session: Session, number: int) -> Contest | None:
    stmt = (
        select(Contest)
        .where(Contest.contest_number == number)
        .options(selectinload(Contest.numbers), selectinload(Contest.prize_tiers))
    )
    return session.scalars(stmt).first()


def latest_contest(session: Session) -> Contest | None:
    stmt = (
        select(Contest)
        .order_by(Contest.contest_number.desc())
        .limit(1)
        .options(selectinload(Contest.numbers), selectinload(Contest.prize_tiers))
    )
    return session.scalars(stmt).first()


def list_contests(
    session: Session, *, limit: int, offset: int, number: int | None = None,
    contest: int | None = None, date_from: date | None = None, date_to: date | None = None,
    accumulated: bool | None = None, ascending: bool = False,
):
    stmt = select(Contest).options(selectinload(Contest.numbers), selectinload(Contest.prize_tiers))
    count_stmt = select(func.count(Contest.id))
    if number is not None:
        sub = select(DrawnNumber.contest_id).where(DrawnNumber.number == number)
        stmt = stmt.where(Contest.id.in_(sub))
        count_stmt = count_stmt.where(Contest.id.in_(sub))
    conds = []
    if contest is not None:
        conds.append(Contest.contest_number == contest)
    if date_from is not None:
        conds.append(Contest.draw_date >= date_from)
    if date_to is not None:
        conds.append(Contest.draw_date <= date_to)
    if accumulated is not None:
        conds.append(Contest.accumulated == accumulated)
    for c in conds:
        stmt, count_stmt = stmt.where(c), count_stmt.where(c)
    order = Contest.contest_number.asc() if ascending else Contest.contest_number.desc()
    stmt = stmt.order_by(order).limit(limit).offset(offset)
    return session.scalars(stmt).all(), session.scalar(count_stmt)


def insert_contest(session: Session, record: ContestRecord, raw: dict) -> Contest:
    contest = Contest(
        contest_number=record.contest_number,
        draw_date=record.draw_date,
        accumulated=record.accumulated,
        raw_response=raw,
        numbers=[DrawnNumber(number=n) for n in record.numbers],
        prize_tiers=[
            PrizeTier(tier=t.tier, winners=t.winners, prize_amount=t.prize_amount)
            for t in record.prize_tiers
        ],
    )
    session.add(contest)
    return contest


def add_issue(
    session: Session, *, contest_number: int, severity: str, code: str, message: str,
    raw: dict | None, sync_run_id: int | None,
) -> bool:
    """Registra a inconsistência, sem duplicar uma já aberta com o mesmo código."""
    open_same = session.scalars(
        select(ContestIssue.id).where(
            ContestIssue.contest_number == contest_number,
            ContestIssue.code == code,
            ContestIssue.resolved_at.is_(None),
        )
    ).first()
    if open_same:
        return False
    session.add(ContestIssue(
        contest_number=contest_number, severity=severity, code=code, message=message,
        raw_response=raw, sync_run_id=sync_run_id,
    ))
    return True


def resolve_issues(session: Session, contest_number: int, codes: tuple[str, ...]) -> None:
    session.execute(
        update(ContestIssue)
        .where(
            ContestIssue.contest_number == contest_number,
            ContestIssue.code.in_(codes),
            ContestIssue.resolved_at.is_(None),
        )
        .values(resolved_at=datetime.now(timezone.utc))
    )


def open_issues(session: Session) -> list[ContestIssue]:
    stmt = select(ContestIssue).where(ContestIssue.resolved_at.is_(None)).order_by(
        ContestIssue.contest_number, ContestIssue.id
    )
    return list(session.scalars(stmt))


def running_sync(session: Session) -> SyncRun | None:
    return session.scalars(select(SyncRun).where(SyncRun.status == "running")).first()


def last_sync(session: Session) -> SyncRun | None:
    return session.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(1)).first()
