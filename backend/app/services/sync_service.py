"""Importação/atualização do histórico. Insere apenas concursos ausentes; nunca reescreve histórico."""
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.integrations.base import ContestSource
from app.integrations.errors import ContestNotFound, ContestValidationError, SourceError
from app.models import SyncRun
from app.repositories import contests as repo
from app.schemas.contest import ContestRecord, prize_warnings

log = logging.getLogger(__name__)

FETCH_ISSUE_CODES = ("fetch_error", "not_found", "validation_error", "db_error")
COMMIT_EVERY = 100


@dataclass
class SyncResult:
    run_id: int
    status: str
    remote_latest: int | None
    attempted: int = 0
    inserted: int = 0
    rejected: int = 0
    warnings: int = 0
    source_changed: list[int] = field(default_factory=list)
    message: str | None = None


class SyncAlreadyRunning(Exception):
    pass


def start_run(session: Session) -> SyncRun:
    """Cria o registro da execução; impede duas sincronizações simultâneas."""
    if repo.running_sync(session):
        raise SyncAlreadyRunning("já existe uma sincronização em andamento")
    run = SyncRun(status="running")
    session.add(run)
    session.commit()
    return run


def _same_draw(contest, record: ContestRecord) -> bool:
    return (
        contest.draw_date == record.draw_date
        and [n.number for n in contest.numbers] == list(record.numbers)
    )


def run_sync(
    session: Session, source: ContestSource, *, workers: int = 4, run: SyncRun | None = None
) -> SyncResult:
    run = run or start_run(session)
    result = SyncResult(run_id=run.id, status="running", remote_latest=None)
    try:
        _do_sync(session, source, workers, run, result)
    except Exception as exc:  # falha de comunicação no passo inicial ou erro inesperado
        session.rollback()
        log.exception("sincronização %s falhou", run.id)
        result.status, result.message = "failed", f"{type(exc).__name__}: {exc}"
    finally:
        run = session.get(SyncRun, run.id)
        run.finished_at = datetime.now(timezone.utc)
        run.status = result.status
        run.remote_latest = result.remote_latest
        run.attempted, run.inserted, run.rejected = result.attempted, result.inserted, result.rejected
        run.message = result.message
        session.commit()
    return result


def _do_sync(session: Session, source: ContestSource, workers: int, run: SyncRun, result: SyncResult):
    raw_latest = source.fetch_latest()
    latest = source.parse(raw_latest).contest_number  # se o último for inválido, falha explícita
    result.remote_latest = latest

    existing = repo.existing_numbers(session)
    missing = sorted(set(range(1, latest + 1)) - existing)
    result.attempted = len(missing)
    log.info("remoto até #%d; locais %d; ausentes %d", latest, len(existing), len(missing))

    # O último concurso já está em mãos: se existir localmente, compara sem sobrescrever.
    local_latest = repo.get_contest(session, latest)
    if local_latest is not None:
        record = source.parse(raw_latest)
        if not _same_draw(local_latest, record):
            result.source_changed.append(latest)
            repo.add_issue(
                session, contest_number=latest, severity="error", code="source_changed",
                message="fonte retornou dezenas/data diferentes do registro gravado (histórico preservado)",
                raw=raw_latest, sync_run_id=run.id,
            )
            session.commit()

    def fetch(n: int):
        try:
            return n, (latest == n and raw_latest) or source.fetch_contest(n), None
        except SourceError as exc:
            return n, None, exc

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for i, (n, raw, error) in enumerate(pool.map(fetch, missing), start=1):
            _process(session, source, run, result, n, raw, error)
            if i % COMMIT_EVERY == 0:
                session.commit()
                log.info("progresso %d/%d (inseridos %d, rejeitados %d)",
                         i, len(missing), result.inserted, result.rejected)
    session.commit()

    result.status = "success" if result.rejected == 0 else "partial"
    if result.rejected:
        result.message = f"{result.rejected} concurso(s) não importado(s); veja contest_issues"


def _process(session, source, run, result, n, raw, error):
    if error is not None:
        code = "not_found" if isinstance(error, ContestNotFound) else "fetch_error"
        repo.add_issue(session, contest_number=n, severity="error", code=code,
                       message=str(error), raw=None, sync_run_id=run.id)
        result.rejected += 1
        return
    try:
        record = source.parse(raw, expected_number=n)
    except ContestValidationError as exc:
        repo.add_issue(session, contest_number=n, severity="error", code="validation_error",
                       message=str(exc), raw=exc.raw or raw, sync_run_id=run.id)
        result.rejected += 1
        return

    clean_raw, sanitized = repo.strip_nul(raw)
    try:
        with session.begin_nested():  # savepoint: falha de banco rejeita só este concurso
            repo.insert_contest(session, record, clean_raw)
            session.flush()
    except DBAPIError as exc:
        repo.add_issue(session, contest_number=n, severity="error", code="db_error",
                       message=str(exc.orig)[:500], raw=None, sync_run_id=run.id)
        result.rejected += 1
        return
    if sanitized:
        repo.add_issue(session, contest_number=n, severity="warning", code="raw_sanitized",
                       message="caractere NUL (U+0000) removido de campo(s) do JSON bruto antes de gravar",
                       raw=None, sync_run_id=run.id)
        result.warnings += 1
    repo.resolve_issues(session, n, FETCH_ISSUE_CODES)
    result.inserted += 1
    for warning in prize_warnings(record):
        repo.add_issue(session, contest_number=n, severity="warning", code="prize_inconsistency",
                       message=warning, raw=None, sync_run_id=run.id)
        result.warnings += 1
