"""Séries de evolução temporal (calculadas aqui para que o frontend apenas desenhe)."""
import numpy as np

from app.statistics.dataset import N_NUMBERS, PICKS, Draws
from app.statistics.distributions import sum_distribution
from app.statistics.frequency import P_NUMBER
from app.statistics.inference import wilson_interval


def _sample_positions(n: int, points: int, start: int = 0) -> np.ndarray:
    """Posições (índices) espaçadas, sempre incluindo a última."""
    if n <= start:
        return np.array([], dtype=int)
    pos = np.unique(np.linspace(start, n - 1, num=min(points, n - start)).round().astype(int))
    return pos


def cumulative_frequency(draws: Draws, number: int, points: int = 120, ci_level: float = 0.95) -> list[dict]:
    """Frequência relativa acumulada da dezena até cada concurso, com IC de Wilson.

    Mostra a convergência para 0,10 conforme o histórico cresce (lei dos grandes números).
    """
    if not 1 <= number <= N_NUMBERS:
        raise ValueError("dezena fora de 1..60")
    hit = draws.matrix()[:, number - 1]
    cum = np.cumsum(hit)
    pos = _sample_positions(len(draws), points)
    n_at = pos + 1
    lo = np.empty(len(pos))
    hi = np.empty(len(pos))
    for i, (k, n) in enumerate(zip(cum[pos], n_at)):
        l, h = wilson_interval(k, int(n), ci_level)
        lo[i], hi[i] = float(l), float(h)
    return [
        {"contest": int(draws.contest_numbers[p]), "n_contests": int(n), "relative_frequency": float(c / n),
         "ci_low": float(l), "ci_high": float(h), "expected": P_NUMBER}
        for p, n, c, l, h in zip(pos, n_at, cum[pos], lo, hi)
    ]


def rolling_sum(draws: Draws, window: int = 100, points: int = 120) -> dict:
    """Média móvel da soma das dezenas, com a referência teórica e ±2 erros-padrão da média."""
    theory = sum_distribution(draws)["theoretical_uniform"]
    sums = draws.numbers.sum(axis=1).astype(float)
    n = len(sums)
    if n < window:
        return {"window": window, "theoretical_mean": theory["mean"], "standard_error": None, "points": []}
    csum = np.concatenate([[0.0], np.cumsum(sums)])
    pos = _sample_positions(n, points, start=window - 1)
    means = (csum[pos + 1] - csum[pos + 1 - window]) / window
    se = theory["std"] / np.sqrt(window)
    return {
        "window": window, "theoretical_mean": theory["mean"], "standard_error": float(se),
        "points": [{"contest": int(draws.contest_numbers[p]), "mean_sum": float(m)} for p, m in zip(pos, means)],
    }
