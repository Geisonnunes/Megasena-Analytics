from itertools import combinations

import numpy as np
import pytest

from app.optimizer import ALGORITHMS, OptimizerParams, ScoreWeights, build_report, generate_games, split_by_profile, validate_games
from app.optimizer.metrics import incidence


def params(**kw):
    base = dict(n_games=33, seed=7)
    base.update(kw)
    return OptimizerParams(**base)


@pytest.mark.parametrize("alg", ALGORITHMS)
def test_games_are_valid_distinct_and_sorted(alg):
    games = generate_games(params(algorithm=alg))
    assert len(games) == 33 and len(set(games)) == 33
    for g in games:
        assert g == tuple(sorted(g)) and len(set(g)) == 6 and all(1 <= n <= 60 for n in g)
    validate_games(games)


@pytest.mark.parametrize("alg", ALGORITHMS)
def test_default_strategy_is_11_11_11(alg):
    """Estratégia inicial da especificação: 11 jogos de 3p/3i, 11 de 2p/4i e 11 de 4p/2i."""
    games = generate_games(params(algorithm=alg))
    counts: dict[int, int] = {}
    for g in games:
        ev = sum(1 for n in g if n % 2 == 0)
        counts[ev] = counts.get(ev, 0) + 1
    assert counts == {3: 11, 2: 11, 4: 11}


@pytest.mark.parametrize("alg", ALGORITHMS)
def test_same_seed_same_games_different_seed_differs(alg):
    assert generate_games(params(algorithm=alg)) == generate_games(params(algorithm=alg))
    assert generate_games(params(algorithm=alg, seed=1)) != generate_games(params(algorithm=alg, seed=2))


def test_split_by_profile_sums_to_n_and_respects_weights():
    assert split_by_profile(33, [(3, 1), (2, 1), (4, 1)]) == [11, 11, 11]
    assert split_by_profile(10, [(3, 1), (2, 1), (4, 1)]) == [4, 3, 3]
    assert split_by_profile(10, [(3, 2), (2, 1)]) == [7, 3]
    for n in range(1, 60):
        assert sum(split_by_profile(n, [(3, 1.0), (2, 0.5), (4, 2.3)])) == n


def test_metrics_match_brute_force():
    games = generate_games(params(n_games=12))
    r = build_report(games)
    inters = [len(set(a) & set(b)) for a, b in combinations(games, 2)]
    assert r.max_overlap == max(inters)
    assert r.mean_overlap == pytest.approx(sum(inters) / len(inters))
    assert r.min_hamming == 2 * (6 - max(inters))
    assert sum(r.overlap_histogram.values()) == len(inters)
    assert all(r.overlap_histogram[k] == inters.count(k) for k in range(6))
    use = [sum(1 for g in games if n in g) for n in range(1, 61)]
    assert r.usage == use and r.coverage == sum(1 for u in use if u) and sum(use) == 72
    # distância de Hamming = 2 * (6 - interseção) para vetores de incidência
    m = incidence(games)
    assert min(int(np.abs(m[i] - m[j]).sum()) for i, j in combinations(range(12), 2)) == r.min_hamming


def test_validate_games_rejects_bad_input():
    with pytest.raises(ValueError, match="duplicado"):
        validate_games([(1, 2, 3, 4, 5, 6), (6, 5, 4, 3, 2, 1)])
    with pytest.raises(ValueError, match="inválido"):
        validate_games([(1, 2, 3, 4, 5, 61)])
    with pytest.raises(ValueError, match="inválido"):
        validate_games([(0, 1, 2, 3, 4, 5)])
    with pytest.raises(ValueError, match="inválido"):
        validate_games([(1, 1, 2, 3, 4, 5)])
    with pytest.raises(ValueError, match="inválido"):
        validate_games([(1, 2, 3, 4, 5)])


def test_invalid_params_rejected():
    for bad in (dict(algorithm="magia"), dict(n_games=0), dict(profiles=((7, 1.0),)),
                dict(profiles=((3, 0.0),)), dict(profiles=((3, 1.0), (3, 2.0))),
                dict(strategy="magia"), dict(min_bands=7), dict(min_bands=-1)):
        with pytest.raises(ValueError):
            params(**bad)


def test_capacity_prevents_impossible_requests():
    # perfil 0 par / 6 ímpares só tem C(30,6) = 593.775 combinações
    with pytest.raises(ValueError, match="suficientes"):
        params(n_games=593_776, profiles=((0, 1.0),))


def test_single_profile_exhaustive_small_space_has_no_duplicates():
    games = generate_games(params(n_games=300, profiles=((6, 1.0),), algorithm="greedy"))
    assert len(set(games)) == 300 and all(all(n % 2 == 0 for n in g) for g in games)


def test_local_search_preserves_profile_and_never_worsens_objective():
    from app.optimizer.engine import _objective
    w = ScoreWeights()
    greedy = generate_games(params(algorithm="greedy", seed=3))
    local = generate_games(params(algorithm="greedy_local", seed=3))
    assert _objective(incidence(local), w) >= _objective(incidence(greedy), w) - 1e-9


def test_optimization_beats_random_on_average():
    """Referência honesta: o guloso reduz a sobreposição máxima e equilibra o uso das dezenas."""
    def mean(alg, f):
        return np.mean([f(build_report(generate_games(params(algorithm=alg, seed=s)))) for s in range(12)])
    assert mean("greedy", lambda r: r.max_overlap) < mean("random", lambda r: r.max_overlap)
    assert mean("greedy_local", lambda r: r.usage_cv) < mean("random", lambda r: r.usage_cv)
    assert mean("greedy_local", lambda r: r.coverage) >= mean("random", lambda r: r.coverage)


def test_random_baseline_overlap_matches_theory():
    """Dois jogos aleatórios de 6 em 60 têm interseção esperada 36/60 = 0,6 (hipergeométrica)."""
    vals = []
    for s in range(30):
        vals.append(build_report(generate_games(params(algorithm="random", seed=s, profiles=((3, 1.0),)))).mean_overlap)
    assert abs(np.mean(vals) - 0.6) < 0.03


def test_weights_change_the_outcome():
    only_cov = generate_games(params(weights=ScoreWeights(0, 0, 5, 0), algorithm="greedy"))
    only_ov = generate_games(params(weights=ScoreWeights(5, 0, 0, 0), algorithm="greedy"))
    assert only_cov != only_ov
