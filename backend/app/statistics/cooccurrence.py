from itertools import combinations

import numpy as np

from app.statistics.dataset import N_NUMBERS, PICKS, Draws
from app.statistics.inference import benjamini_hochberg, binom_two_sided_p, bonferroni

# Probabilidade de um subconjunto específico de tamanho k estar no sorteio: C(6,k)/C(60,k)
P_PAIR = (6 * 5) / (60 * 59)  # = 1/118
P_TRIPLE = (6 * 5 * 4) / (60 * 59 * 58)  # = 1/1711


def _finish(draws: Draws, combos: np.ndarray, counts: np.ndarray, p0: float) -> dict:
    n = len(draws)
    pv = binom_two_sided_p(counts, n, p0) if n else np.ones(len(counts))
    return {
        "n_contests": n, "p0": p0, "combos": combos, "counts": counts,
        "expected": n * p0, "p_value": pv,
        "p_bh": benjamini_hochberg(pv), "p_bonferroni": bonferroni(pv),
    }


def pair_table(draws: Draws) -> dict:
    m = draws.matrix().astype(np.int32)
    co = m.T @ m
    i, j = np.triu_indices(N_NUMBERS, k=1)
    return _finish(draws, np.column_stack([i + 1, j + 1]), co[i, j].astype(int), P_PAIR)


def triple_table(draws: Draws) -> dict:
    n = len(draws)
    code = np.zeros(0, int)
    if n:
        d0 = draws.numbers - 1
        code = np.concatenate([d0[:, a] * 3600 + d0[:, b] * 60 + d0[:, c]
                               for a, b, c in combinations(range(PICKS), 3)])
    bins = np.bincount(code, minlength=N_NUMBERS**3)
    combos = np.array([(a, b, c) for a, b, c in combinations(range(1, N_NUMBERS + 1), 3)])
    idx = (combos[:, 0] - 1) * 3600 + (combos[:, 1] - 1) * 60 + (combos[:, 2] - 1)
    return _finish(draws, combos, bins[idx].astype(int), P_TRIPLE)


def table_rows(table: dict, idx: np.ndarray) -> list[dict]:
    n, exp = table["n_contests"], table["expected"]
    out = []
    for r in idx:
        c = int(table["counts"][r])
        out.append({
            "numbers": [int(x) for x in table["combos"][r]],
            "occurrences": c,
            "relative_frequency": c / n if n else None,
            "expected_occurrences": exp,
            "observed_over_expected": c / exp if exp else None,
            "p_value": float(table["p_value"][r]),
            "p_adjusted_bh": float(table["p_bh"][r]),
            "p_adjusted_bonferroni": float(table["p_bonferroni"][r]),
        })
    return out


def multiple_testing_summary(table: dict, alpha: float = 0.05) -> dict:
    return {
        "n_tests": len(table["counts"]), "alpha": alpha,
        "significant_raw": int((table["p_value"] < alpha).sum()),
        "max_expected_false_positives_raw": alpha * len(table["counts"]),
        "note": "O teste binomial bilateral é discreto e conservador para contagens esperadas baixas (trios: ~1,8); "
                "por isso o bruto observado pode ficar abaixo do limite superior nominal.",
        "significant_bh": int((table["p_bh"] < alpha).sum()),
        "significant_bonferroni": int((table["p_bonferroni"] < alpha).sum()),
    }


def temporal_distribution(draws: Draws, numbers: list[int]) -> dict:
    """Ocorrências do conjunto de dezenas por ano, ao lado do total de concursos do ano."""
    m = draws.matrix()
    hit = m[:, [x - 1 for x in numbers]].all(axis=1)
    years = draws.dates.astype("datetime64[Y]").astype(int) + 1970
    out = []
    for y in np.unique(years):
        sel = years == y
        out.append({"year": int(y), "contests": int(sel.sum()), "occurrences": int(hit[sel].sum())})
    last = np.flatnonzero(hit)
    return {"numbers": numbers, "total_occurrences": int(hit.sum()),
            "last_occurrence_contest": int(draws.contest_numbers[last[-1]]) if len(last) else None,
            "by_year": out}
