"""Seleção de jogos com cinco estratégias (modalidades) e três métodos de busca.

Estratégias (cada uma é uma combinação própria de restrições + objetivo + método; os pesos são só
parâmetros de ajuste *dentro* de cada uma):

  random       sorteio uniforme de jogos distintos; sem restrição, sem otimização (referência).
  balanced     restrições por jogo: perfil de paridade (11/11/11) e espalhamento por faixas de dez;
               dentro delas, sorteio. Não otimiza nada entre jogos.
  diversified  minimiza a sobreposição entre jogos (maior e média interseção = maximiza a distância
               de Hamming mínima). Sem restrição de paridade.
  coverage     maximiza dezenas cobertas, uso uniforme das dezenas e pares distintos cobertos.
  hybrid       restrições da equilibrada + objetivo composto (sobreposição, cobertura e equilíbrio).

Pontuação do conjunto S de n jogos (maior é melhor), usada por diversified, coverage e hybrid:

    J(S) = - w_max  * (maior interseção entre dois jogos) / 5
           - w_mean * (interseção média entre pares)      / 6
           + w_cov  * (dezenas distintas usadas)          / 60
           - w_bal  * (coeficiente de variação do uso por dezena)
           + w_pair * (pares distintos cobertos)          / min(15 n, 1770)
           - w_sq   * média de (interseção/5)^2 entre pares de jogos (penaliza interseções altas)

A distância de Hamming entre dois jogos (vetores de 60 posições) é 2 * (6 - interseção).

Restrições rígidas (nunca violadas, nem pela busca local): jogos válidos, distintos, perfil de paridade
(quando há perfis) e mínimo de faixas de dez tocadas por jogo (`min_bands`). O resultado é função
apenas dos parâmetros e da seed.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
from math import comb

import numpy as np

from app.optimizer.metrics import Game, n_bands, validate_games

ALGORITHMS = ("random", "greedy", "greedy_local")
STRATEGY_KEYS = ("random", "balanced", "diversified", "coverage", "hybrid")
EVENS = np.arange(2, 61, 2)
ODDS = np.arange(1, 60, 2)
ALL = np.arange(1, 61)
DEFAULT_PROFILES: tuple[tuple[int, float], ...] = ((3, 1.0), (2, 1.0), (4, 1.0))  # (pares, peso)
PAIR_IDX = np.array(list(combinations(range(6), 2)))  # 15 pares de posições dentro de um jogo


@dataclass(frozen=True)
class ScoreWeights:
    max_overlap: float = 3.0
    mean_overlap: float = 1.0
    coverage: float = 2.0
    balance: float = 1.0
    pair_coverage: float = 0.0
    sq_overlap: float = 0.0   # penaliza interseções altas de forma suave (média de (interseção/5)^2)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class StrategySpec:
    key: str
    label: str
    objective: str
    algorithm: str
    profiles: tuple[tuple[int, float], ...]  # () = sem controle de paridade
    weights: ScoreWeights
    min_bands: int


STRATEGIES: dict[str, StrategySpec] = {
    "random": StrategySpec(
        "random", "Aleatória", "Nenhum (referência: jogos distintos sorteados uniformemente).",
        "random", (), ScoreWeights(0, 0, 0, 0, 0), 0,
    ),
    "balanced": StrategySpec(
        "balanced", "Equilibrada",
        "Cada jogo respeita o perfil de paridade (11/11/11) e toca pelo menos 4 faixas de dez; sem otimizar entre jogos.",
        "random", DEFAULT_PROFILES, ScoreWeights(0, 0, 0, 0, 0), 4,
    ),
    "diversified": StrategySpec(
        "diversified", "Diversificada",
        "Minimizar a sobreposição entre jogos (maior e média interseção), isto é, maximizar a distância de Hamming mínima.",
        "greedy_local", (), ScoreWeights(2, 1, 0, 0, 0, 10), 0,
    ),
    "coverage": StrategySpec(
        "coverage", "Cobertura",
        "Maximizar dezenas cobertas e pares distintos cobertos, com uso uniforme das dezenas.",
        "greedy_local", (), ScoreWeights(0.5, 0, 4, 2, 2), 0,
    ),
    "hybrid": StrategySpec(
        "hybrid", "Híbrida",
        "Restrições da equilibrada (paridade e faixas) + objetivo composto: baixa sobreposição, cobertura e uso equilibrado.",
        "greedy_local", DEFAULT_PROFILES, ScoreWeights(3, 1, 2, 1, 0), 4,
    ),
}


@dataclass(frozen=True)
class OptimizerParams:
    n_games: int
    seed: int
    strategy: str = "hybrid"
    # Os campos abaixo, quando None, assumem o padrão da estratégia escolhida.
    algorithm: str | None = None
    profiles: tuple[tuple[int, float], ...] | None = None   # () = sem controle de paridade
    weights: ScoreWeights | None = None
    min_bands: int | None = None
    candidates_per_pick: int = 300
    local_iterations: int = 4000

    def __post_init__(self):
        if self.strategy not in STRATEGY_KEYS:
            raise ValueError(f"estratégia desconhecida: {self.strategy}")
        spec = STRATEGIES[self.strategy]
        for name, default in (("algorithm", spec.algorithm), ("profiles", spec.profiles),
                              ("weights", spec.weights), ("min_bands", spec.min_bands)):
            if getattr(self, name) is None:
                object.__setattr__(self, name, default)
        if self.algorithm not in ALGORITHMS:
            raise ValueError(f"algoritmo desconhecido: {self.algorithm}")
        if self.n_games < 1:
            raise ValueError("n_games deve ser >= 1")
        if any(not 0 <= e <= 6 or w <= 0 for e, w in self.profiles):
            raise ValueError("perfis inválidos: pares em 0..6 e peso > 0")
        if len({e for e, _ in self.profiles}) != len(self.profiles):
            raise ValueError("perfis repetidos")
        if not 0 <= self.min_bands <= 6:
            raise ValueError("min_bands deve estar entre 0 e 6")
        if self.n_games > capacity(self.profiles):
            raise ValueError("não há combinações distintas suficientes para os perfis pedidos")

    def as_dict(self) -> dict:
        return {
            "strategy": self.strategy, "n_games": self.n_games, "seed": self.seed, "algorithm": self.algorithm,
            "profiles": [{"evens": e, "weight": w} for e, w in self.profiles],
            "weights": self.weights.as_dict(), "min_bands": self.min_bands,
            "candidates_per_pick": self.candidates_per_pick, "local_iterations": self.local_iterations,
        }


def capacity(profiles) -> int:
    if not profiles:
        return comb(60, 6)
    return sum(comb(30, e) * comb(30, 6 - e) for e, _ in profiles)


def split_by_profile(n_games: int, profiles) -> list[int]:
    """Reparte n jogos entre perfis proporcionalmente aos pesos (maiores restos; empate: ordem dada)."""
    total = sum(w for _, w in profiles)
    raw = [n_games * w / total for _, w in profiles]
    counts = [int(x) for x in raw]
    order = sorted(range(len(raw)), key=lambda i: (-(raw[i] - counts[i]), i))
    for i in order[: n_games - sum(counts)]:
        counts[i] += 1
    return counts


def _random_game(rng: np.random.Generator, evens: int | None, min_bands: int) -> Game:
    for _ in range(2000):
        if evens is None:
            g = rng.choice(ALL, size=6, replace=False)
        else:
            e = rng.choice(EVENS, size=evens, replace=False) if evens else np.array([], dtype=int)
            o = rng.choice(ODDS, size=6 - evens, replace=False) if evens < 6 else np.array([], dtype=int)
            g = np.concatenate([e, o])
        game = tuple(sorted(int(x) for x in g))
        if n_bands(game) >= min_bands:
            return game
    raise ValueError("não foi possível satisfazer min_bands com o perfil de paridade pedido")


def _quota_sequence(n_games: int, profiles) -> list[int | None]:
    """Perfil de cada jogo, intercalado (round-robin) para nenhum perfil monopolizar as primeiras escolhas."""
    if not profiles:
        return [None] * n_games
    left = split_by_profile(n_games, profiles)
    seq: list[int | None] = []
    while sum(left):
        for i, (evens, _) in enumerate(profiles):
            if left[i]:
                seq.append(evens)
                left[i] -= 1
    return seq


def _pairs_of(g: Game) -> np.ndarray:
    a = np.array(g) - 1
    return np.stack([a[PAIR_IDX[:, 0]], a[PAIR_IDX[:, 1]]], axis=1)


def _objective(m: np.ndarray, w: ScoreWeights) -> float:
    n = len(m)
    usage = m.sum(axis=0)
    cov = float((usage > 0).sum()) / 60
    mean_use = usage.mean()
    cv = float(usage.std() / mean_use) if mean_use else 0.0
    if n > 1:
        inter = (m @ m.T)[np.triu_indices(n, k=1)]
        mx, mean = float(inter.max()) / 5, float(inter.mean()) / 6
        sq = float(((inter / 5.0) ** 2).mean())
    else:
        mx = mean = sq = 0.0
    score = (-w.max_overlap * mx - w.mean_overlap * mean - w.sq_overlap * sq
             + w.coverage * cov - w.balance * cv)
    if w.pair_coverage:
        co = m.T @ m
        pairs = int((np.triu(co, k=1) > 0).sum())
        score += w.pair_coverage * pairs / min(15 * n, 1770)
    return score


def _row(g: Game) -> np.ndarray:
    r = np.zeros(60, dtype=np.int16)
    r[[x - 1 for x in g]] = 1
    return r


def _greedy(p: OptimizerParams, rng: np.random.Generator) -> list[Game]:
    seq = _quota_sequence(p.n_games, p.profiles)
    chosen: list[Game] = []
    seen: set[Game] = set()
    m = np.zeros((p.n_games, 60), dtype=np.int16)
    covered = np.zeros((60, 60), dtype=bool)
    target_use = max(p.n_games * 6 / 60, 1e-9)
    w = p.weights
    for idx, evens in enumerate(seq):
        cands: list[Game] = []
        guard = 0
        while len(cands) < p.candidates_per_pick and guard < p.candidates_per_pick * 20:
            g = _random_game(rng, evens, p.min_bands)
            guard += 1
            if g not in seen and g not in cands:
                cands.append(g)
        if not cands:
            raise RuntimeError("não foi possível encontrar jogo inédito para o perfil pedido")
        if idx == 0:
            best = cands[0]
        else:
            cm = np.stack([_row(g) for g in cands])               # candidatos x 60
            inter = cm @ m[:idx].T                                 # candidatos x já escolhidos
            usage = m[:idx].sum(axis=0)
            new_cov = (cm * (usage == 0)).sum(axis=1)
            load = (cm * usage).sum(axis=1) / 6 / target_use
            score = (
                -w.max_overlap * inter.max(axis=1) / 5
                - w.mean_overlap * inter.mean(axis=1) / 6
                - w.sq_overlap * ((inter / 5.0) ** 2).mean(axis=1)
                + w.coverage * new_cov / 6
                - w.balance * load
            )
            if w.pair_coverage:
                new_pairs = np.array([(~covered[tuple(_pairs_of(g).T)]).sum() for g in cands])
                score = score + w.pair_coverage * new_pairs / 15
            best = cands[int(np.argmax(score))]   # empate: primeiro candidato (determinístico)
        chosen.append(best)
        seen.add(best)
        m[idx] = _row(best)
        pr = _pairs_of(best)
        covered[pr[:, 0], pr[:, 1]] = True
    return chosen


def _local_search(games: list[Game], p: OptimizerParams, rng: np.random.Generator) -> list[Game]:
    games = list(games)
    m = np.stack([_row(g) for g in games])
    seen = set(games)
    best = _objective(m, p.weights)
    for _ in range(p.local_iterations):
        i = int(rng.integers(len(games)))
        g = games[i]
        pos = int(rng.integers(6))
        old = g[pos]
        if p.profiles:                                  # mesma paridade: o perfil é preservado
            pool = EVENS if old % 2 == 0 else ODDS
        else:
            pool = ALL
        new = int(rng.choice(pool))
        if new in g:
            continue
        cand = tuple(sorted(new if x == old else x for x in g))
        if cand in seen or n_bands(cand) < p.min_bands:
            continue
        m[i, old - 1], m[i, new - 1] = 0, 1
        score = _objective(m, p.weights)
        if score > best + 1e-12:
            best = score
            seen.discard(g)
            seen.add(cand)
            games[i] = cand
        else:
            m[i, old - 1], m[i, new - 1] = 1, 0
    return games


def _random_only(p: OptimizerParams, rng: np.random.Generator) -> list[Game]:
    out: list[Game] = []
    seen: set[Game] = set()
    for evens in _quota_sequence(p.n_games, p.profiles):
        while True:
            g = _random_game(rng, evens, p.min_bands)
            if g not in seen:
                seen.add(g)
                out.append(g)
                break
    return out


def generate_games(p: OptimizerParams) -> list[Game]:
    """Gera p.n_games jogos válidos e distintos. Determinístico dada a seed."""
    rng = np.random.default_rng(p.seed)
    games = _random_only(p, rng) if p.algorithm == "random" else _greedy(p, rng)
    if p.algorithm == "greedy_local":
        games = _local_search(games, p, rng)
    validate_games(games)
    return sorted(games)
