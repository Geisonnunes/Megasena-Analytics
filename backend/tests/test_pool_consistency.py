"""Consistência entre motor, API, CSV e PDF; cenários de orçamento; estratégias via API."""
import csv
import io
import re
import zlib
from decimal import Decimal
from itertools import combinations

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.optimizer import STRATEGY_KEYS, build_report
from app.optimizer.metrics import band_of

BASE = {"name": "Bolão de teste", "total_budget": "200.00", "ticket_price": "6.00", "participant_count": 10}


@pytest.fixture
def client(session):
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def make(client, strategy="hybrid", extra=None, **over):
    """`extra` = campos adicionais do bloco `strategy`; `over` = campos do bolão."""
    body = {**BASE, **over}
    body["strategy"] = {"strategy": strategy, "seed": 11, **(extra or {})}
    r = client.post("/api/v1/pools", json=body)
    assert r.status_code == 201, r.text
    p = r.json()
    g = client.post(f"/api/v1/pools/{p['id']}/generate")
    assert g.status_code == 200, g.text
    return p["id"], g.json()


def pdf_text(data: bytes) -> str:
    """Extrai o texto do PDF (fpdf2 grava `(texto) Tj` em fluxos comprimidos) sem dependência extra."""
    out = []
    for raw in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            content = zlib.decompress(raw).decode("latin-1")
        except zlib.error:
            continue
        for m in re.finditer(r"\(((?:\\.|[^\\)])*)\) Tj", content):
            out.append(re.sub(r"\\(.)", r"\1", m.group(1)))
    return "\n".join(out)


def test_strategy_catalog_lists_the_five_strategies(client):
    cat = client.get("/api/v1/pools/strategies").json()
    assert [c["key"] for c in cat] == list(STRATEGY_KEYS)
    assert all(c["label"] and c["objective"] and c["algorithm"] for c in cat)
    by = {c["key"]: c for c in cat}
    assert by["random"]["profiles"] == [] and by["balanced"]["min_bands"] == 4 and by["coverage"]["weights"]["pair_coverage"] == 2


@pytest.mark.parametrize("strategy", STRATEGY_KEYS)
def test_each_strategy_works_end_to_end_through_the_api(client, strategy):
    pid, g = make(client, strategy)
    assert g["pool"]["strategy"]["strategy"] == strategy
    assert g["pool"]["games_count"] == 33 and g["pool"]["total_cost"] == "198.00" and g["pool"]["balance"] == "2.00"
    nums = [tuple(x["numbers"]) for x in g["games"]]
    assert len(set(nums)) == 33
    # mesma seed + mesmos parâmetros = mesmos jogos
    again = client.post(f"/api/v1/pools/{pid}/generate", json={"seed": 11}).json()
    assert [x["numbers"] for x in again["games"]] == [list(n) for n in nums]


@pytest.mark.parametrize("strategy", STRATEGY_KEYS)
def test_api_report_equals_engine_report_and_brute_force(client, strategy):
    _, g = make(client, strategy)
    games = [tuple(x["numbers"]) for x in g["games"]]
    api, eng = g["report"], build_report(games).as_dict()
    for k, v in eng.items():
        want = {str(a): b for a, b in v.items()} if isinstance(v, dict) else v
        got = api[k]
        if isinstance(got, dict):
            got = {str(a): b for a, b in got.items()}
        if isinstance(got, float):
            assert got == pytest.approx(want)
        elif k == "top_overlaps":
            assert got == v
        else:
            assert got == want, k
    inters = [len(set(a) & set(b)) for a, b in combinations(games, 2)]
    assert api["max_overlap"] == max(inters) and api["min_hamming"] == 2 * (6 - max(inters))
    assert api["pairs_covered"] == len({frozenset(c) for gm in games for c in combinations(gm, 2)})
    assert api["trios_covered"] == len({frozenset(c) for gm in games for c in combinations(gm, 3)})
    assert len(api["band_usage"]) == 6 and sum(api["band_usage"]) == 198


@pytest.mark.parametrize("strategy", STRATEGY_KEYS)
def test_csv_and_pdf_match_the_engine(client, strategy):
    pid, g = make(client, strategy)
    rep = g["report"]
    rows = list(csv.reader(io.StringIO(client.get(f"/api/v1/pools/{pid}/export?format=csv").content.decode("utf-8-sig"))))
    assert rows[0] == ["jogo", "d1", "d2", "d3", "d4", "d5", "d6", "pares", "impares", "soma", "faixas", "custo"]
    assert len(rows) == 34
    for row, game in zip(rows[1:], g["games"], strict=True):
        nums = [int(x) for x in row[1:7]]
        assert nums == game["numbers"]
        assert int(row[7]) == game["evens"] and int(row[8]) == game["odds"] and int(row[9]) == game["sum"] == sum(nums)
        assert int(row[10]) == len({band_of(n) for n in nums}) and row[11] == "6.00"
    assert sum(int(r[7]) for r in rows[1:]) + sum(int(r[8]) for r in rows[1:]) == 33 * 6

    txt = pdf_text(client.get(f"/api/v1/pools/{pid}/export?format=pdf").content)
    pt = lambda v: f"{v:,}".replace(",", ".")  # noqa: E731
    assert f"{rep['coverage']} de 60" in txt
    assert f"{pt(rep['pairs_covered'])} de 1.770" in txt and f"{pt(rep['trios_covered'])} de 34.220" in txt
    assert f"33 de 50.063.860" in txt
    assert f"mínima {rep['min_hamming']}".encode("latin-1").decode("latin-1") in txt
    assert "R$ 198,00" in txt and "R$ 2,00" in txt and "R$ 200,00" in txt
    assert f"Seed" in txt and "11" in txt
    assert "não é Bolão CAIXA oficial" in txt and "confirme o valor na Caixa" in txt
    for game in g["games"]:
        assert "   ".join(f"{n:02d}" for n in game["numbers"]) in txt


def test_pdf_handles_stress_case_without_error_and_with_all_games(client):
    pid, g = make(client, "diversified", total_budget="1800", n_games=300, participant_count=100,
                  extra={"local_iterations": 300})
    assert g["pool"]["games_count"] == 300
    data = client.get(f"/api/v1/pools/{pid}/export?format=pdf").content
    txt = pdf_text(data)
    assert data[:5] == b"%PDF-" and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 3
    assert "   ".join(f"{n:02d}" for n in g["games"][-1]["numbers"]) in txt
    assert "Participante 100" in txt


def test_partial_weights_keep_the_other_strategy_defaults(client):
    _, g = make(client, "coverage", extra={"weights": {"coverage": 9}})
    w = g["pool"]["strategy"]["weights"]
    assert w["coverage"] == 9 and w["balance"] == 2 and w["pair_coverage"] == 2 and w["max_overlap"] == 0.5


def test_empty_profiles_means_no_parity_control_and_omitted_means_strategy_default(client):
    _, free = make(client, "hybrid", extra={"profiles": []})
    assert free["pool"]["strategy"]["profiles"] == []
    _, dflt = make(client, "hybrid")
    assert [p["evens"] for p in dflt["pool"]["strategy"]["profiles"]] == [3, 2, 4]


def test_unknown_strategy_is_rejected(client):
    r = client.post("/api/v1/pools", json={**BASE, "strategy": {"strategy": "magia"}})
    assert r.status_code == 422
    assert client.post("/api/v1/pools", json={**BASE, "strategy": {"min_bands": 7}}).status_code == 422


def test_notes_state_price_must_be_confirmed_and_pool_is_informal(client):
    _, g = make(client)
    joined = " ".join(g["notes"])
    assert "Bolão CAIXA oficial" in joined and "confirme-o na Caixa" in joined and "1 em 50.063.860" in joined


# ---- Orçamento: cenários variados ------------------------------------------------------------------
@pytest.mark.parametrize("budget,price,people", [
    ("200", "6", 10), ("200", "6.5", 7), ("199.99", "6", 3), ("6", "6", 1), ("12.34", "0.5", 4),
    ("900", "3", 100), ("50.50", "6", 7), ("1800", "6", 100), ("0.5", "0.5", 1), ("37", "6", 9),
])
def test_budget_invariants(client, budget, price, people):
    r = client.post("/api/v1/pools", json={**BASE, "total_budget": budget, "ticket_price": price, "participant_count": people,
                                           "strategy": {"strategy": "random", "seed": 1}})
    assert r.status_code == 201, r.text
    p = r.json()
    n = int(Decimal(budget) // Decimal(price))
    assert p["planned_games"] == n
    out = client.post(f"/api/v1/pools/{p['id']}/generate").json()["pool"]
    cost = Decimal(price) * n
    assert out["games_count"] == n and Decimal(out["total_cost"]) == cost <= Decimal(budget)
    assert Decimal(out["balance"]) == Decimal(budget) - cost and 0 <= Decimal(out["balance"]) < Decimal(price)
    contribs = [Decimal(x["contribution"]) for x in out["participants"]]
    assert sum(contribs) == Decimal(budget) and len(contribs) == people
    assert max(contribs) - min(contribs) <= Decimal("0.01") * people     # só o centavo restante difere
    assert abs(sum(Decimal(x["share_percentage"]) for x in out["participants"]) - 100) < Decimal("0.01")


def test_default_scenario_is_preserved(client):
    pid, g = make(client)
    p = g["pool"]
    assert (p["total_budget"], p["participant_count"], p["ticket_price"]) == ("200.00", 10, "6.00")
    assert all(x["contribution"] == "20.00" for x in p["participants"])
    assert (p["games_count"], p["total_cost"], p["balance"]) == (33, "198.00", "2.00")
    assert g["report"]["parity_profiles"] == {"2 pares / 4 ímpares": 11, "3 pares / 3 ímpares": 11, "4 pares / 2 ímpares": 11}


def test_price_is_configurable_and_changes_game_count(client):
    for price, games in (("5", 40), ("6", 33), ("7.5", 26), ("10", 20)):
        _, g = make(client, "random", ticket_price=price)
        assert g["pool"]["games_count"] == games


def test_default_game_count_above_the_limit_is_rejected_not_silently_truncated(client):
    for budget, price in (("10000", "6"), ("1000", "3"), ("1806", "6")):
        r = client.post("/api/v1/pools", json={**BASE, "total_budget": budget, "ticket_price": price})
        assert r.status_code == 422 and "limite de 300" in r.text, (budget, r.text)
    ok = client.post("/api/v1/pools", json={**BASE, "total_budget": "10000", "n_games": 300, "strategy": {"strategy": "random"}})
    assert ok.status_code == 201 and ok.json()["planned_games"] == 300   # explícito: sobra saldo, que é informado
    assert client.post("/api/v1/pools", json={**BASE, "total_budget": "1800"}).status_code == 201   # 300 exatos


def _pdf_pages(data: bytes) -> list[str]:
    pages = []
    for raw in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            content = zlib.decompress(raw).decode("latin-1")
        except zlib.error:
            continue
        pages.append("\n".join(re.sub(r"\\(.)", r"\1", m.group(1)) for m in re.finditer(r"\(((?:\\.|[^\\)])*)\) Tj", content)))
    return pages


@pytest.mark.parametrize("n_games,budget,people", [(33, "200", 10), (300, "1800", 100), (12, "100", 3)])
def test_pdf_notes_block_is_never_split_across_pages(client, n_games, budget, people):
    """Regressão: uma linha órfã do último aviso ficava sozinha numa página extra."""
    pid, _ = make(client, "random", total_budget=budget, n_games=n_games, participant_count=people)
    pages = _pdf_pages(client.get(f"/api/v1/pools/{pid}/export?format=pdf").content)
    holder = [p for p in pages if "Como interpretar" in p]
    assert len(holder) == 1
    assert "confirme-o na Caixa antes de qualquer compra" in holder[0]       # último aviso na mesma página do título
    assert "Os sorteios s" in holder[0]                                       # e o primeiro também
    assert all(p.strip() for p in pages)                                       # nenhuma página vazia
