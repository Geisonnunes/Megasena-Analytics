import json
from itertools import combinations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import get_db
from app.main import app
from app.models import AnalysisRun, Contest, DrawnNumber, NumberPair, NumberStatistic, NumberTriple
from app.services import statistics_service as svc
from app.services.sync_service import run_sync
from app.statistics.dataset import DataIntegrityError, load_draws
from tests.conftest import FakeSource, make_raw

N = 60


@pytest.fixture
def client(session):
    run_sync(session, FakeSource({i: make_raw(i, accumulated=i % 2 == 0) for i in range(1, N + 1)}))
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_load_draws_matches_database(session, client):
    d = load_draws(session)
    assert len(d) == N and list(d.contest_numbers) == list(range(1, N + 1))
    assert sorted(d.numbers[4]) == sorted(n.number for n in session.scalars(
        select(DrawnNumber).join(Contest).where(Contest.contest_number == 5)))
    assert len(load_draws(session, end_contest=10)) == 10


def test_load_draws_rejects_contest_without_6_numbers(session, client):
    session.delete(session.scalars(select(DrawnNumber).limit(1)).first())
    session.commit()
    with pytest.raises(DataIntegrityError):
        load_draws(session)


def test_frequency_endpoint(client):
    r = client.get("/api/v1/statistics/frequency").json()
    assert r["meta"]["n_contests"] == N and len(r["items"]) == 60
    assert sum(i["occurrences"] for i in r["items"]) == 6 * N
    w = client.get("/api/v1/statistics/frequency?window=10").json()
    assert w["meta"]["n_contests"] == 10 and w["meta"]["first_contest"] == N - 9
    assert sum(i["occurrences"] for i in w["items"]) == 60


def test_as_of_equals_truncated_history_no_future_data(client):
    a = client.get("/api/v1/statistics/frequency?end_contest=30").json()
    assert a["meta"]["last_contest"] == 30 and a["meta"]["n_contests"] == 30
    assert sum(i["occurrences"] for i in a["items"]) == 180


def test_delays_sorted_desc(client):
    items = client.get("/api/v1/statistics/delays").json()["items"]
    delays = [i["current_delay"] for i in items]
    assert delays == sorted(delays, reverse=True) and len(items) == 60


def test_distribution_endpoint(client):
    r = client.get("/api/v1/statistics/distribution").json()
    assert sum(c["count"] for c in r["parity"]["categories"]) == N
    assert sum(b["occurrences"] for b in r["ranges"]["bands"]) == 6 * N
    assert r["sum"]["n"] == N and r["repetitions"]["pairs_of_consecutive_contests"] == N - 1


def test_pairs_endpoint_filters_sort_and_temporal(client, session):
    r = client.get("/api/v1/statistics/pairs?limit=5&number=7").json()
    assert r["returned"] == 5 and r["total_combinations"] == 59
    assert all(7 in i["numbers"] for i in r["items"])
    occ = [i["occurrences"] for i in r["items"]]
    assert occ == sorted(occ, reverse=True)
    d = load_draws(session)
    a, b = map(int, d.numbers[0][:2])
    r = client.get(f"/api/v1/statistics/pairs?a={b}&b={a}").json()  # ordem invertida é normalizada
    assert r["items"][0]["numbers"] == [a, b] and r["items"][0]["occurrences"] >= 1
    assert r["temporal"]["total_occurrences"] == r["items"][0]["occurrences"]
    assert r["multiple_testing"]["n_tests"] == 1770


def test_pairs_triples_validation(client):
    assert client.get("/api/v1/statistics/pairs?a=5").status_code == 422
    assert client.get("/api/v1/statistics/pairs?a=5&b=5").status_code == 422
    assert client.get("/api/v1/statistics/triples?a=1&b=2&c=61").status_code == 422
    assert client.get("/api/v1/statistics/pairs?limit=0").status_code == 422
    r = client.get("/api/v1/statistics/triples?limit=3").json()
    assert r["multiple_testing"]["n_tests"] == 34220 and r["returned"] == 3


def test_summary_endpoint_and_windows(client):
    r = client.get("/api/v1/statistics/summary?windows=20,30,500").json()
    assert set(r["windows"]) == {"20", "30"}  # 500 >= N é ignorada
    assert r["notes"] and r["pairs_multiple_testing"]["n_tests"] == 1770
    assert client.get("/api/v1/statistics/summary?windows=abc").status_code == 422
    assert client.get("/api/v1/statistics/summary?mc_sims=20").json()["uniformity_test"]["monte_carlo"]["sims"] == 20


def test_empty_database_returns_404(session):
    app.dependency_overrides[get_db] = lambda: session
    try:
        assert TestClient(app).get("/api/v1/statistics/frequency").status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_recompute_persists_consistent_idempotent(session, client):
    res = svc.recompute(session, [20], mc_sims=10)
    assert session.scalar(select(func.count(NumberStatistic.id))) == 60
    assert session.scalar(select(func.count(NumberPair.id))) == 1770
    assert session.scalar(select(func.count(NumberTriple.id))) == 34220
    assert session.scalar(select(func.sum(NumberStatistic.total_occurrences))) == 6 * N
    assert session.scalar(select(func.sum(NumberPair.occurrence_count))) == 15 * N
    assert session.scalar(select(func.sum(NumberTriple.occurrence_count))) == 20 * N
    stat = session.scalars(select(NumberStatistic).where(NumberStatistic.number == 1)).one()
    brute = sum(1 for i in range(1, N + 1) if 1 in load_draws(session).numbers[i - 1])
    assert stat.total_occurrences == brute and stat.frequency_percentage == pytest.approx(100 * brute / N)
    run = session.scalars(select(AnalysisRun)).one()
    json.dumps(run.results)  # resultado armazenado é JSON puro
    assert run.parameters["last_contest"] == N and res["meta"]["n_contests"] == N

    before = sorted(session.execute(select(NumberPair.number_a, NumberPair.number_b, NumberPair.occurrence_count)).all())
    svc.recompute(session, [20], mc_sims=10)
    assert session.scalar(select(func.count(NumberPair.id))) == 1770  # recalcular substitui, não duplica
    assert sorted(session.execute(select(NumberPair.number_a, NumberPair.number_b, NumberPair.occurrence_count)).all()) == before


def test_evolution_endpoint(client):
    r = client.get("/api/v1/statistics/evolution?number=5&points=20&sum_window=10").json()
    assert r["cumulative_frequency"][-1]["contest"] == N and len(r["cumulative_frequency"]) <= 20
    assert r["rolling_sum"]["window"] == 10 and r["rolling_sum"]["points"][-1]["contest"] == N
    assert client.get("/api/v1/statistics/evolution").json()["cumulative_frequency"] is None
    assert client.get("/api/v1/statistics/evolution?number=61").status_code == 422
    assert "z_score" in client.get("/api/v1/statistics/frequency").json()["items"][0]


def test_history_filters(client):
    base = "/api/v1/contests"
    assert client.get(f"{base}?contest=7").json()["total"] == 1
    r = client.get(f"{base}?accumulated=true").json()
    assert r["total"] == 30 and all(c["accumulated"] for c in r["items"])
    d = client.get(f"{base}/10").json()["draw_date"]
    r = client.get(f"{base}?date_from={d}&date_to={d}").json()
    assert [c["contest_number"] for c in r["items"]] == [10]
    r = client.get(f"{base}?order=asc&limit=3").json()
    assert [c["contest_number"] for c in r["items"]] == [1, 2, 3]
    assert client.get(f"{base}?date_from=2000-01-02&date_to=2000-01-01").status_code == 422
    assert client.get(f"{base}?order=foo").status_code == 422
