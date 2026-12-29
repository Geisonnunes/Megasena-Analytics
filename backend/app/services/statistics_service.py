"""Orquestra o motor estatístico: resumo e recálculo persistente (tudo recalculável a partir de `contests`)."""
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.models import AnalysisRun, NumberPair, NumberStatistic, NumberTriple
from app.statistics import cooccurrence as co
from app.statistics import distributions as dist
from app.statistics.dataset import Draws, load_draws
from app.statistics.frequency import number_frequency
from app.statistics.inference import compare_windows, uniformity_test

NOTES = [
    "Os sorteios são independentes e uniformes: frequências, atrasos e coocorrências descrevem o passado e NÃO indicam probabilidade maior ou menor para o próximo sorteio.",
    "Valores-p aqui medem compatibilidade com o acaso uniforme, não 'tendência' de dezenas. Com 60 dezenas, 1.770 pares e 34.220 trios, resultados isolados 'significativos' são esperados por acaso; use as colunas ajustadas (BH/Bonferroni).",
    "Os qui-quadrados de dezenas, faixas e janelas usam correção de população finita (54/59) porque as 6 dezenas saem sem reposição; o p-valor Monte Carlo, quando presente, valida a aproximação. Repetições entre concursos consecutivos usam sobreposição de pares de sorteios (dependência fraca) e devem ser lidas como descritivas.",
    "Janelas curtas têm pouco poder estatístico e esperado baixo por categoria; categorias com esperado < 5 são agrupadas no qui-quadrado.",
]


class NoDataError(Exception):
    pass


def scope(session: Session, window: int | None = None, end_contest: int | None = None) -> Draws:
    draws = load_draws(session, end_contest)
    if window:
        draws = draws.last(window)
    if len(draws) == 0:
        raise NoDataError("sem concursos no escopo solicitado")
    return draws


def meta(draws: Draws) -> dict:
    return {
        "n_contests": len(draws),
        "first_contest": int(draws.contest_numbers[0]), "last_contest": int(draws.contest_numbers[-1]),
        "first_date": str(draws.dates[0]), "last_date": str(draws.dates[-1]),
    }


def summary(draws: Draws, windows: list[int], ci_level: float = 0.95, mc_sims: int = 0, seed: int = 0) -> dict:
    n = len(draws)
    freq = number_frequency(draws, ci_level)
    counts = np.array([r["occurrences"] for r in freq])
    by_window = {}
    for w in windows:
        if w >= n:
            continue
        wd = draws.last(w)
        wf = number_frequency(wd, ci_level)
        wc = np.array([r["occurrences"] for r in wf])
        by_window[str(w)] = {
            "n_contests": w, "uniformity_test": uniformity_test(wc, w),
            "ci_excludes_expected_count": sum(r["ci_excludes_expected"] for r in wf),
        }
    comparisons = {}
    for w in windows:
        if w >= n:
            continue
        recent, prior = draws.last(w), draws.before_last(w)
        cmp = compare_windows(recent.matrix().sum(0), len(recent), prior.matrix().sum(0), len(prior))
        cmp.pop("per_number")  # detalhe por dezena fica fora do resumo
        comparisons[f"last_{w}_vs_previous"] = cmp
    pairs, triples = co.pair_table(draws), co.triple_table(draws)
    by_occ = sorted(freq, key=lambda r: (-r["occurrences"], r["number"]))
    by_delay = sorted(freq, key=lambda r: (-r["current_delay"], r["number"]))
    slim = lambda r: {k: r[k] for k in ("number", "occurrences", "current_delay")}  # noqa: E731
    return {
        "meta": meta(draws), "notes": NOTES, "ci_level": ci_level,
        "uniformity_test": uniformity_test(counts, n, mc_sims=mc_sims, seed=seed),
        "ci_excludes_expected_count": sum(r["ci_excludes_expected"] for r in freq),
        "ci_excludes_expected_expected_by_chance": round(60 * (1 - ci_level), 2),
        "most_frequent": [slim(r) for r in by_occ[:5]], "least_frequent": [slim(r) for r in by_occ[-5:]],
        "longest_delays": [slim(r) for r in by_delay[:5]],
        "windows": by_window, "window_comparisons": comparisons,
        "distribution_tests": {
            "parity": dist.parity_distribution(draws)["chi2_test"],
            "ranges": dist.range_distribution(draws)["chi2_test"],
            "repetitions": dist.repetition_distribution(draws).get("chi2_test"),
        },
        "pairs_multiple_testing": co.multiple_testing_summary(pairs),
        "triples_multiple_testing": co.multiple_testing_summary(triples),
    }


def recompute(session: Session, windows: list[int], ci_level: float = 0.95, mc_sims: int = 2000, seed: int = 0) -> dict:
    """Recalcula e persiste number_statistics/pairs/triples (histórico completo) e registra a execução."""
    draws = scope(session)
    now = datetime.now(timezone.utc)
    freq = number_frequency(draws, ci_level)
    pairs, triples = co.pair_table(draws), co.triple_table(draws)
    result = summary(draws, windows, ci_level, mc_sims, seed)

    for model in (NumberStatistic, NumberPair, NumberTriple):
        session.execute(delete(model))
    session.execute(insert(NumberStatistic), [
        {"number": r["number"], "total_occurrences": r["occurrences"], "frequency_percentage": r["percent_of_contests"],
         "current_delay": r["current_delay"], "last_occurrence": r["last_occurrence_contest"], "calculated_at": now}
        for r in freq])
    session.execute(insert(NumberPair), [
        {"number_a": int(a), "number_b": int(b), "occurrence_count": int(c), "calculated_at": now}
        for (a, b), c in zip(pairs["combos"], pairs["counts"])])
    session.execute(insert(NumberTriple), [
        {"number_a": int(a), "number_b": int(b), "number_c": int(c), "occurrence_count": int(k), "calculated_at": now}
        for (a, b, c), k in zip(triples["combos"], triples["counts"])])
    session.add(AnalysisRun(
        analysis_type="full_recompute", period_start=draws.dates[0].astype(object), period_end=draws.dates[-1].astype(object),
        parameters={"windows": windows, "ci_level": ci_level, "mc_sims": mc_sims, "seed": seed,
                    "last_contest": int(draws.contest_numbers[-1])},
        results=result))
    session.commit()
    return result
