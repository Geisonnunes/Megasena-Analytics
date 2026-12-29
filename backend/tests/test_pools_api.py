import csv
import io

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


@pytest.fixture
def client(session):
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


BASE = {"name": "Bolão de teste", "total_budget": "200.00", "ticket_price": "6.00", "participant_count": 10}


def create(client, **over):
    r = client.post("/api/v1/pools", json={**BASE, **over})
    assert r.status_code == 201, r.text
    return r.json()


def test_default_pool_matches_spec(client):
    p = create(client)
    assert p["planned_games"] == 33 and p["status"] == "draft" and p["games_count"] == 0
    assert len(p["participants"]) == 10
    assert all(x["contribution"] == "20.00" and x["share_percentage"] == "10.0000" for x in p["participants"])
    g = client.post(f"/api/v1/pools/{p['id']}/generate").json()
    assert g["pool"]["games_count"] == 33 and g["pool"]["status"] == "generated"
    assert g["pool"]["total_cost"] == "198.00" and g["pool"]["balance"] == "2.00"
    nums = [tuple(x["numbers"]) for x in g["games"]]
    assert len(set(nums)) == 33 and all(len(set(n)) == 6 and all(1 <= v <= 60 for v in n) for n in nums)
    assert g["report"]["parity_profiles"] == {"2 pares / 4 ímpares": 11, "3 pares / 3 ímpares": 11, "4 pares / 2 ímpares": 11}
    assert g["report"]["coverage"] == 60 and sum(g["report"]["usage"]) == 198
    assert g["pool"]["strategy"]["seed"] is not None and g["notes"]


def test_budget_never_exceeded(client):
    for budget, price, expected in [("200", "6", 33), ("5.99", "6", None), ("12", "6", 2), ("100", "2.5", 40), ("0.01", "0.01", 1)]:
        r = client.post("/api/v1/pools", json={**BASE, "total_budget": budget, "ticket_price": price})
        if expected is None:
            assert r.status_code == 422
        else:
            p = r.json()
            g = client.post(f"/api/v1/pools/{p['id']}/generate").json()["pool"]
            assert g["games_count"] == expected and float(g["total_cost"]) <= float(budget)


def test_validation_errors(client):
    bad = [
        {"total_budget": "0"}, {"total_budget": "-5"}, {"total_budget": "20000"}, {"ticket_price": "0"},
        {"n_games": 34}, {"n_games": 0}, {"participant_count": 0}, {"participant_count": 101}, {"name": ""},
        {"name": "x" * 121}, {"participant_names": ["a", ""], "participant_count": None},
        {"participant_count": 3, "participant_names": ["a", "b"]},
        {"strategy": {"algorithm": "magia"}}, {"strategy": {"profiles": [{"evens": 7}]}},
        {"strategy": {"profiles": [{"evens": 3}, {"evens": 3}]}}, {"strategy": {"seed": -1}},
        {"strategy": {"weights": {"coverage": -1}}}, {"total_budget": "10.005"},
    ]
    for over in bad:
        assert client.post("/api/v1/pools", json={**BASE, **over}).status_code == 422, over
    assert client.post("/api/v1/pools", json={"name": "x", "total_budget": "10"}).status_code == 422


def test_contributions_sum_exactly_to_budget(client):
    p = create(client, participant_count=3)
    assert sum(float(x["contribution"]) for x in p["participants"]) == pytest.approx(200.0)
    assert [x["contribution"] for x in p["participants"]] == ["66.66", "66.66", "66.68"]
    named = create(client, participant_names=["Ana", " Bia ", "Caio"], participant_count=None)
    assert [x["name"] for x in named["participants"]] == ["Ana", "Bia", "Caio"]


def test_same_seed_reproduces_games_and_new_seed_changes_them(client):
    p = create(client, strategy={"seed": 123})
    a = client.post(f"/api/v1/pools/{p['id']}/generate").json()
    b = client.post(f"/api/v1/pools/{p['id']}/generate", json={"seed": 123}).json()
    assert [x["numbers"] for x in a["games"]] == [x["numbers"] for x in b["games"]]
    assert a["pool"]["strategy"]["seed"] == 123
    c = client.post(f"/api/v1/pools/{p['id']}/generate", json={"seed": 124}).json()
    assert [x["numbers"] for x in a["games"]] != [x["numbers"] for x in c["games"]]
    assert c["pool"]["strategy"]["seed"] == 124 and c["pool"]["games_count"] == 33  # regerar substitui, não acumula
    # regerar sem seed sorteia outra e registra
    d = client.post(f"/api/v1/pools/{p['id']}/generate").json()
    assert d["pool"]["strategy"]["seed"] not in (123, 124)
    assert client.post(f"/api/v1/pools/{p['id']}/generate", json={"seed": d["pool"]["strategy"]["seed"]}).json()["games"] == d["games"]


def test_list_get_and_404(client):
    a, b = create(client, name="A"), create(client, name="B")
    names = [p["name"] for p in client.get("/api/v1/pools").json()]
    assert names[:2] == ["B", "A"]
    assert client.get(f"/api/v1/pools/{a['id']}").json()["name"] == "A"
    assert len(client.get("/api/v1/pools?limit=1").json()) == 1
    for url in ("/api/v1/pools/999", "/api/v1/pools/999/games", "/api/v1/pools/999/export"):
        assert client.get(url).status_code == 404
    assert client.post("/api/v1/pools/999/generate").status_code == 404
    assert client.get("/api/v1/pools?limit=0").status_code == 422
    assert client.get(f"/api/v1/pools/{b['id']}/games").json() == {**client.get(f"/api/v1/pools/{b['id']}/games").json(), "games": [], "report": None}


def test_export_csv_and_pdf(client):
    p = create(client, name="=HYPERLINK(\"x\")")
    assert client.get(f"/api/v1/pools/{p['id']}/export").status_code == 409  # sem jogos
    g = client.post(f"/api/v1/pools/{p['id']}/generate").json()
    r = client.get(f"/api/v1/pools/{p['id']}/export?format=csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert f"bolao-{p['id']}.csv" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0][:7] == ["jogo", "d1", "d2", "d3", "d4", "d5", "d6"] and len(rows) == 34
    assert [int(x) for x in rows[1][1:7]] == g["games"][0]["numbers"]
    pdf = client.get(f"/api/v1/pools/{p['id']}/export?format=pdf")
    assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-" and len(pdf.content) > 1500
    assert client.get(f"/api/v1/pools/{p['id']}/export?format=xls").status_code == 422


def test_pdf_and_csv_neutralise_formula_names():
    from app.services.pool_export import _safe
    assert _safe("=1+1") == "'=1+1" and _safe("@x") == "'@x" and _safe("Ana") == "Ana"


def test_custom_strategy_and_algorithm_recorded(client):
    p = create(client, n_games=10, strategy={"algorithm": "greedy", "profiles": [{"evens": 3, "weight": 2}, {"evens": 2}], "seed": 5,
                                             "weights": {"coverage": 4}})
    g = client.post(f"/api/v1/pools/{p['id']}/generate").json()
    assert g["pool"]["games_count"] == 10 and g["pool"]["balance"] == "140.00"
    assert g["report"]["parity_profiles"] == {"2 pares / 4 ímpares": 3, "3 pares / 3 ímpares": 7}
    s = g["pool"]["strategy"]
    assert s["algorithm"] == "greedy" and s["weights"]["coverage"] == 4 and s["seed"] == 5


def test_openapi_documents_pool_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/api/v1/pools", "/api/v1/pools/{pool_id}", "/api/v1/pools/{pool_id}/generate",
              "/api/v1/pools/{pool_id}/games", "/api/v1/pools/{pool_id}/export"):
        assert p in paths
