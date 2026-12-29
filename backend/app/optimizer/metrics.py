"""Métricas de diversificação de um conjunto de jogos simples (6 dezenas de 1 a 60).

Quatro "coberturas" distintas, que não devem ser confundidas:
  - dezenas: quantas das 60 aparecem em algum jogo;
  - pares:   quantos dos C(60,2)=1.770 pares de dezenas aparecem juntos em algum jogo;
  - trios:   quantos dos C(60,3)=34.220 trios aparecem juntos em algum jogo;
  - sextas:  quantas das C(60,6)=50.063.860 combinações de seis dezenas estão no bolão (= nº de jogos distintos).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations
from math import comb

import numpy as np

Game = tuple[int, ...]
TOTAL_PAIRS = comb(60, 2)    # 1.770
TOTAL_TRIOS = comb(60, 3)    # 34.220
TOTAL_SIXES = comb(60, 6)    # 50.063.860
N_BANDS = 6                  # faixas de dez: 01-10, 11-20, ..., 51-60 (as dezenas vão de 1 a 60)


def band_of(n: int) -> int:
    return (n - 1) // 10


def n_bands(game: Game) -> int:
    """Quantas faixas de dez distintas o jogo toca."""
    return len({band_of(n) for n in game})


def validate_games(games: list[Game]) -> None:
    """Falha se houver jogo inválido ou duplicado (regras obrigatórias 1 e 2)."""
    seen: set[Game] = set()
    for g in games:
        if len(g) != 6 or len(set(g)) != 6 or any(not 1 <= n <= 60 for n in g):
            raise ValueError(f"jogo inválido: {g}")
        key = tuple(sorted(g))
        if key in seen:
            raise ValueError(f"jogo duplicado: {key}")
        seen.add(key)


def incidence(games: list[Game]) -> np.ndarray:
    m = np.zeros((len(games), 60), dtype=np.int16)
    for i, g in enumerate(games):
        m[i, [n - 1 for n in g]] = 1
    return m


def intersection_matrix(games: list[Game]) -> np.ndarray:
    """Interseção (dezenas em comum) entre TODOS os pares de jogos, matriz n x n (diagonal = 6)."""
    m = incidence(games)
    return m @ m.T


def pairwise_intersections(m: np.ndarray) -> np.ndarray:
    """Interseções entre os pares distintos (vetor com n(n-1)/2 valores)."""
    inter = m @ m.T
    return inter[np.triu_indices(len(m), k=1)]


def hamming(a: Game, b: Game) -> int:
    """Distância de Hamming entre os vetores binários de 60 posições = 2 x (6 - dezenas em comum)."""
    va, vb = np.zeros(60, dtype=np.int8), np.zeros(60, dtype=np.int8)
    va[[x - 1 for x in a]] = 1
    vb[[x - 1 for x in b]] = 1
    return int(np.abs(va - vb).sum())


def distinct_pairs(games: list[Game]) -> int:
    return len({p for g in games for p in combinations(sorted(g), 2)})


def distinct_trios(games: list[Game]) -> int:
    return len({t for g in games for t in combinations(sorted(g), 3)})


@dataclass(frozen=True)
class GamesReport:
    n_games: int                       # jogos distintos
    usage: list[int]                   # vezes que cada dezena (1..60) aparece nos jogos
    coverage: int                      # dezenas distintas usadas (de 60)
    mean_overlap: float                # interseção média entre pares de jogos
    max_overlap: int                   # maior interseção entre dois jogos
    min_hamming: int                   # menor distância de Hamming entre dois jogos
    mean_hamming: float                # distância de Hamming média
    overlap_histogram: dict[int, int]  # interseção -> nº de pares (cobre TODOS os pares)
    top_overlaps: list[dict]           # pares de jogos com maior interseção (até 10)
    parity_profiles: dict[str, int]    # "3 pares / 3 ímpares" -> nº de jogos
    usage_min: int
    usage_max: int
    usage_cv: float                    # coef. de variação do uso (0 = uso uniforme)
    band_usage: list[int]              # ocorrências por faixa de dez (6 valores: 01-10 ... 51-60)
    bands_per_game: dict[int, int]     # nº de faixas tocadas -> nº de jogos
    pairs_covered: int                 # pares de dezenas distintos contemplados
    pairs_total: int                   # 1.770
    pairs_max_possible: int            # min(15 x n, 1.770)
    trios_covered: int                 # trios de dezenas distintos contemplados
    trios_total: int                   # 34.220
    trios_max_possible: int            # min(20 x n, 34.220)
    sixes_covered: int                 # combinações de 6 dezenas no bolão (= jogos distintos)
    sixes_total: int                   # 50.063.860

    def as_dict(self) -> dict:
        return asdict(self)


def build_report(games: list[Game]) -> GamesReport:
    validate_games(games)
    n = len(games)
    m = incidence(games)
    usage = m.sum(axis=0)
    inter_full = m @ m.T
    iu = np.triu_indices(n, k=1)
    inter = inter_full[iu] if n > 1 else np.array([], dtype=int)
    hist = {k: int((inter == k).sum()) for k in range(6)}
    order = np.argsort(-inter, kind="stable")[:10] if inter.size else []
    top = [
        {"game_a": int(iu[0][i]) + 1, "game_b": int(iu[1][i]) + 1, "shared": int(inter[i])}
        for i in order
    ]
    profiles: dict[str, int] = {}
    for g in games:
        ev = sum(1 for x in g if x % 2 == 0)
        key = f"{ev} pares / {6 - ev} ímpares"
        profiles[key] = profiles.get(key, 0) + 1
    band_usage = [0] * N_BANDS
    for g in games:
        for x in g:
            band_usage[band_of(x)] += 1
    per_game: dict[int, int] = {}
    for g in games:
        per_game[n_bands(g)] = per_game.get(n_bands(g), 0) + 1
    mean_use = float(usage.mean())
    mean_ov = float(inter.mean()) if inter.size else 0.0
    return GamesReport(
        n_games=n,
        usage=[int(u) for u in usage],
        coverage=int((usage > 0).sum()),
        mean_overlap=mean_ov,
        max_overlap=int(inter.max()) if inter.size else 0,
        min_hamming=int(2 * (6 - inter.max())) if inter.size else 0,
        mean_hamming=2 * (6 - mean_ov) if inter.size else 0.0,
        overlap_histogram=hist,
        top_overlaps=top,
        parity_profiles=dict(sorted(profiles.items())),
        usage_min=int(usage.min()),
        usage_max=int(usage.max()),
        usage_cv=float(usage.std() / mean_use) if mean_use else 0.0,
        band_usage=band_usage,
        bands_per_game=dict(sorted(per_game.items())),
        pairs_covered=distinct_pairs(games),
        pairs_total=TOTAL_PAIRS,
        pairs_max_possible=min(15 * n, TOTAL_PAIRS),
        trios_covered=distinct_trios(games),
        trios_total=TOTAL_TRIOS,
        trios_max_possible=min(20 * n, TOTAL_TRIOS),
        sixes_covered=n,
        sixes_total=TOTAL_SIXES,
    )
