import csv
import io
from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import backtests as api
from app.db import get_db
from app.main import app
from app.models import BacktestRun, PoolGame, PoolGameNumber, PoolParticipant, PoolSession
from app.repositories.contests import insert_contest
from app.integrations.caixa import parse_caixa_contest
from app.services import backtest_service
from tests.conftest import make_raw

URL = "/api/v1/backtests"
FAST = {"name": "teste", "strategies": ["random", "balanced", "frequent", "delayed"], "n_games": 5, "seeds": 5, "reference_sims": 50}


@pytest.fixture
def client(session, monkeypatch):
    app.dependency_overrides[get_db] = lambda: session
    monkeypatch.setattr(api, "get_session_factory", lambda: lambda: nullcontext(session))
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def history(session):
    for n in range(1, 181):
        raw = make_raw(n, day=date(2000, 1, 1) + timedelta(days=3 * n))
        insert_contest(session, parse_caixa_contest(raw), raw)
    session.commit()


def run(client, **over):
    r = client.post(URL, json={**FAST, **over})
    assert r.status_code == 202, r.text
    return client.get(f"{URL}/{r.json()['id']}").json()  # o TestClient só devolve após a tarefa em segundo plano


def test_full_cycle(client, history):
    d = run(client)
    assert d["status"] == "done" and d["progress"] == 1
    assert d["parameters"]["start_contest"] == 101 and d["parameters"]["end_contest"] == 180
    res = d["result"]
    assert res["data"]["n_contests"] == 80 and [s["key"] for s in res["strategies"]] == FAST["strategies"]
    assert res["costs"] == {"per_contest": "30.00", "total": "2400.00"}
    assert "não prevê" in d["notes"][0] and d["conclusion"]
    assert client.get(URL).json()[0]["id"] == d["id"]


def test_same_seed_reproduces_result_and_price_changes_only_cost(client, history):
    a, b = run(client), run(client, ticket_price="7.50")
    assert b["result"].pop("costs")["total"] == "3000.00"
    a["result"].pop("costs")
    assert a["result"] == b["result"]


def test_prizes_come_from_the_database(session, history):
    from app.statistics.dataset import load_draws
    draws = load_draws(session)
    p = backtest_service.load_prizes(session, draws)
    assert p.shape == (180, 2) and (p[:, 0] == 5025).all() and (p[:, 1] == 50050).all()  # quadra e quina de make_raw


@pytest.mark.parametrize("over", [
    {"strategies": []}, {"strategies": ["random", "random"]}, {"strategies": ["magia"]}, {"n_games": 0}, {"n_games": 101},
    {"seeds": 4}, {"seeds": 101}, {"reference_sims": 10}, {"ticket_price": "0"}, {"ticket_price": "6.001"}, {"name": "  "},
    {"base_seed": -1}, {"start_contest": 170, "end_contest": 120}, {"start_contest": 50}, {"start_contest": 170},
    {"strategies": ["coverage"], "n_games": 100, "seeds": 100 + 1}, {"strategies": ["coverage", "hybrid"], "n_games": 100, "seeds": 60},
])
def test_validation(client, history, over):
    assert client.post(URL, json={**FAST, **over}).status_code == 422
    assert client.get(URL).json() == []


def test_without_enough_contests(client):
    r = client.post(URL, json=FAST)
    assert r.status_code == 422 and "0 concursos importados" in r.json()["detail"]


def test_only_one_at_a_time_and_stale_runs_do_not_block(client, session, history, monkeypatch):
    monkeypatch.setattr(api, "_job", lambda run_id: None)       # fica "running"
    first = client.post(URL, json=FAST).json()["id"]
    assert client.post(URL, json=FAST).status_code == 409
    assert client.get(f"{URL}/{first}").json()["result"] is None
    assert client.get(f"{URL}/{first}/export").status_code == 409
    session.get(BacktestRun, first).heartbeat_at = datetime.now(timezone.utc) - timedelta(hours=1)
    session.commit()
    assert client.post(URL, json=FAST).status_code == 202
    session.expire_all()
    assert client.get(f"{URL}/{first}").json()["status"] == "failed"


def test_failure_is_recorded_not_hidden(client, history, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("segredo interno")
    monkeypatch.setattr(backtest_service, "run_backtest", boom)
    d = run(client)
    assert d["status"] == "failed" and d["result"] is None and "segredo" not in d["message"]


def test_delete_cancels_a_running_simulation(client, session, history, monkeypatch):
    monkeypatch.setattr(api, "_job", lambda run_id: None)
    monkeypatch.setattr(backtest_service, "HEARTBEAT_SECONDS", 0)
    rid = client.post(URL, json=FAST).json()["id"]
    real = backtest_service.run_backtest
    calls = []

    def deleting(draws, prizes, params, beat):
        client.delete(f"{URL}/{rid}")
        calls.append("iniciou")
        real(draws, prizes, params, beat)
        calls.append("terminou")
    monkeypatch.setattr(backtest_service, "run_backtest", deleting)
    backtest_service.execute(session, rid)
    assert calls == ["iniciou"] and client.get(f"{URL}/{rid}").status_code == 404


def test_export(client, history):
    d = run(client, name="=SOMA(1)")
    r = client.get(f"{URL}/{d['id']}/export?format=csv")
    assert r.headers["content-type"].startswith("text/csv") and f"simulacao-{d['id']}.csv" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert len(rows) == 4 * 5
    first = d["result"]["strategies"][0]["runs"][0]
    assert int(rows[0]["seed"]) == first["seed"] and float(rows[0]["media_acertos_por_jogo"]) == pytest.approx(first["mean_hits"], abs=1e-6)
    assert rows[0]["custo_total"] == "2400.00"
    pdf = client.get(f"{URL}/{d['id']}/export?format=pdf")
    assert pdf.content[:5] == b"%PDF-" and pdf.headers["content-type"] == "application/pdf"


def test_conclusion_never_claims_superiority():
    base = {"data": {"n_contests": 500}}
    s = lambda found: {"label": "Mais frequentes", "deviation_detected": found}  # noqa: E731
    none, some = (backtest_service.conclusion({**base, "strategies": [s(f)]}) for f in (False, True))
    assert "Nenhuma estratégia se distinguiu do acaso" in none
    assert "não indica vantagem futura" in some and "Mais frequentes" in some
    for text in (none, some):
        assert not any(w in text.lower() for w in ("superior", "vencedora", "recomend", "garant"))


def test_catalog_and_404(client):
    cat = client.get(f"{URL}/strategies").json()
    assert [c["key"] for c in cat if c["uses_history"]] == ["frequent", "delayed"] and len(cat) == 7
    for method, url in (("get", f"{URL}/9"), ("delete", f"{URL}/9"), ("get", f"{URL}/9/export"), ("delete", "/api/v1/pools/9")):
        assert getattr(client, method)(url).status_code == 404


def test_delete_pool_removes_only_that_pool(client, session):
    body = {"name": "x", "total_budget": "12", "participant_count": 2, "strategy": {"strategy": "random"}}
    a, b = (client.post("/api/v1/pools", json=body).json()["id"] for _ in range(2))
    for i in (a, b):
        client.post(f"/api/v1/pools/{i}/generate")
    assert client.delete(f"/api/v1/pools/{a}").status_code == 204
    counts = [session.scalar(select(func.count()).select_from(t)) for t in (PoolSession, PoolParticipant, PoolGame, PoolGameNumber)]
    assert counts == [1, 2, 2, 12] and client.get(f"/api/v1/pools/{b}").status_code == 200
