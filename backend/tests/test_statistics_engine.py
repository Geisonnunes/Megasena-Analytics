"""Integridade dos cálculos: força bruta, valores teóricos e calibração sob o acaso."""
import statistics as pystats
from collections import Counter
from itertools import combinations
from math import comb

import numpy as np
import pytest
from scipy import stats

from app.statistics import cooccurrence as co
from app.statistics import distributions as dist
from app.statistics.dataset import DataIntegrityError, Draws
from app.statistics.frequency import number_frequency
from app.statistics.inference import (
    benjamini_hochberg, binom_two_sided_p, bonferroni, chi2_gof, compare_windows, uniformity_test, wilson_interval,
)


def make_draws(n: int, seed: int = 0, bias: dict | None = None) -> Draws:
    rng = np.random.default_rng(seed)
    w = np.ones(60)
    for k, v in (bias or {}).items():
        w[k - 1] = v
    rows = [np.sort(rng.choice(60, 6, replace=False, p=w / w.sum()) + 1) for _ in range(n)]
    dates = np.datetime64("1996-03-11") + np.arange(n) * 3
    return Draws(np.arange(1, n + 1), dates.astype("datetime64[D]"), np.array(rows))


@pytest.fixture(scope="module")
def draws():
    return make_draws(400, seed=1)


# ---------- dataset ----------
def test_matrix_roundtrip(draws):
    m = draws.matrix()
    assert m.shape == (400, 60) and (m.sum(1) == 6).all()
    for i in (0, 57, 399):
        assert list(np.flatnonzero(m[i]) + 1) == list(draws.numbers[i])


def test_draws_reject_invalid():
    ok = make_draws(3)
    with pytest.raises(DataIntegrityError):
        Draws(ok.contest_numbers, ok.dates, np.array([[1, 1, 2, 3, 4, 5]] * 3))
    with pytest.raises(DataIntegrityError):
        Draws(ok.contest_numbers, ok.dates, np.array([[1, 2, 3, 4, 5, 61]] * 3))


def test_slicing(draws):
    assert list(draws.last(5).contest_numbers) == [396, 397, 398, 399, 400]
    assert len(draws.before_last(5)) == 395
    assert list(draws.up_to(10).contest_numbers) == list(range(1, 11))
    assert len(draws.last(10_000)) == 400


# ---------- frequência / atraso ----------
def test_frequency_matches_bruteforce(draws):
    rows = number_frequency(draws)
    n = len(draws)
    for d in (1, 17, 33, 60):
        hits = [i for i in range(n) if d in draws.numbers[i]]
        r = rows[d - 1]
        assert r["occurrences"] == len(hits)
        assert r["relative_frequency"] == pytest.approx(len(hits) / n)
        assert r["percent_of_contests"] == pytest.approx(100 * len(hits) / n)
        assert r["last_occurrence_contest"] == draws.contest_numbers[hits[-1]]
        assert r["current_delay"] == n - 1 - hits[-1]
    assert sum(r["occurrences"] for r in rows) == 6 * n


def test_delay_zero_when_in_latest_and_never_seen_flag():
    base = make_draws(30, seed=3)
    last = base.numbers[-1]
    rows = number_frequency(base)
    assert all(rows[d - 1]["current_delay"] == 0 for d in last)
    tiny = Draws(np.array([1]), base.dates[:1], np.array([[1, 2, 3, 4, 5, 6]]))
    r = number_frequency(tiny)
    assert r[59]["never_seen"] and r[59]["current_delay"] == 1 and r[59]["last_occurrence_contest"] is None
    assert not r[0]["never_seen"]


def test_wilson_known_value():
    lo, hi = wilson_interval(10, 100, 0.95)
    assert (round(float(lo), 4), round(float(hi), 4)) == (0.0552, 0.1744)
    lo, hi = wilson_interval(np.array([0, 100]), 100)
    assert lo[0] == 0.0 and hi[1] == 1.0 and 0 < hi[0] < 0.05


def test_wilson_coverage_under_null():
    rng = np.random.default_rng(5)
    k = rng.binomial(300, 0.1, 4000)
    lo, hi = wilson_interval(k, 300)
    cover = ((lo <= 0.1) & (0.1 <= hi)).mean()
    assert 0.93 < cover < 0.97


# ---------- inferência ----------
def test_chi2_matches_scipy_without_pooling():
    obs = np.array([30, 25, 45, 50, 50])
    probs = np.full(5, 0.2)
    r = chi2_gof(obs, probs)
    ref = stats.chisquare(obs, obs.sum() * probs)
    assert r["chi2"] == pytest.approx(ref.statistic) and r["p_value"] == pytest.approx(ref.pvalue) and r["df"] == 4


def test_chi2_pools_small_expected_and_handles_degenerate():
    r = chi2_gof([1, 1, 1, 1, 1, 1], np.full(6, 1 / 6))  # esperado 1 cada -> tudo agrupado em 1 categoria
    assert r is None
    r = chi2_gof([1, 2, 10, 12, 20], [0.02, 0.03, 0.2, 0.25, 0.5])
    assert r["categories_after_pooling"] < 5


def test_bh_and_bonferroni_known():
    p = [0.01, 0.04, 0.03, 0.005]
    assert benjamini_hochberg(p) == pytest.approx([0.02, 0.04, 0.04, 0.02])
    assert bonferroni(p) == pytest.approx([0.04, 0.16, 0.12, 0.02])
    assert bonferroni([0.5, 0.6]).max() == 1.0
    adj = benjamini_hochberg(np.random.default_rng(0).random(500))
    assert (adj >= 0).all() and (adj <= 1).all()


def test_binom_two_sided_basic():
    n, p0 = 1000, 0.1
    assert binom_two_sided_p(100, n, p0) > 0.9
    assert binom_two_sided_p(180, n, p0) < 1e-6
    assert binom_two_sided_p(10, n, p0) < 1e-6
    assert (binom_two_sided_p(np.arange(0, 300), n, p0) <= 1).all()


# ---------- distribuições ----------
def test_parity_matches_bruteforce_and_theory(draws):
    r = dist.parity_distribution(draws)
    brute = Counter(sum(1 for x in row if x % 2 == 0) for row in draws.numbers)
    for c in r["categories"]:
        assert c["count"] == brute.get(c["evens"], 0)
    assert sum(c["expected_share"] for c in r["categories"]) == pytest.approx(1)
    exact_3_3 = comb(30, 3) * comb(30, 3) / comb(60, 6)
    assert r["categories"][3]["expected_share"] == pytest.approx(exact_3_3)


def test_ranges_sum_to_6n(draws):
    r = dist.range_distribution(draws)
    assert sum(b["occurrences"] for b in r["bands"]) == 6 * len(draws)
    first = sum(1 for row in draws.numbers for x in row if 1 <= x <= 10)
    assert r["bands"][0]["occurrences"] == first and r["bands"][0]["band"] == "01-10"
    assert r["bands"][-1]["band"] == "51-60"


def test_sum_stats_match_python_and_theory(draws):
    r = dist.sum_distribution(draws)
    sums = [int(sum(row)) for row in draws.numbers]
    assert (r["min"], r["max"]) == (min(sums), max(sums))
    assert r["mean"] == pytest.approx(pystats.mean(sums)) and r["median"] == pytest.approx(pystats.median(sums))
    assert r["std"] == pytest.approx(pystats.stdev(sums))
    assert sum(h["count"] for h in r["histogram"]) == len(sums)
    big = make_draws(20000, seed=9)
    s = big.numbers.sum(1)
    assert s.mean() == pytest.approx(r["theoretical_uniform"]["mean"], rel=0.01)
    assert s.std() == pytest.approx(r["theoretical_uniform"]["std"], rel=0.02)


def test_repetitions_match_bruteforce(draws):
    r = dist.repetition_distribution(draws)
    shared = [len(set(draws.numbers[i]) & set(draws.numbers[i - 1])) for i in range(1, len(draws))]
    brute = Counter(shared)
    assert r["pairs_of_consecutive_contests"] == len(draws) - 1
    for c in r["categories"]:
        assert c["count"] == brute.get(c["repeated"], 0)
    assert r["mean_repeated"] == pytest.approx(pystats.mean(shared))
    assert r["expected_mean_repeated"] == pytest.approx(0.6)
    assert sum(c["expected_share"] for c in r["categories"]) == pytest.approx(1)


# ---------- coocorrência ----------
def test_cooccurrence_probabilities_exact():
    assert co.P_PAIR == pytest.approx(comb(58, 4) / comb(60, 6)) and co.P_PAIR == pytest.approx(1 / 118)
    assert co.P_TRIPLE == pytest.approx(comb(57, 3) / comb(60, 6)) and co.P_TRIPLE == pytest.approx(1 / 1711)


def test_pairs_and_triples_match_bruteforce(draws):
    pt, tt = co.pair_table(draws), co.triple_table(draws)
    assert len(pt["counts"]) == comb(60, 2) and len(tt["counts"]) == comb(60, 3)
    assert pt["counts"].sum() == 15 * len(draws) and tt["counts"].sum() == 20 * len(draws)
    bp = Counter(c for row in draws.numbers for c in combinations(map(int, row), 2))
    bt = Counter(c for row in draws.numbers for c in combinations(map(int, row), 3))
    for combo, cnt in zip(pt["combos"], pt["counts"]):
        assert cnt == bp.get(tuple(map(int, combo)), 0)
    for combo, cnt in zip(tt["combos"][::37], tt["counts"][::37]):
        assert cnt == bt.get(tuple(map(int, combo)), 0)
    assert max(bt.values()) == tt["counts"].max()


def test_marginal_consistency_pairs_vs_frequency(draws):
    """Soma dos pares que contêm d = 5 × ocorrências de d."""
    pt = co.pair_table(draws)
    freq = {r["number"]: r["occurrences"] for r in number_frequency(draws)}
    for d in (1, 30, 60):
        assert pt["counts"][(pt["combos"] == d).any(axis=1)].sum() == 5 * freq[d]


def test_temporal_distribution(draws):
    pair = [int(x) for x in draws.numbers[10][:2]]
    t = co.temporal_distribution(draws, pair)
    brute = sum(1 for row in draws.numbers if set(pair) <= set(row))
    assert t["total_occurrences"] == brute == sum(y["occurrences"] for y in t["by_year"])
    assert sum(y["contests"] for y in t["by_year"]) == len(draws)


# ---------- calibração sob o acaso (o que mais importa) ----------
def test_pairs_triples_under_null_have_no_corrected_findings():
    d = make_draws(3000, seed=11)
    for table, expected_raw in ((co.pair_table(d), 1770 * 0.05), (co.triple_table(d), 34220 * 0.05)):
        s = co.multiple_testing_summary(table)
        assert s["significant_bh"] == 0 and s["significant_bonferroni"] == 0
        # p-valores bilaterais discretos são conservadores: bruto <= ~esperado
        assert s["significant_raw"] <= 1.5 * expected_raw


def test_uniformity_p_values_roughly_uniform_under_null():
    ps = []
    for seed in range(300):
        d = make_draws(200, seed=1000 + seed)
        ps.append(uniformity_test(d.matrix().sum(0), 200)["p_value"])
    ps = np.array(ps)
    assert 0.02 <= (ps < 0.05).mean() <= 0.09  # nível nominal 5% (sem a correção de 54/59 dava ~0,7%)
    assert 0.40 <= np.median(ps) <= 0.60


def test_uniformity_detects_real_bias_and_mc_agrees():
    d = make_draws(1500, seed=2, bias={7: 1.6})
    r = uniformity_test(d.matrix().sum(0), 1500, mc_sims=200, seed=1)
    assert r["p_value"] < 1e-4 and r["monte_carlo"]["p_value"] <= 0.01
    fair = make_draws(1500, seed=2)
    rf = uniformity_test(fair.matrix().sum(0), 1500, mc_sims=300, seed=1)
    assert abs(rf["p_value"] - rf["monte_carlo"]["p_value"]) < 0.25  # aproximação coerente com Monte Carlo
    again = uniformity_test(fair.matrix().sum(0), 1500, mc_sims=300, seed=1)
    assert again["monte_carlo"] == rf["monte_carlo"]  # seed reproduz


def test_window_comparison_null_and_planted_shift():
    d = make_draws(2000, seed=21)
    r, p = d.last(200), d.before_last(200)
    null = compare_windows(r.matrix().sum(0), 200, p.matrix().sum(0), 1800)
    assert null["per_number_significant_after_bh"] == [] and null["global_p_value"] > 0.01
    biased = Draws(np.arange(1, 2201), np.arange(2200).astype("datetime64[D]"),
                   np.vstack([d.numbers, make_draws(200, seed=22, bias={5: 6.0}).numbers]))
    shifted = compare_windows(biased.last(200).matrix().sum(0), 200, biased.before_last(200).matrix().sum(0), 2000)
    assert 5 in shifted["per_number_significant_after_bh"] and shifted["global_p_value"] < 1e-6
    assert compare_windows(np.zeros(60), 0, np.ones(60), 5) is None


def test_range_test_calibrated_under_null():
    ps = np.array([dist.range_distribution(make_draws(300, seed=5000 + s))["chi2_test"]["p_value"] for s in range(300)])
    assert 0.02 <= (ps < 0.05).mean() <= 0.09


def test_parity_test_calibrated_under_null():
    ps = np.array([dist.parity_distribution(make_draws(300, seed=7000 + s))["chi2_test"]["p_value"] for s in range(300)])
    assert 0.02 <= (ps < 0.05).mean() <= 0.09


def test_window_comparison_global_calibrated_under_null():
    ps = []
    for s in range(200):
        d = make_draws(700, seed=9000 + s)
        ps.append(compare_windows(d.last(100).matrix().sum(0), 100, d.before_last(100).matrix().sum(0), 600)["global_p_value"])
    ps = np.array(ps)
    assert 0.015 <= (ps < 0.05).mean() <= 0.10


# ---------- evolução e z-score ----------
def test_z_score_matches_formula(draws):
    rows = number_frequency(draws)
    n = len(draws)
    for r in rows[:5]:
        assert r["z_score"] == pytest.approx((r["occurrences"] - n * 0.1) / (n * 0.1 * 0.9) ** 0.5)
    assert sum(r["z_score"] for r in rows) == pytest.approx(0, abs=1e-6)  # soma dos desvios = 0 (Σ ocorrências = 6N)


def test_cumulative_frequency_bruteforce(draws):
    from app.statistics import evolution as evo
    pts = evo.cumulative_frequency(draws, 7, points=25)
    assert pts[-1]["contest"] == 400 and 2 <= len(pts) <= 25
    for p in pts:
        n = p["n_contests"]
        assert p["relative_frequency"] == pytest.approx(sum(1 for i in range(n) if 7 in draws.numbers[i]) / n)
        assert p["ci_low"] <= p["relative_frequency"] <= p["ci_high"]
    with pytest.raises(ValueError):
        evo.cumulative_frequency(draws, 61)


def test_rolling_sum_bruteforce_and_short_history(draws):
    from app.statistics import evolution as evo
    r = evo.rolling_sum(draws, window=50, points=30)
    assert r["theoretical_mean"] == 183.0 and r["standard_error"] == pytest.approx(40.583 / 50**0.5, rel=1e-3)
    for p in r["points"]:
        i = p["contest"] - 1
        assert p["mean_sum"] == pytest.approx(draws.numbers[i - 49:i + 1].sum(axis=1).mean())
    assert r["points"][-1]["contest"] == 400
    assert evo.rolling_sum(make_draws(10), window=50)["points"] == []
