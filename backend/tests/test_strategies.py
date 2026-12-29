"""As cinco estratégias (aleatória, equilibrada, diversificada, cobertura e híbrida) como modalidades
próprias: cada uma com restrições, objetivo e método distintos, comprovados por medição."""
from functools import lru_cache
from itertools import combinations

import numpy as np
import pytest

from app.optimizer import STRATEGIES, STRATEGY_KEYS, OptimizerParams, ScoreWeights, build_report, generate_games
from app.optimizer.metrics import (
    TOTAL_PAIRS, TOTAL_SIXES, TOTAL_TRIOS, band_of, distinct_pairs, distinct_trios, hamming,
    intersection_matrix, n_bands,
)

SEEDS = range(10)


def P(strategy, seed=1, n=33, **kw):
    return OptimizerParams(n_games=n, seed=seed, strategy=strategy, **kw)


@lru_cache(maxsize=None)
def _reports(strategy, kw_items):
    return [build_report(generate_games(P(strategy, s, **dict(kw_items)))) for s in SEEDS]


def reports(strategy, **kw):
    return _reports(strategy, tuple(sorted(kw.items())))


def mean(strategy, f, **kw):
    return float(np.mean([f(r) for r in reports(strategy, **kw)]))


def evens(g):
    return sum(1 for x in g if x % 2 == 0)


def test_five_strategies_exist_and_are_documented():
    assert STRATEGY_KEYS == ("random", "balanced", "diversified", "coverage", "hybrid")
    for k in STRATEGY_KEYS:
        spec = STRATEGIES[k]
        assert spec.key == k and spec.label and len(spec.objective) > 20


@pytest.mark.parametrize("strategy", STRATEGY_KEYS)
def test_every_strategy_generates_valid_distinct_reproducible_games(strategy):
    a = generate_games(P(strategy))
    assert a == generate_games(P(strategy))                      # reprodutível
    assert a != generate_games(P(strategy, seed=2))              # seed muda o resultado
    assert len(a) == 33 and len(set(a)) == 33
    assert all(g == tuple(sorted(g)) and len(set(g)) == 6 and all(1 <= n <= 60 for n in g) for g in a)


def test_strategies_produce_different_game_sets_for_the_same_seed():
    sets = {k: tuple(generate_games(P(k))) for k in STRATEGY_KEYS}
    for a, b in combinations(STRATEGY_KEYS, 2):
        assert sets[a] != sets[b], (a, b)


def test_params_record_the_resolved_strategy_defaults():
    d = P("coverage").as_dict()
    assert d["strategy"] == "coverage" and d["algorithm"] == "greedy_local" and d["profiles"] == []
    assert d["weights"]["pair_coverage"] == 2 and d["min_bands"] == 0
    h = P("hybrid").as_dict()
    assert [p["evens"] for p in h["profiles"]] == [3, 2, 4] and h["min_bands"] == 4
    over = P("hybrid", profiles=((3, 1.0),), min_bands=2).as_dict()   # parâmetros sobrescrevem o padrão
    assert over["profiles"] == [{"evens": 3, "weight": 1.0}] and over["min_bands"] == 2


# ---- 1. Aleatória --------------------------------------------------------------------------------
def test_random_has_no_parity_or_band_control():
    seen_evens = {evens(g) for s in SEEDS for g in generate_games(P("random", s))}
    assert {0, 1, 5, 6} & seen_evens                  # perfis extremos aparecem (sem controle de paridade)
    assert any(n_bands(g) < 4 for s in SEEDS for g in generate_games(P("random", s)))  # sem controle de faixas


def test_random_matches_hypergeometric_theory():
    """Interseção esperada entre dois jogos aleatórios de 6 em 60 = 36/60 = 0,6."""
    vals = [r.mean_overlap for r in reports("random")]
    assert abs(np.mean(vals) - 0.6) < 0.03


# ---- 2. Equilibrada ------------------------------------------------------------------------------
def test_balanced_enforces_parity_profile_and_band_spread_but_does_not_optimise_overlap():
    for s in SEEDS:
        games = generate_games(P("balanced", s))
        counts = {e: sum(1 for g in games if evens(g) == e) for e in (2, 3, 4)}
        assert counts == {2: 11, 3: 11, 4: 11}
        assert all(n_bands(g) >= 4 for g in games)
    # sem otimização entre jogos: sobreposição comparável à aleatória e pior que a da diversificada
    assert mean("balanced", lambda r: r.max_overlap) > mean("diversified", lambda r: r.max_overlap) + 0.8
    assert abs(mean("balanced", lambda r: r.mean_overlap) - mean("random", lambda r: r.mean_overlap)) < 0.05


# ---- 3. Diversificada ----------------------------------------------------------------------------
def test_diversified_minimises_overlap_and_maximises_min_hamming():
    div_max = mean("diversified", lambda r: r.max_overlap)
    assert div_max < mean("random", lambda r: r.max_overlap) - 1.0
    assert div_max <= mean("coverage", lambda r: r.max_overlap) + 1e-9      # é o objetivo dela
    assert div_max == 1.0 and mean("diversified", lambda r: r.min_hamming) == 10.0   # ótimo teórico para 33 jogos
    assert all(r.overlap_histogram[2] == 0 for r in reports("diversified"))
    assert mean("diversified", lambda r: r.min_hamming) > mean("random", lambda r: r.min_hamming) + 2
    assert mean("diversified", lambda r: r.mean_overlap) < mean("random", lambda r: r.mean_overlap)
    # sem restrição de paridade: o perfil não é 11/11/11
    assert any(evens(g) not in (2, 3, 4) for s in SEEDS for g in generate_games(P("diversified", s)))


# ---- 4. Cobertura --------------------------------------------------------------------------------
def test_coverage_maximises_numbers_pairs_and_uniform_usage():
    assert all(r.coverage == 60 for r in reports("coverage"))
    assert mean("coverage", lambda r: r.pairs_covered) > mean("random", lambda r: r.pairs_covered)
    assert mean("coverage", lambda r: r.usage_cv) < mean("random", lambda r: r.usage_cv) * 0.5
    # com 33 jogos o uso uniforme tem mínimo teórico (18 dezenas x4 e 42 x3: CV = 0,1389); coverage o atinge
    assert mean("coverage", lambda r: r.usage_cv) == pytest.approx(0.13887, abs=1e-4)
    assert mean("coverage", lambda r: r.coverage) >= mean("random", lambda r: r.coverage)


# ---- 5. Híbrida ----------------------------------------------------------------------------------
def test_hybrid_combines_balanced_constraints_with_composite_objective():
    for s in SEEDS:
        games = generate_games(P("hybrid", s))
        assert {e: sum(1 for g in games if evens(g) == e) for e in (2, 3, 4)} == {2: 11, 3: 11, 4: 11}
        assert all(n_bands(g) >= 4 for g in games)          # preservadas pela busca local também
    assert mean("hybrid", lambda r: r.max_overlap) < mean("balanced", lambda r: r.max_overlap) - 0.8
    assert mean("hybrid", lambda r: r.usage_cv) < mean("balanced", lambda r: r.usage_cv) * 0.5
    assert all(r.coverage == 60 for r in reports("hybrid"))


# ---- Parâmetros configuráveis por estratégia -----------------------------------------------------
def test_parameters_are_configurable_within_each_strategy():
    only_33 = generate_games(P("balanced", profiles=((3, 1.0),)))
    assert all(evens(g) == 3 for g in only_33)
    strict = generate_games(P("balanced", min_bands=6))
    assert all(n_bands(g) == 6 for g in strict)
    reweighted = generate_games(P("diversified", weights=ScoreWeights(0.1, 0, 6, 3, 3)))
    assert reweighted != generate_games(P("diversified"))                # pesos mudam o resultado
    assert P("diversified", weights=ScoreWeights(0.1, 0, 6, 3, 3)).as_dict()["weights"]["coverage"] == 6   # e ficam registrados
    fast = generate_games(P("hybrid", local_iterations=0))      # sem busca local = só guloso
    assert fast != generate_games(P("hybrid"))


# ---- Métricas ------------------------------------------------------------------------------------
@pytest.mark.parametrize("strategy", STRATEGY_KEYS)
def test_all_metrics_match_brute_force(strategy):
    games = generate_games(P(strategy, seed=5, n=20))
    r = build_report(games)
    inters = [len(set(a) & set(b)) for a, b in combinations(games, 2)]
    assert r.n_games == 20 == len(set(games)) and r.sixes_covered == 20 and r.sixes_total == TOTAL_SIXES == 50_063_860
    use = [sum(1 for g in games if n in g) for n in range(1, 61)]
    assert r.usage == use and r.coverage == sum(1 for u in use if u)
    assert r.max_overlap == max(inters) and r.mean_overlap == pytest.approx(sum(inters) / len(inters))
    assert sum(r.overlap_histogram.values()) == len(inters) == 190
    # Hamming = 2 x (6 - interseção) para TODOS os pares, conferido contra vetores binários de 60 posições
    hams = [hamming(a, b) for a, b in combinations(games, 2)]
    assert hams == [2 * (6 - i) for i in inters]
    assert r.min_hamming == min(hams) and r.mean_hamming == pytest.approx(sum(hams) / len(hams))
    # pares e trios distintos contemplados (forma independente de contar)
    pairs = {frozenset(c) for g in games for c in combinations(g, 2)}
    trios = {frozenset(c) for g in games for c in combinations(g, 3)}
    assert r.pairs_covered == len(pairs) == distinct_pairs(games) and r.pairs_total == TOTAL_PAIRS == 1770
    assert r.trios_covered == len(trios) == distinct_trios(games) and r.trios_total == TOTAL_TRIOS == 34_220
    assert r.pairs_max_possible == 300 and r.trios_max_possible == 400
    assert r.pairs_covered <= r.pairs_max_possible and r.trios_covered <= r.trios_max_possible
    # faixas
    bu = [sum(1 for g in games for x in g if band_of(x) == b) for b in range(6)]
    assert len(r.band_usage) == 6 and r.band_usage == bu and sum(bu) == 120   # 6 faixas: 01-10 ... 51-60
    assert max(r.bands_per_game) <= 6 and band_of(60) == 5 and band_of(1) == 0 and band_of(10) == 0 and band_of(11) == 1
    assert sum(r.bands_per_game.values()) == 20
    # paridade
    assert sum(r.parity_profiles.values()) == 20
    # matriz completa de interseções
    mat = intersection_matrix(games)
    assert mat.shape == (20, 20) and all(mat[i, i] == 6 for i in range(20))
    assert all(mat[i, j] == len(set(games[i]) & set(games[j])) for i, j in combinations(range(20), 2))
    # maiores sobreposições listadas são realmente as maiores
    assert r.top_overlaps and r.top_overlaps[0]["shared"] == max(inters)
    for t in r.top_overlaps:
        assert t["shared"] == len(set(games[t["game_a"] - 1]) & set(games[t["game_b"] - 1]))


def test_coverages_are_distinct_quantities():
    """Cobertura de dezenas, de pares, de trios e de sextas são grandezas diferentes (não se confundem)."""
    r = build_report(generate_games(P("coverage")))
    assert r.coverage == 60 and r.pairs_covered < r.pairs_total and r.trios_covered < r.trios_total
    assert r.sixes_covered == 33 and r.sixes_covered / r.sixes_total < 1e-6
    assert r.pairs_covered != r.coverage != r.trios_covered


def test_overlap_one_means_hamming_ten_and_zero_means_twelve():
    assert hamming((1, 2, 3, 4, 5, 6), (1, 7, 8, 9, 10, 11)) == 10
    assert hamming((1, 2, 3, 4, 5, 6), (7, 8, 9, 10, 11, 12)) == 12
    assert hamming((1, 2, 3, 4, 5, 6), (1, 2, 3, 4, 5, 7)) == 2
    assert hamming((1, 2, 3, 4, 5, 6), (1, 2, 3, 4, 5, 6)) == 0
