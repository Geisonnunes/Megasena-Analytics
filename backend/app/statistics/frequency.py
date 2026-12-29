import numpy as np

from app.statistics.dataset import N_NUMBERS, PICKS, Draws
from app.statistics.inference import wilson_interval

P_NUMBER = PICKS / N_NUMBERS  # probabilidade de uma dezena sair em um concurso: 0.1


def number_frequency(draws: Draws, ci_level: float = 0.95) -> list[dict]:
    """Frequência, última ocorrência e atraso de cada dezena.

    - relative_frequency = ocorrências / total de concursos (= percent_of_contests / 100,
      pois uma dezena sai no máximo uma vez por concurso).
    - delay = concursos transcorridos desde a última ocorrência (0 = saiu no último concurso).
      Se nunca saiu na janela, delay = tamanho da janela e never_seen = True.
    """
    n = len(draws)
    m = draws.matrix()
    counts = m.sum(axis=0)
    lo, hi = wilson_interval(counts, n, ci_level)
    rows = []
    for d in range(N_NUMBERS):
        seen = counts[d] > 0
        idx = int(np.flatnonzero(m[:, d])[-1]) if seen else None
        rel = counts[d] / n if n else float("nan")
        rows.append({
            "number": d + 1,
            "occurrences": int(counts[d]),
            "relative_frequency": float(rel),
            "percent_of_contests": float(rel * 100),
            "expected_occurrences": n * P_NUMBER,
            "z_score": float((counts[d] - n * P_NUMBER) / np.sqrt(n * P_NUMBER * (1 - P_NUMBER))) if n else 0.0,
            "ci_low": float(lo[d]), "ci_high": float(hi[d]),
            "ci_excludes_expected": bool(n and not (lo[d] <= P_NUMBER <= hi[d])),
            "last_occurrence_contest": int(draws.contest_numbers[idx]) if seen else None,
            "last_occurrence_date": str(draws.dates[idx]) if seen else None,
            "current_delay": (n - 1 - idx) if seen else n,
            "never_seen": not seen,
            "prob_absent_this_long_if_uniform": float((1 - P_NUMBER) ** ((n - 1 - idx) if seen else n)),
        })
    return rows
