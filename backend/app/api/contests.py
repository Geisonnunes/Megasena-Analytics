import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import get_settings
from app.db import get_db, get_session_factory
from app.repositories import contests as repo
from app.models import Contest, ContestIssue
from app.schemas.api import ContestOut, ContestPage, SyncHealthOut, SyncRunOut
from app.services import sync_service

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/contests", tags=["contests"])


def get_source():
    from app.cli import build_source
    return build_source()


def _sync_job(run_id: int) -> None:
    source = get_source()
    try:
        with get_session_factory()() as session:
            run = session.get(sync_service.SyncRun, run_id)
            sync_service.run_sync(session, source, workers=get_settings().import_workers, run=run)
    finally:
        source.close()


@router.get("", response_model=ContestPage)
def list_contests(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    number: int | None = Query(None, ge=1, le=60, description="Filtra concursos em que a dezena saiu"),
    contest: int | None = Query(None, ge=1, description="Número exato do concurso"),
    date_from: date | None = Query(None, description="Data do sorteio >= (AAAA-MM-DD)"),
    date_to: date | None = Query(None, description="Data do sorteio <= (AAAA-MM-DD)"),
    accumulated: bool | None = Query(None, description="Somente acumulados (true) ou não (false)"),
    order: Literal["asc", "desc"] = Query("desc", description="Ordem por número de concurso"),
    db: Session = Depends(get_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from deve ser anterior ou igual a date_to")
    items, total = repo.list_contests(
        db, limit=limit, offset=offset, number=number, contest=contest, date_from=date_from,
        date_to=date_to, accumulated=accumulated, ascending=order == "asc")
    return ContestPage(total=total, limit=limit, offset=offset,
                       items=[ContestOut.from_orm_contest(c) for c in items])


@router.get("/latest", response_model=ContestOut)
def latest(db: Session = Depends(get_db)):
    c = repo.latest_contest(db)
    if c is None:
        raise HTTPException(404, "nenhum concurso importado")
    return ContestOut.from_orm_contest(c)


@router.get("/sync/status", response_model=SyncRunOut | None)
def sync_status(db: Session = Depends(get_db)):
    return repo.last_sync(db)


@router.get("/sync/health", response_model=SyncHealthOut)
def sync_health(db: Session = Depends(get_db)):
    last = repo.last_sync(db)
    total = db.scalar(select(func.count(Contest.id))) or 0
    latest_n = db.scalar(select(func.max(Contest.contest_number)))
    open_q = select(func.count(ContestIssue.id)).where(ContestIssue.resolved_at.is_(None))
    remote = last.remote_latest if last else None
    return SyncHealthOut(
        last_run=SyncRunOut.model_validate(last) if last else None,
        total_contests=total, latest_contest=latest_n, remote_latest=remote,
        behind_remote=bool(remote and (latest_n or 0) < remote),
        open_errors=db.scalar(open_q.where(ContestIssue.severity == "error")) or 0,
        open_warnings=db.scalar(open_q.where(ContestIssue.severity == "warning")) or 0,
    )


@router.post("/sync", response_model=SyncRunOut, status_code=202, dependencies=[Depends(require_admin)])
def sync(background: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        run = sync_service.start_run(db)
    except sync_service.SyncAlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(_sync_job, run.id)
    return run


@router.get("/{contest_number}", response_model=ContestOut)
def get_contest(contest_number: int, db: Session = Depends(get_db)):
    c = repo.get_contest(db, contest_number)
    if c is None:
        raise HTTPException(404, f"concurso {contest_number} não encontrado")
    return ContestOut.from_orm_contest(c)
