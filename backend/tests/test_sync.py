from sqlalchemy import func, select

from app.models import Contest, ContestIssue, DrawnNumber, SyncRun
from app.repositories import contests as repo
from app.services import integrity
from app.services.sync_service import SyncAlreadyRunning, run_sync, start_run
from tests.conftest import FakeSource, make_raw
import pytest


def source(n=20, overrides=None):
    raws = {i: make_raw(i, accumulated=(i % 3 == 0)) for i in range(1, n + 1)}
    raws.update(overrides or {})
    return FakeSource(raws)


def test_full_import_is_complete_and_audit_passes(session):
    res = run_sync(session, source(20), workers=3)
    assert (res.status, res.inserted, res.rejected, res.remote_latest) == ("success", 20, 0, 20)
    assert session.scalar(select(func.count(Contest.id))) == 20
    assert session.scalar(select(func.count(DrawnNumber.id))) == 120
    audit = integrity.audit(session)
    assert audit["ok"] and audit["missing_contest_numbers"] == []
    assert audit["last_sync"]["status"] == "success"


def test_raw_response_preserved(session):
    src = source(3)
    run_sync(session, src)
    assert repo.get_contest(session, 2).raw_response == src.raws[2]


def test_second_sync_is_idempotent_and_fetches_nothing(session):
    src = source(10)
    run_sync(session, src)
    src.fetched.clear()
    res = run_sync(session, src)
    assert res.inserted == 0 and res.attempted == 0 and src.fetched == []
    assert session.scalar(select(func.count(Contest.id))) == 10


def test_incremental_sync_only_fetches_new_contests(session):
    run_sync(session, source(10))
    bigger = source(13)
    res = run_sync(session, bigger)
    assert res.inserted == 3
    assert sorted(bigger.fetched) == [11, 12]  # o #13 (último) reaproveita a resposta de fetch_latest
    assert repo.latest_contest(session).contest_number == 13


def test_invalid_contest_is_rejected_loudly_not_silently(session):
    bad = make_raw(5, [1, 2, 3, 4, 5, 5])
    res = run_sync(session, source(8, {5: bad}))
    assert res.status == "partial" and res.rejected == 1 and res.inserted == 7
    assert repo.get_contest(session, 5) is None
    issues = repo.open_issues(session)
    assert [(i.contest_number, i.code, i.severity) for i in issues] == [(5, "validation_error", "error")]
    assert issues[0].raw_response == bad  # dado bruto preservado para diagnóstico
    audit = integrity.audit(session)
    assert not audit["ok"] and audit["missing_contest_numbers"] == [5]


def test_missing_contest_recorded_and_resolved_on_later_sync(session):
    raws = {i: make_raw(i) for i in range(1, 7)}
    held = raws.pop(3)
    src = FakeSource(raws, latest=6)
    res = run_sync(session, src)
    assert res.status == "partial"
    assert [(i.contest_number, i.code) for i in repo.open_issues(session)] == [(3, "not_found")]

    raws[3] = held
    res = run_sync(session, src)
    assert res.status == "success" and res.inserted == 1
    assert repo.open_issues(session) == []
    assert integrity.audit(session)["ok"]


def test_open_issue_not_duplicated_across_syncs(session):
    src = source(5, {3: make_raw(3, [1, 1, 2, 3, 4, 5])})
    run_sync(session, src)
    run_sync(session, src)
    assert session.scalar(select(func.count(ContestIssue.id))) == 1


def test_prize_inconsistency_stores_contest_with_warning(session):
    tiers = [{"faixa": 1, "numeroDeGanhadores": 3, "valorPremio": 0.0},
             {"faixa": 2, "numeroDeGanhadores": 1, "valorPremio": 5.0},
             {"faixa": 3, "numeroDeGanhadores": 1, "valorPremio": 1.0}]
    res = run_sync(session, source(4, {2: make_raw(2, accumulated=True, tiers=tiers)}))
    assert res.status == "success" and res.warnings >= 1
    assert repo.get_contest(session, 2) is not None
    assert {i.severity for i in repo.open_issues(session)} == {"warning"}
    assert integrity.audit(session)["ok"]  # avisos de premiação não invalidam as dezenas


def test_history_is_never_overwritten_when_source_changes(session):
    src = source(6)
    run_sync(session, src)
    original = [n.number for n in repo.get_contest(session, 6).numbers]
    src.raws[6] = make_raw(6, [10, 11, 12, 13, 14, 15])  # fonte "reescreve" o último concurso
    res = run_sync(session, src)
    assert res.source_changed == [6]
    assert [n.number for n in repo.get_contest(session, 6).numbers] == original
    assert ("source_changed" in {i.code for i in repo.open_issues(session)})


def test_fetch_failure_of_latest_marks_run_failed(session):
    class Down(FakeSource):
        def fetch_latest(self):
            from app.integrations.errors import SourceError
            raise SourceError("fora do ar")

    res = run_sync(session, Down({1: make_raw(1)}))
    assert res.status == "failed" and "fora do ar" in res.message
    assert session.scalar(select(func.count(Contest.id))) == 0
    assert repo.last_sync(session).status == "failed"


def test_concurrent_sync_is_blocked(session):
    start_run(session)
    with pytest.raises(SyncAlreadyRunning):
        start_run(session)
    assert session.scalar(select(func.count(SyncRun.id))) == 1


def test_nul_in_raw_is_sanitized_with_warning(session):
    raw = make_raw(2)
    raw["nomeTimeCoracaoMesSorte"] = "\u0000"
    res = run_sync(session, source(3, {2: raw}))
    assert res.status == "success" and res.inserted == 3
    assert "\x00" not in str(repo.get_contest(session, 2).raw_response)
    assert [(i.contest_number, i.code) for i in repo.open_issues(session)] == [(2, "raw_sanitized")]


def test_audit_fails_when_database_behind_remote(session):
    run_sync(session, source(5))
    run = repo.last_sync(session)
    run.remote_latest = 9  # fonte anuncia mais concursos do que o banco tem
    session.commit()
    audit = integrity.audit(session)
    assert audit["behind_remote_latest"] and not audit["ok"]


def test_db_failure_rejects_only_that_contest(session, monkeypatch):
    from sqlalchemy.exc import DataError
    real = repo.insert_contest

    def flaky(s, record, raw):
        if record.contest_number == 3:
            raise DataError("stmt", {}, Exception("boom"))
        return real(s, record, raw)

    monkeypatch.setattr(repo, "insert_contest", flaky)
    res = run_sync(session, source(5))
    assert (res.inserted, res.rejected, res.status) == (4, 1, "partial")
    assert [(i.contest_number, i.code) for i in repo.open_issues(session)] == [(3, "db_error")]
