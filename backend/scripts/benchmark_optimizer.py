"""Benchmark reproduzível das cinco estratégias do gerador de bolões.

    cd backend && python -m scripts.benchmark_optimizer            # completo (~15 min)
    cd backend && python -m scripts.benchmark_optimizer --quick    # amostra pequena, para conferir o fluxo

Regras de equidade: em cada cenário todas as estratégias usam o MESMO orçamento, o MESMO preço, a MESMA
quantidade de jogos, as MESMAS seeds e são avaliadas pelas MESMAS métricas (calculadas por uma função
independente de qualquer objetivo de otimização). Nenhum dado histórico é usado.

Ressalva de interpretação: uma estratégia que otimiza uma métrica vai se sair bem nela por construção.
Os resultados medem se cada estratégia cumpre o objetivo declarado, NÃO a chance de ganhar: todo conjunto
de jogos tem o mesmo número esperado de acertos (0,6 dezenas por jogo) e a mesma chance por jogo (1 em 50.063.860).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics as st
import time
from decimal import Decimal
from pathlib import Path

from app.optimizer import STRATEGY_KEYS, OptimizerParams, build_report, generate_games

OUT = Path(__file__).resolve().parents[2] / "docs" / "optimizer-benchmark.json"
PRICE = Decimal("6.00")
SCENARIOS = {  # nome -> (orçamento, seeds)
    "padrao_33_jogos": (Decimal("200"), 100),
    "grande_100_jogos": (Decimal("600"), 30),
}
METRICS = {  # nome -> (função, "menor"/"maior" é melhor)
    "max_overlap": (lambda r: r.max_overlap, "menor"),
    "mean_overlap": (lambda r: r.mean_overlap, "menor"),
    "min_hamming": (lambda r: r.min_hamming, "maior"),
    "coverage_numbers": (lambda r: r.coverage, "maior"),
    "usage_cv": (lambda r: r.usage_cv, "menor"),
    "pairs_covered_ratio": (lambda r: r.pairs_covered / r.pairs_max_possible, "maior"),
    "trios_covered_ratio": (lambda r: r.trios_covered / r.trios_max_possible, "maior"),
}
Z = 1.96


def summary(xs: list[float]) -> dict:
    n, m = len(xs), st.fmean(xs)
    sd = st.stdev(xs) if n > 1 else 0.0
    h = Z * sd / math.sqrt(n)
    return {"mean": round(m, 4), "sd": round(sd, 4), "ci95": [round(m - h, 4), round(m + h, 4)], "min": min(xs), "max": max(xs)}


def welch(a: list[float], b: list[float]) -> dict:
    d = st.fmean(a) - st.fmean(b)
    va, vb = st.variance(a), st.variance(b)
    se = math.sqrt(va / len(a) + vb / len(b))
    pooled = math.sqrt((va + vb) / 2)
    lo, hi = d - Z * se, d + Z * se
    return {"diff": round(d, 4), "ci95": [round(lo, 4), round(hi, 4)],
            "cohen_d": round(d / pooled, 2) if pooled > 0 else None,
            "ci_excludes_zero": bool(lo > 0 or hi < 0) if se > 0 else d != 0}


def games_hash(games) -> str:
    return hashlib.sha256(json.dumps(games).encode()).hexdigest()[:16]


def run_scenario(name: str, budget: Decimal, seeds: int) -> tuple[dict, dict]:
    n_games = int(budget // PRICE)
    assert PRICE * n_games <= budget
    per: dict[str, dict[str, list[float]]] = {k: {m: [] for m in METRICS} for k in STRATEGY_KEYS}
    runtime: dict[str, list[float]] = {k: [] for k in STRATEGY_KEYS}
    hashes: dict[str, list[str]] = {k: [] for k in STRATEGY_KEYS}
    for seed in range(seeds):
        for k in STRATEGY_KEYS:
            t = time.perf_counter()
            games = generate_games(OptimizerParams(n_games=n_games, seed=seed, strategy=k))
            runtime[k].append(time.perf_counter() - t)
            assert len(games) == n_games == len(set(games))
            rep = build_report(games)
            for m, (f, _) in METRICS.items():
                per[k][m].append(float(f(rep)))
            hashes[k].append(games_hash(games))
    strategies = {
        k: {**{m: summary(v) for m, v in per[k].items()}, "runtime_s_mean": round(st.fmean(runtime[k]), 3)}
        for k in STRATEGY_KEYS
    }
    vs_random = {k: {m: welch(per[k][m], per["random"][m]) for m in METRICS} for k in STRATEGY_KEYS if k != "random"}
    # Referência aleatória: confere com a teoria (hipergeométrica / ocupação).
    n = n_games
    theory = {
        "mean_overlap": 0.6,
        "coverage_numbers": 60 * (1 - (54 / 60) ** n),
    }
    ref = {}
    for m, want in theory.items():
        s = strategies["random"][m]
        ref[m] = {"theory": round(want, 4), "observed_mean": s["mean"], "ci95": s["ci95"],
                  "theory_inside_ci": bool(s["ci95"][0] <= want <= s["ci95"][1])}
    # Pares/trios distintos esperados (jogos aleatórios independentes; aproximação por independência entre jogos).
    for key, total, per_game, label in (("pairs", 1770, 15, "pairs_covered_ratio"), ("trios", 34220, 20, "trios_covered_ratio")):
        exp = total * (1 - (1 - per_game / total) ** n)
        ratio = exp / min(per_game * n, total)
        s = strategies["random"][label]
        ref[label] = {"theory": round(ratio, 4), "observed_mean": s["mean"], "ci95": s["ci95"],
                      "theory_inside_ci": bool(s["ci95"][0] <= ratio <= s["ci95"][1])}
    result = {
        "n_games": n_games, "budget": str(budget), "ticket_price": str(PRICE), "cost": str(PRICE * n_games),
        "balance": str(budget - PRICE * n_games), "seeds": list(range(seeds)),
        "strategies": strategies, "vs_random": vs_random, "random_reference_check": ref,
    }
    return result, hashes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="poucas seeds, não grava o arquivo de docs")
    args = ap.parse_args()
    out: dict = {
        "meta": {
            "description": "Cinco estratégias comparadas com mesmo orçamento, preço, nº de jogos, seeds e métricas.",
            "ci_level": 0.95, "ci_method": "aproximação normal da média (±1,96 EP); diferenças por Welch (amostras independentes)",
            "metric_direction": {m: d + " é melhor" for m, (_, d) in METRICS.items()},
            "caveat": "Estratégias otimizam métricas de organização do conjunto; nenhuma altera a chance de acerto nem o retorno esperado.",
            "command": "cd backend && python -m scripts.benchmark_optimizer",
        },
        "scenarios": {},
    }
    all_hashes = {}
    for name, (budget, seeds) in SCENARIOS.items():
        seeds = 5 if args.quick else seeds
        t = time.perf_counter()
        res, hashes = run_scenario(name, budget, seeds)
        res["wall_time_s"] = round(time.perf_counter() - t, 1)
        out["scenarios"][name] = res
        all_hashes[name] = hashes
        print(f"{name}: {res['wall_time_s']} s", flush=True)
    # Reprodutibilidade: refaz as primeiras seeds e compara o hash dos jogos.
    repro = {}
    for name, (budget, _) in SCENARIOS.items():
        n_games = int(budget // PRICE)
        same = True
        for seed in range(3):
            for k in STRATEGY_KEYS:
                h = games_hash(generate_games(OptimizerParams(n_games=n_games, seed=seed, strategy=k)))
                same &= h == all_hashes[name][k][seed]
        repro[name] = {"seeds_rechecked": 3, "strategies": len(STRATEGY_KEYS), "identical": same}
    out["reproducibility"] = {**repro, "games_sha256_prefix": {n: {k: v[:3] for k, v in h.items()} for n, h in all_hashes.items()}}
    if args.quick:
        print(json.dumps(out["reproducibility"], indent=1)[:400])
        return
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("gravado", OUT)


if __name__ == "__main__":
    main()
