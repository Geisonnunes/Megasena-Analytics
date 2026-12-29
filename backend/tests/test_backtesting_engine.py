"""Motor de backtesting: cronologia sem vazamento, força bruta, calibração sob o acaso e reprodutibilidade.
Sorteios sintéticos, usados APENAS em testes."""
from collections import Counter

import numpy as np
import pytest

from app.backtesting import STRATEGY_KEYS, BacktestParams, run_backtest
from app.backtesting import engine, history
from app.optimizer import OptimizerParams, generate_games
from app.statistics.dataset import Draws

CHEAP = ("random", "balanced", "frequent", "delayed")


def synthetic(n: int, seed: int = 0) -> Draws:
    rng = np.random.default_rng(seed)
    nums = np.sort(rng.random((n, 60)).argpartition(6, axis=1)[:, :6] + 1, axis=1)
    return Draws(np.arange(1, n + 1), np.datetime64("2000-01-01", "D") + np.arange(n) * np.timedelta64(3, "D"), nums)


def params(**kw) -> BacktestParams:
    return BacktestParams(**{**dict(strategies=CHEAP, n_games=8, seeds=3, reference_sims=10, base_seed=1,
                                    start_contest=101, end_contest=10**6), **kw})


def no_prizes(d: Draws) -> np.ndarray:
    return np.zeros((len(d), 2), dtype=np.int64)


# ---------- cronologia ----------

@pytest.mark.parametrize("key", engine.HISTORY_KEYS)
def test_ranking_equals_brute_force_with_strictly_previous_contests(key):
    d = synthetic(140)
    got = history.RANKINGS[key](d.matrix(), 100)
    for t in range(100, 140):
        past = d.numbers[:t]                                    # só concursos anteriores a t
        if key == "frequent":
            c = Counter(past.ravel().tolist())
            want = sorted(range(1, 61), key=lambda x: (-c[x], x))
        else:
            last = {x: max((i for i in range(t) if x in past[i]), default=-1) for x in range(1, 61)}
            want = sorted(range(1, 61), key=lambda x: (last[x], x))
        assert got[t - 100].tolist() == want


@pytest.mark.parametrize("key", engine.HISTORY_KEYS)
def test_changing_present_or_future_draws_never_changes_past_choices(key):
    d, other = synthetic(200, 1), synthetic(200, 2)
    t = 150
    mixed = np.vstack([d.numbers[:t], other.numbers[t:]])       # reescreve do concurso t em diante
    m1, m2 = d.matrix(), Draws(d.contest_numbers, d.dates, mixed).matrix()
    r1, r2 = (history.RANKINGS[key](m, 100) for m in (m1, m2))
    assert (r1[: t - 100 + 1] == r2[: t - 100 + 1]).all()       # inclusive a escolha feita PARA o concurso t
    assert (r1[t - 100 + 1:] != r2[t - 100 + 1:]).any()         # o teste enxerga a mudança depois dela


def test_a_leaking_ranking_would_be_caught(monkeypatch):
    """Canário: se o ranking incluísse o próprio concurso, o backtest acusaria um desvio enorme."""
    leak = lambda m, start: np.argsort(-m[start:].astype(int), axis=1, kind="stable") + 1  # noqa: E731
    d = synthetic(400)
    honest = run_backtest(d, no_prizes(d), params(strategies=("frequent",)))["strategies"][0]
    monkeypatch.setitem(engine.RANKINGS, "frequent", leak)
    leaked = run_backtest(d, no_prizes(d), params(strategies=("frequent",)))["strategies"][0]
    assert abs(honest["comparisons"]["mean_hits"]["diff"]) < 0.2
    assert leaked["comparisons"]["mean_hits"]["diff"] > 1 and leaked["deviation_detected"]


def test_contests_after_the_period_do_not_affect_the_result():
    d = synthetic(400)
    full = run_backtest(d, no_prizes(d), params(end_contest=250))
    cut = d.up_to(250)
    assert full == run_backtest(cut, no_prizes(cut), params(end_contest=250))
    assert full["data"]["last_contest"] == 250 and full["data"]["n_contests"] == 150


def test_history_free_portfolios_do_not_depend_on_draws():
    a, b = synthetic(300, 1), synthetic(300, 2)
    p = params(strategies=("random", "balanced"))
    assert run_backtest(a, no_prizes(a), p)["games_sha256"] == run_backtest(b, no_prizes(b), p)["games_sha256"]


# ---------- contagem ----------

def test_metrics_match_brute_force():
    d = synthetic(180, 3)
    prizes = np.column_stack([np.arange(180) * 100, np.arange(180) * 1000])
    prizes[150:] = 0                                            # concursos sem valor registrado
    r = run_backtest(d, prizes, params(strategies=("random",), n_games=40))["strategies"][0]
    hist = Counter()
    for run in r["runs"]:
        games = [set(g) for g in generate_games(OptimizerParams(n_games=40, seed=run["seed"], strategy="random"))]
        total = quadras = quinas = senas = prize = prized = unpriced = best_sum = 0
        for t in range(100, 180):
            hits = [len(g & set(d.numbers[t].tolist())) for g in games]
            hist.update(hits)
            total += sum(hits)
            q4, q5 = hits.count(4), hits.count(5)
            quadras, quinas, senas = quadras + q4, quinas + q5, senas + hits.count(6)
            prize += int(q4 * prizes[t, 0] + q5 * prizes[t, 1])
            unpriced += (q4 + q5) if prizes[t, 0] == 0 else 0
            prized += max(hits) >= 4
            best_sum += max(hits)
        assert run["mean_hits"] == pytest.approx(total / 80 / 40)
        assert run["best_hit"] == pytest.approx(best_sum / 80)
        assert (run["quadras"], run["quinas"], run["senas"]) == (quadras, quinas, senas)
        assert (run["prize_cents"], run["contests_with_prize"], run["unpriced_hits"]) == (prize, prized, unpriced)
    assert [x["games"] for x in r["hit_distribution"]] == [hist[k] for k in range(7)]


def test_historical_games_are_valid_distinct_and_from_the_top_of_the_ranking():
    d = synthetic(160)
    m = d.matrix()
    ranking = history.rank_frequent(m, 100)
    games, hits = history.play(m, ranking, history.random_patterns(np.random.default_rng(0), 60, 100), 100)
    for t in range(60):
        rows = {tuple(sorted(g)) for g in games[t].tolist()}
        assert len(rows) == 100 and all(len(set(g)) == 6 for g in rows)
        assert set(games[t].ravel().tolist()) <= set(ranking[t, : history.POOL_SIZE].tolist())
        assert hits[0, t] == len(set(games[t, 0].tolist()) & set(d.numbers[100 + t].tolist()))


def test_theory():
    assert sum(engine.HIT_PROBS) == pytest.approx(1)
    assert sum(k * q for k, q in enumerate(engine.HIT_PROBS)) == pytest.approx(engine.MEAN_HITS)
    assert engine.HIT_PROBS[6] == pytest.approx(1 / 50_063_860)
    assert engine.HIT_PROBS[4] == pytest.approx(1 / 2332, rel=1e-3)   # chance de quadra divulgada pela Caixa
    assert engine.HIT_PROBS[5] == pytest.approx(1 / 154_518, rel=1e-3)  # idem, quina


# ---------- inferência ----------

def test_calibration_under_chance():
    """Com sorteios uniformes, ~5% dos testes brutos rejeitam: nem alarme falso em excesso, nem teste cego."""
    raw, detected, n = Counter(), 0, 150
    for s in range(n):
        d = synthetic(400, 1000 + s)
        out = run_backtest(d, no_prizes(d), params(n_games=5, base_seed=s))["strategies"]
        for r in out:
            raw[r["key"]] += r["comparisons"]["mean_hits"]["p_value"] < 0.05
        detected += any(r["deviation_detected"] for r in out)
    for key in CHEAP:                                           # binomial(150; 0,05): 7,5 +- 4 desvios-padrão
        assert raw[key] <= 18, raw
    assert 12 <= sum(raw.values()) <= 52, raw                   # 600 testes: esperado 30
    assert detected / n <= 0.12                                 # família controlada em 5%


def test_more_seeds_do_not_manufacture_precision():
    """O intervalo vem dos concursos: multiplicar seeds não encolhe o IC como 1/raiz(seeds)."""
    d = synthetic(500)
    width = {}
    for seeds in (5, 80):
        c = run_backtest(d, no_prizes(d), params(strategies=("frequent",), seeds=seeds))["strategies"][0]["comparisons"]["mean_hits"]
        width[seeds] = c["ci_high"] - c["ci_low"]
    assert width[80] > width[5] / 2                             # 1/raiz(16) daria um quarto


def biased(n: int, seed: int) -> Draws:
    """Sorteios viciados a favor das dezenas 1 a 20 (só para teste)."""
    keys = np.random.default_rng(seed).random((n, 60)) ** (1 / np.where(np.arange(60) < 20, 1.6, 1.0))
    base = synthetic(n)
    return Draws(base.contest_numbers, base.dates, np.sort(np.argsort(-keys, axis=1)[:, :6] + 1, axis=1))


def test_real_bias_is_detected():
    """Poder: com sorteios viciados, 'mais frequentes' precisa aparecer acima do acaso."""
    d = biased(900, 0)
    r = run_backtest(d, no_prizes(d), params(strategies=("frequent",)))["strategies"][0]
    assert r["deviation_detected"] and r["comparisons"]["mean_hits"]["diff"] > 0


def test_lucky_portfolios_are_not_mistaken_for_a_good_strategy():
    """Mesmo com sorteios viciados, a aleatória não tem mérito: a variação entre carteiras entra no erro-padrão."""
    hits = 0
    for s in range(40):
        d = biased(900, s)
        r = run_backtest(d, no_prizes(d), params(strategies=("random",), seeds=10, reference_sims=50, base_seed=s))
        hits += r["strategies"][0]["comparisons"]["mean_hits"]["p_value"] < 0.05
    assert hits <= 8                                            # só com os concursos como erro, passaria de 15


def test_quadra_test_is_withheld_when_events_are_too_rare():
    d = synthetic(200)
    out = run_backtest(d, no_prizes(d), params())
    assert not out["quadra_testable"] and out["n_tests"] == len(CHEAP)
    assert all(r["comparisons"]["quadra_rate"]["p_value"] is None for r in out["strategies"])


# ---------- reprodutibilidade e validação ----------

def test_same_seed_same_result_and_independent_of_selection():
    d = synthetic(300)
    a, b = (run_backtest(d, no_prizes(d), params()) for _ in range(2))
    assert a == b
    assert run_backtest(d, no_prizes(d), params(base_seed=2))["games_sha256"] != a["games_sha256"]
    alone = run_backtest(d, no_prizes(d), params(strategies=("delayed",)))["strategies"][0]
    assert alone["runs"] == next(r for r in a["strategies"] if r["key"] == "delayed")["runs"]


def test_all_strategies_run_and_progress_is_monotonic():
    d = synthetic(160)
    seen: list[float] = []
    out = run_backtest(d, no_prizes(d), params(strategies=STRATEGY_KEYS, n_games=4, seeds=2), seen.append)
    assert [r["key"] for r in out["strategies"]] == list(STRATEGY_KEYS)
    assert seen == sorted(seen) and seen[-1] == 1.0
    for r in out["strategies"]:
        c = r["comparisons"]["mean_hits"]
        assert c["ci_low"] <= c["diff"] <= c["ci_high"] and c["mde"] > 0
        assert r["evolution"][-1]["diff"] == pytest.approx(c["diff"])
        assert sum(x["games"] for x in r["hit_distribution"]) == 4 * 2 * 60


@pytest.mark.parametrize("kw", [
    {"strategies": ()}, {"strategies": ("random", "random")}, {"strategies": ("magia",)}, {"n_games": 0}, {"seeds": 1},
])
def test_invalid_params(kw):
    with pytest.raises(ValueError):
        params(**kw)


@pytest.mark.parametrize("kw", [{"start_contest": 100}, {"start_contest": 190}, {"end_contest": 120}])
def test_invalid_period(kw):
    d = synthetic(200)
    with pytest.raises(ValueError):
        run_backtest(d, no_prizes(d), params(**kw))
