"""Auditoria independente do que está gravado no banco (não confia no caminho de importação)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Contest, ContestIssue, DrawnNumber, PrizeTier
from app.repositories import contests as repo


def audit(session: Session) -> dict:
    total = session.scalar(select(func.count(Contest.id))) or 0
    min_n, max_n = session.execute(
        select(func.min(Contest.contest_number), func.max(Contest.contest_number))
    ).one()
    numbers = set(session.scalars(select(Contest.contest_number)))
    gaps = sorted(set(range(1, (max_n or 0) + 1)) - numbers)

    per_contest = (
        select(DrawnNumber.contest_id, func.count().label("c"), func.count(func.distinct(DrawnNumber.number)).label("d"),
               func.min(DrawnNumber.number).label("lo"), func.max(DrawnNumber.number).label("hi"))
        .group_by(DrawnNumber.contest_id)
        .subquery()
    )
    wrong_count = session.scalars(
        select(Contest.contest_number)
        .outerjoin(per_contest, per_contest.c.contest_id == Contest.id)
        .where((per_contest.c.c.is_(None)) | (per_contest.c.c != 6) | (per_contest.c.d != 6))
        .order_by(Contest.contest_number)
    ).all()
    out_of_range = session.scalar(
        select(func.count(DrawnNumber.id)).where((DrawnNumber.number < 1) | (DrawnNumber.number > 60))
    )
    # datas devem ser estritamente crescentes com o número do concurso
    rows = session.execute(select(Contest.contest_number, Contest.draw_date).order_by(Contest.contest_number)).all()
    date_disorder = [b[0] for a, b in zip(rows, rows[1:]) if b[1] < a[1]]
    same_numbers = session.execute(
        select(func.count()).select_from(
            select(Contest.draw_date).group_by(Contest.draw_date).having(func.count() > 1).subquery()
        )
    ).scalar()
    no_prizes = session.scalars(
        select(Contest.contest_number)
        .outerjoin(PrizeTier, PrizeTier.contest_id == Contest.id)
        .group_by(Contest.contest_number)
        .having(func.count(PrizeTier.id) == 0)
    ).all()
    open_errors = session.scalar(
        select(func.count(ContestIssue.id)).where(ContestIssue.resolved_at.is_(None), ContestIssue.severity == "error")
    )
    open_warnings = session.scalar(
        select(func.count(ContestIssue.id)).where(ContestIssue.resolved_at.is_(None), ContestIssue.severity == "warning")
    )
    last = repo.last_sync(session)
    behind = bool(last and last.remote_latest and (max_n or 0) < last.remote_latest)
    return {
        "total_contests": total,
        "first_contest": min_n,
        "last_contest": max_n,
        "first_date": str(rows[0][1]) if rows else None,
        "last_date": str(rows[-1][1]) if rows else None,
        "missing_contest_numbers": gaps,
        "contests_without_exactly_6_unique_numbers": list(wrong_count),
        "drawn_numbers_total": session.scalar(select(func.count(DrawnNumber.id))),
        "drawn_numbers_out_of_range": out_of_range,
        "contests_with_date_before_predecessor": date_disorder,
        "dates_shared_by_multiple_contests": same_numbers,
        "contests_without_prize_data": list(no_prizes),
        "behind_remote_latest": behind,
        "open_issues_error": open_errors,
        "open_issues_warning": open_warnings,
        "last_sync": None if last is None else {
            "id": last.id, "status": last.status, "finished_at": str(last.finished_at),
            "remote_latest": last.remote_latest, "inserted": last.inserted, "rejected": last.rejected,
        },
        "ok": not gaps and not wrong_count and not out_of_range and not date_disorder and not open_errors and not behind and total > 0,
    }
