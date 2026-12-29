"""Motor de backtesting cronológico.

Desenho (detalhes em docs/backtesting-methodology.md):

- Estratégias sem histórico (as cinco do gerador): cada seed gera uma carteira ANTES do primeiro concurso avaliado,
  sem ver nenhum sorteio, e a mantém fixa em todos os concursos.
- Controles históricos: os jogos são refeitos a cada concurso t, só com os concursos anteriores a t.
- Referência: carteiras aleatórias com a mesma quantidade de jogos, nos mesmos concursos.
- Unidade estatística = CONCURSO. Mais seeds reduzem o ruído da geração dos jogos, mas o histórico é um só; tratar
  seeds como amostras independentes fabricaria significância. O erro-padrão soma ainda o que varia ENTRE carteiras
  além do ruído do sorteio (dois fatores cruzados, concurso e carteira): sem isso, se os sorteios não forem
  perfeitamente uniformes, a sorte de uma carteira pareceria mérito da estratégia.
"""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from math import comb

import numpy as np
from scipy import stats

from app.backtesting.history import POOL_SIZE, RANKINGS, play, random_patterns
from app.optimizer import STRATEGIES, OptimizerParams, generate_games
from app.optimizer.metrics import incidence
from app.statistics.dataset import Draws
from app.statistics.inference import benjamini_hochberg, bonferroni

OPTIMIZED_KEYS = ("diversified", "coverage", "hybrid")  # as que custam ~1 s por carteira
HISTORY_KEYS = ("frequent", "delayed")
STRATEGY_KEYS = (*STRATEGIES, *HISTORY_KEYS)
LABELS = {**{k: s.label for k, s in STRATEGIES.items()}, "frequent": "Mais frequentes", "delayed": "Mais atrasadas"}
# Identificadores fixos: o resultado de uma estratégia não depende de quais outras foram escolhidas.
_STREAM = {"random": 0, "balanced": 1, "diversified": 2, "coverage": 3, "hybrid": 4, "frequent": 5, "delayed": 6, "reference": 99}

MIN_HISTORY = 100
MIN_CONTESTS = 30
MIN_EVENTS = 30  # quadras esperadas para que o teste sobre a taxa de quadras faça sentido
ALPHA = 0.05
Z95 = float(stats.norm.ppf(0.975))
Z80 = float(stats.norm.ppf(0.80))
HIT_PROBS = [comb(6, k) * comb(54, 6 - k) / comb(60, 6) for k in range(7)]
MEAN_HITS = 0.6
QUADRA_RATE = sum(HIT_PROBS[4:])
PERFORMANCE = ("mean_hits", "quadra_rate")  # esperança idêntica para qualquer carteira
METRICS = (*PERFORMANCE, "best_hit")        # best_hit depende da organização do conjunto

Progress = Callable[[float], None]


@dataclass(frozen=True)
class BacktestParams:
    strategies: tuple[str, ...]
    n_games: int
    seeds: int
    reference_sims: int
    base_seed: int
    start_contest: int
    end_contest: int

    def __post_init__(self):
        if not self.strategies or len(set(self.strategies)) != len(self.strategies):
            raise ValueError("informe ao menos uma estratégia, sem repetição")
        unknown = [s for s in self.strategies if s not in STRATEGY_KEYS]
        if unknown:
            raise ValueError(f"estratégia desconhecida: {unknown[0]}")
        if self.n_games < 1 or self.seeds < 2 or self.reference_sims < 2:
            raise ValueError("são necessários ao menos 1 jogo, 2 seeds e 2 carteiras de referência")


@dataclass
class _Played:
    """Acertos agregados de várias carteiras. `*_t`: média por concurso; `runs`: um registro por carteira."""

    by_contest: dict[str, np.ndarray]
    portfolio_var: dict[str, float]  # variância da média devida à escolha das carteiras, além do ruído dos sorteios
    runs: list[dict]
    histogram: np.ndarray


def derive_seed(base_seed: int, stream: str, i: int) -> int:
    return int(np.random.SeedSequence([base_seed, _STREAM[stream], i]).generate_state(1)[0])


def _window(draws: Draws, p: BacktestParams) -> tuple[int, int]:
    a = int(np.searchsorted(draws.contest_numbers, p.start_contest, side="left"))
    b = int(np.searchsorted(draws.contest_numbers, p.end_contest, side="right"))
    if a < MIN_HISTORY:
        raise ValueError(f"o primeiro concurso avaliado precisa de ao menos {MIN_HISTORY} concursos anteriores")
    if b - a < MIN_CONTESTS:
        raise ValueError(f"o período precisa ter ao menos {MIN_CONTESTS} concursos")
    return a, b


def _aggregate(hit_iter, prizes: np.ndarray, n_contests: int) -> _Played:
    """Consome (seed, acertos[jogos, concursos]) sem guardar as matrizes na memória."""
    sums = {k: np.zeros(n_contests) for k in METRICS}
    noise = dict.fromkeys(METRICS, 0.0)
    hist = np.zeros(7, dtype=np.int64)
    runs: list[dict] = []
    for seed, hits in hit_iter:
        n4, n5, n6 = ((hits == k).sum(axis=0) for k in (4, 5, 6))
        prized = n4 + n5 + n6
        per_contest = {"mean_hits": hits.mean(axis=0, dtype=float), "quadra_rate": prized / len(hits),
                       "best_hit": hits.max(axis=0).astype(float)}
        for k, x in per_contest.items():
            sums[k] += x
            noise[k] += float(x.var(ddof=1)) / n_contests
        hist += np.bincount(hits.ravel().astype(np.int64), minlength=7)
        runs.append({
            "seed": seed, **{k: float(x.mean()) for k, x in per_contest.items()},
            "sd_total_hits": float(hits.sum(axis=0).std(ddof=1)),
            "quadras": int(n4.sum()), "quinas": int(n5.sum()), "senas": int(n6.sum()),
            "contests_with_prize": int((prized > 0).sum()),
            "prize_cents": int((n4 * prizes[:, 0] + n5 * prizes[:, 1]).sum()),
            "unpriced_hits": int((n4 * (prizes[:, 0] == 0) + n5 * (prizes[:, 1] == 0)).sum()),
        })
    s = len(runs)
    extra = {k: max(0.0, float(np.var([r[k] for r in runs], ddof=1)) - noise[k] / s) / s for k in METRICS}
    return _Played({k: x / s for k, x in sums.items()}, extra, runs, hist)


def summarize(xs: list[float]) -> dict:
    a = np.asarray(xs, float)
    return {"mean": float(a.mean()), "sd": float(a.std(ddof=1)), "min": float(a.min()), "max": float(a.max())}


def compare(strategy_t: np.ndarray, reference_t: np.ndarray, portfolio_var: float = 0.0, testable: bool = True) -> dict:
    """Diferença pareada por concurso: IC de 95%, valor-p e menor diferença detectável (poder de 80%)."""
    d = strategy_t - reference_t
    n = len(d)
    se = float(np.sqrt(d.var(ddof=1) / n + portfolio_var))
    diff = float(d.mean())
    half = float(stats.t.ppf(0.975, n - 1)) * se
    p = float(2 * stats.t.sf(abs(diff) / se, n - 1)) if testable and se > 1e-12 else None
    return {"strategy": float(strategy_t.mean()), "reference": float(reference_t.mean()), "diff": diff,
            "ci_low": diff - half, "ci_high": diff + half, "p_value": p, "mde": (Z95 + Z80) * se}


def _evolution(d: np.ndarray, contests: np.ndarray, portfolio_var: float, points: int = 120) -> list[dict]:
    k = np.unique(np.linspace(min(MIN_CONTESTS, len(d)), len(d), points).astype(int))
    cum, var = np.cumsum(d), float(d.var(ddof=1))
    return [{"contest": int(contests[i - 1]), "n_contests": int(i), "diff": float(cum[i - 1] / i),
             "band": Z95 * float(np.sqrt(var / i + portfolio_var))} for i in k]


def fingerprint(draws: Draws) -> str:
    h = hashlib.sha256()
    h.update(draws.contest_numbers.astype("<i8").tobytes())
    h.update(draws.numbers.astype("<i8").tobytes())
    return h.hexdigest()


def run_backtest(draws: Draws, prizes_cents: np.ndarray, p: BacktestParams, on_progress: Progress = lambda f: None) -> dict:
    """Executa a simulação. `prizes_cents` tem shape (len(draws), 2): prêmio da quadra e da quina, em centavos."""
    if len(prizes_cents) != len(draws):
        raise ValueError("prêmios e sorteios com tamanhos diferentes")
    a, b = _window(draws, p)
    used = draws._slice(slice(0, b))  # nada depois do fim do período entra na conta
    m = used.matrix()
    window = m[a:].T.astype(np.float32)
    prizes = np.asarray(prizes_cents[a:b], dtype=np.int64)
    n = b - a
    contests = used.contest_numbers[a:]
    games_hash = hashlib.sha256()

    cost = {k: 10 if k in OPTIMIZED_KEYS else 1 for k in p.strategies}  # peso relativo, só para o progresso
    total_cost, done = sum(cost.values()) * p.seeds + p.seeds, 0

    def fixed(stream: str, strategy: str, count: int, step: float):
        nonlocal done
        for i in range(count):
            seed = derive_seed(p.base_seed, stream, i)
            games = generate_games(OptimizerParams(n_games=p.n_games, seed=seed, strategy=strategy))
            games_hash.update(np.asarray(games, dtype="<i8").tobytes())
            yield seed, (incidence(games).astype(np.float32) @ window).astype(np.int8)
            done += step
            on_progress(min(done / total_cost, 0.99))

    def historical(strategy: str):
        nonlocal done
        ranking = RANKINGS[strategy](m, a)
        for i in range(p.seeds):
            seed = derive_seed(p.base_seed, strategy, i)
            games, hits = play(m, ranking, random_patterns(np.random.default_rng(seed), n, p.n_games), a)
            games_hash.update(np.sort(games, axis=2).astype("<i8").tobytes())
            yield seed, hits.astype(np.int8)
            done += cost[strategy]
            on_progress(min(done / total_cost, 0.99))

    ref = _aggregate(fixed("reference", "random", p.reference_sims, p.seeds / p.reference_sims), prizes, n)
    testable_quadra = p.seeds * p.n_games * n * QUADRA_RATE >= MIN_EVENTS

    results = []
    for key in p.strategies:
        it = historical(key) if key in HISTORY_KEYS else fixed(key, key, p.seeds, cost[key])
        s = _aggregate(it, prizes, n)
        results.append({
            "key": key, "label": LABELS[key], "uses_history": key in HISTORY_KEYS,
            "comparisons": {
                k: compare(s.by_contest[k], ref.by_contest[k], s.portfolio_var[k] + ref.portfolio_var[k],
                           testable_quadra if k == "quadra_rate" else True) for k in METRICS
            },
            "across_seeds": {k: summarize([r[k] for r in s.runs]) for k in (
                "mean_hits", "quadra_rate", "best_hit", "sd_total_hits", "quadras", "quinas", "senas",
                "contests_with_prize", "prize_cents", "unpriced_hits")},
            "hit_distribution": [
                {"hits": k, "games": int(s.histogram[k]), "share": float(s.histogram[k] / s.histogram.sum()),
                 "expected_share": HIT_PROBS[k]} for k in range(7)],
            "evolution": _evolution(s.by_contest["mean_hits"] - ref.by_contest["mean_hits"], contests,
                                    s.portfolio_var["mean_hits"] + ref.portfolio_var["mean_hits"]),
            "runs": s.runs,
        })

    # Uma única família de testes: estratégias x métricas de desempenho.
    tests = [r["comparisons"][k] for r in results for k in PERFORMANCE if r["comparisons"][k]["p_value"] is not None]
    pv = [t["p_value"] for t in tests]
    for t, bh, bf in zip(tests, benjamini_hochberg(pv), bonferroni(pv), strict=True):
        t["p_adjusted_bh"], t["p_adjusted_bonferroni"] = float(bh), float(bf)
    for r in results:
        r["deviation_detected"] = any(
            r["comparisons"][k].get("p_adjusted_bonferroni", 1.0) < ALPHA for k in PERFORMANCE)

    on_progress(1.0)
    return {
        "data": {"n_contests": n, "history_before_start": a, "first_contest": int(contests[0]), "last_contest": int(contests[-1]),
                 "first_date": str(used.dates[a]), "last_date": str(used.dates[-1]), "sha256": fingerprint(used)},
        "theory": {"mean_hits": MEAN_HITS, "quadra_rate": QUADRA_RATE, "hit_probs": HIT_PROBS},
        "reference": {
            "sims": p.reference_sims,
            "across_sims": {k: summarize([r[k] for r in ref.runs]) for k in (*METRICS, "sd_total_hits", "prize_cents")}},
        "strategies": results,
        "n_tests": len(tests), "alpha": ALPHA, "quadra_testable": testable_quadra, "history_pool_size": POOL_SIZE,
        "games_sha256": games_hash.hexdigest(),
    }
