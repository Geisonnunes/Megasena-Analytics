import pytest
from fastapi.testclient import TestClient

from app.api import contests as contests_api
from app.core.config import Settings, get_settings
from app.db import get_db
from app.main import app
from app.services.sync_service import run_sync
from tests.conftest import FakeSource, make_raw


@pytest.fixture
def client(session):
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_settings] = lambda: Settings(admin_api_key="segredo")
    run_sync(session, FakeSource({i: make_raw(i, accumulated=i % 2 == 0) for i in range(1, 8)}))
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_latest_and_by_number(client):
    r = client.get("/api/v1/contests/latest")
    assert r.status_code == 200 and r.json()["contest_number"] == 7
    r = client.get("/api/v1/contests/3")
    assert r.status_code == 200 and len(r.json()["numbers"]) == 6
    assert client.get("/api/v1/contests/999").status_code == 404


def test_list_pagination_and_number_filter(client):
    r = client.get("/api/v1/contests?limit=3&offset=1").json()
    assert r["total"] == 7 and [c["contest_number"] for c in r["items"]] == [6, 5, 4]
    n = client.get("/api/v1/contests/1").json()["numbers"][0]
    r = client.get(f"/api/v1/contests?number={n}").json()
    assert 1 in [c["contest_number"] for c in r["items"]]
    assert all(n in c["numbers"] for c in r["items"])
    assert client.get("/api/v1/contests?number=61").status_code == 422
    assert client.get("/api/v1/contests?limit=0").status_code == 422


def test_sync_requires_admin_key(client):
    assert client.post("/api/v1/contests/sync").status_code == 401
    assert client.post("/api/v1/contests/sync", headers={"X-API-Key": "errada"}).status_code == 401


def test_sync_disabled_without_configured_key(client):
    app.dependency_overrides[get_settings] = lambda: Settings(admin_api_key="")
    assert client.post("/api/v1/contests/sync", headers={"X-API-Key": "x"}).status_code == 503


def test_sync_accepted_and_status(client, monkeypatch):
    monkeypatch.setattr(contests_api, "_sync_job", lambda run_id: None)
    r = client.post("/api/v1/contests/sync", headers={"X-API-Key": "segredo"})
    assert r.status_code == 202 and r.json()["status"] == "running"
    # segunda chamada enquanto há uma execução em andamento
    assert client.post("/api/v1/contests/sync", headers={"X-API-Key": "segredo"}).status_code == 409
    assert client.get("/api/v1/contests/sync/status").json()["status"] == "running"


def test_sync_health(client):
    h = client.get("/api/v1/contests/sync/health").json()
    assert h["total_contests"] == 7 and h["latest_contest"] == 7 and h["remote_latest"] == 7
    assert h["behind_remote"] is False and h["open_errors"] == 0 and h["last_run"]["status"] == "success"
