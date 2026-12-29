import numpy as np
from scipy import stats

from app.statistics.dataset import N_NUMBERS, PICKS, Draws
from app.statistics.inference import FPC, chi2_gof

BANDS = [(1, 10), (11, 20), (21, 30), (31, 40), (41, 50), (51, 60)]
SUM_EDGES = np.arange(20, 361, 20)


def parity_distribution(draws: Draws) -> dict:
    """Quantidade de pares por sorteio (0..6) vs. hipergeométrica (30 pares em 60)."""
    n = len(draws)
    evens = (draws.numbers % 2 == 0).sum(axis=1)
    obs = np.bincount(evens, minlength=PICKS + 1)
    exp_p = stats.hypergeom.pmf(np.arange(PICKS + 1), N_NUMBERS, 30, PICKS)
    return {
        "categories": [
            {"evens": k, "odds": PICKS - k, "count": int(obs[k]), "share": float(obs[k] / n) if n else None,
             "expected_share": float(exp_p[k])}
            for k in range(PICKS + 1)
        ],
        "chi2_test": chi2_gof(obs, exp_p) if n else None,
    }


def range_distribution(draws: Draws) -> dict:
    """Ocorrências por faixa de 10 dezenas. Sob uniformidade cada faixa tem 1 dezena esperada por concurso."""
    n = len(draws)
    totals = [int(((draws.numbers >= lo) & (draws.numbers <= hi)).sum()) for lo, hi in BANDS]
    return {
        "bands": [
            {"band": f"{lo:02d}-{hi:02d}", "occurrences": t, "share_of_numbers": t / (PICKS * n) if n else None,
             "expected_share": 1 / len(BANDS)}
            for (lo, hi), t in zip(BANDS, totals)
        ],
        "chi2_test": chi2_gof(totals, np.full(len(BANDS), 1 / len(BANDS)), variance_factor=FPC) if n else None,
    }


def sum_distribution(draws: Draws) -> dict:
    sums = draws.numbers.sum(axis=1)
    pop_var = PICKS * ((N_NUMBERS**2 - 1) / 12) * (N_NUMBERS - PICKS) / (N_NUMBERS - 1)
    theory = {"mean": PICKS * (N_NUMBERS + 1) / 2, "std": float(np.sqrt(pop_var))}
    if len(sums) == 0:
        return {"theoretical_uniform": theory, "n": 0}
    hist, _ = np.histogram(sums, bins=SUM_EDGES)
    return {
        "n": len(sums), "min": int(sums.min()), "max": int(sums.max()),
        "mean": float(sums.mean()), "median": float(np.median(sums)),
        "std": float(sums.std(ddof=1)) if len(sums) > 1 else None,
        "theoretical_uniform": theory,
        "histogram": [{"from": int(a), "to": int(b) - 1, "count": int(c)}
                      for a, b, c in zip(SUM_EDGES[:-1], SUM_EDGES[1:], hist)],
    }


def repetition_distribution(draws: Draws) -> dict:
    """Dezenas repetidas entre concursos consecutivos vs. hipergeométrica(60, 6, 6)."""
    m = draws.matrix()
    if len(m) < 2:
        return {"pairs_of_consecutive_contests": 0}
    shared = (m[1:] & m[:-1]).sum(axis=1)
    pairs = len(shared)
    obs = np.bincount(shared, minlength=PICKS + 1)
    exp_p = stats.hypergeom.pmf(np.arange(PICKS + 1), N_NUMBERS, PICKS, PICKS)
    return {
        "pairs_of_consecutive_contests": pairs,
        "mean_repeated": float(shared.mean()),
        "expected_mean_repeated": PICKS * PICKS / N_NUMBERS,
        "share_with_at_least_one_repeat": float((shared >= 1).mean()),
        "expected_share_with_at_least_one_repeat": float(1 - exp_p[0]),
        "categories": [
            {"repeated": k, "count": int(obs[k]), "share": float(obs[k] / pairs), "expected_share": float(exp_p[k])}
            for k in range(PICKS + 1)
        ],
        "chi2_test": chi2_gof(obs, exp_p),
    }
