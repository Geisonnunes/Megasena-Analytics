import httpx
import pytest

from app.integrations.caixa import CaixaMegaSenaClient
from app.integrations.errors import ContestNotFound, SourceError

BASE = "https://example.test/megasena"


def client(handler, retries=3):
    sleeps: list[float] = []
    c = CaixaMegaSenaClient(BASE, max_retries=retries, backoff_base=1.0,
                            transport=httpx.MockTransport(handler), sleep=sleeps.append)
    return c, sleeps


def test_success_returns_json():
    c, _ = client(lambda r: httpx.Response(200, json={"numero": 5}))
    assert c.fetch_contest(5) == {"numero": 5}


def test_retries_5xx_with_exponential_backoff_then_succeeds():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, json={"numero": 1})

    c, sleeps = client(handler)
    assert c.fetch_contest(1)["numero"] == 1
    assert len(calls) == 3 and len(sleeps) == 2
    assert sleeps[1] > sleeps[0] * 0.9  # crescimento exponencial (com jitter 50-100%)
    assert 0.5 <= sleeps[0] <= 1.0 and 1.0 <= sleeps[1] <= 2.0


def test_retries_network_errors_and_gives_up():
    def handler(req):
        raise httpx.ConnectTimeout("timeout")

    c, sleeps = client(handler, retries=2)
    with pytest.raises(SourceError, match="esgotadas 3 tentativas"):
        c.fetch_contest(1)
    assert len(sleeps) == 2


def test_404_is_not_retried():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(404)

    c, sleeps = client(handler)
    with pytest.raises(ContestNotFound):
        c.fetch_contest(99999)
    assert len(calls) == 1 and not sleeps


def test_other_4xx_not_retried_and_non_json_rejected():
    c, _ = client(lambda r: httpx.Response(403))
    with pytest.raises(SourceError, match="403"):
        c.fetch_contest(1)
    c, _ = client(lambda r: httpx.Response(200, text="<html>bloqueado</html>"))
    with pytest.raises(SourceError, match="não-JSON"):
        c.fetch_contest(1)
    c, _ = client(lambda r: httpx.Response(200, json=[1, 2]))
    with pytest.raises(SourceError, match="não é objeto"):
        c.fetch_latest()


def test_latest_hits_base_url_and_contest_hits_numbered_url():
    seen = []
    c, _ = client(lambda r: (seen.append(str(r.url)), httpx.Response(200, json={}))[1])
    c.fetch_latest()
    c.fetch_contest(42)
    assert seen == [BASE, f"{BASE}/42"]
