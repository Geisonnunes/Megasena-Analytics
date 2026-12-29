from enum import Enum

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings, parse_windows
from app.db import get_db
from app.schemas.statistics import CoocResponse, DelayResponse, FrequencyResponse
from app.services import statistics_service as svc
from app.statistics import cooccurrence as co
from app.statistics import distributions as dist
from app.statistics import evolution as evo
from app.statistics.frequency import number_frequency
from app.statistics.inference import uniformity_test

router = APIRouter(prefix="/api/v1/statistics", tags=["statistics"])


class Scope:
    def __init__(
        self,
        window: int | None = Query(None, ge=1, description="Últimos N concursos (padrão: histórico completo)"),
        end_contest: int | None = Query(None, ge=1, description="Considera só concursos <= este (reprodutibilidade)"),
    ):
        self.window, self.end_contest = window, end_contest


def _draws(db: Session, s: Scope):
    try:
        return svc.scope(db, s.window, s.end_contest)
    except svc.NoDataError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/frequency", response_model=FrequencyResponse)
def frequency(
    s: Scope = Depends(), ci_level: float = Query(0.95, gt=0.5, lt=1), db: Session = Depends(get_db)
):
    draws = _draws(db, s)
    items = number_frequency(draws, ci_level)
    counts = np.array([r["occurrences"] for r in items])
    return {"meta": svc.meta(draws), "ci_level": ci_level, "items": items, "notes": svc.NOTES[:1],
            "uniformity_test": uniformity_test(counts, len(draws))}


@router.get("/delays", response_model=DelayResponse)
def delays(s: Scope = Depends(), db: Session = Depends(get_db)):
    draws = _draws(db, s)
    items = sorted(number_frequency(draws), key=lambda r: (-r["current_delay"], r["number"]))
    return {"meta": svc.meta(draws), "items": items, "notes": svc.NOTES[:1]}


@router.get("/distribution")
def distribution(s: Scope = Depends(), db: Session = Depends(get_db)):
    draws = _draws(db, s)
    return {
        "meta": svc.meta(draws),
        "parity": dist.parity_distribution(draws), "ranges": dist.range_distribution(draws),
        "sum": dist.sum_distribution(draws), "repetitions": dist.repetition_distribution(draws),
        "notes": svc.NOTES[:1] + svc.NOTES[3:],
    }


class SortBy(str, Enum):
    occurrences = "occurrences"
    p_value = "p_value"
    observed_over_expected = "observed_over_expected"


def _cooc(table, draws, size: int, limit: int, sort: SortBy, desc: bool, number: int | None, nums: list[int | None]):
    combos = table["combos"]
    given = [x for x in nums if x is not None]
    if given:
        if len(given) != size or len(set(given)) != size or not all(1 <= x <= 60 for x in given):
            raise HTTPException(422, f"informe {size} dezenas distintas entre 1 e 60 (ou nenhuma)")
        given = sorted(given)
        mask = (combos == np.array(given)).all(axis=1)
    elif number is not None:
        mask = (combos == number).any(axis=1)
    else:
        mask = np.ones(len(combos), bool)
    idx = np.flatnonzero(mask)
    key = {"occurrences": table["counts"], "p_value": table["p_value"],
           "observed_over_expected": table["counts"]}[sort.value][idx]
    order = np.argsort(-key if desc else key, kind="stable")
    sel = idx[order][:limit]
    return {
        "meta": svc.meta(draws), "total_combinations": int(mask.sum()), "returned": len(sel),
        "multiple_testing": co.multiple_testing_summary(table),
        "items": co.table_rows(table, sel),
        "temporal": co.temporal_distribution(draws, given) if given else None,
        "notes": svc.NOTES[:2],
    }


@router.get("/pairs", response_model=CoocResponse)
def pairs(
    s: Scope = Depends(), limit: int = Query(50, ge=1, le=2000), sort: SortBy = SortBy.occurrences,
    desc: bool = True, number: int | None = Query(None, ge=1, le=60, description="Só pares que contêm a dezena"),
    a: int | None = None, b: int | None = None, db: Session = Depends(get_db),
):
    draws = _draws(db, s)
    return _cooc(co.pair_table(draws), draws, 2, limit, sort, desc, number, [a, b])


@router.get("/triples", response_model=CoocResponse)
def triples(
    s: Scope = Depends(), limit: int = Query(50, ge=1, le=2000), sort: SortBy = SortBy.occurrences,
    desc: bool = True, number: int | None = Query(None, ge=1, le=60, description="Só trios que contêm a dezena"),
    a: int | None = None, b: int | None = None, c: int | None = None, db: Session = Depends(get_db),
):
    draws = _draws(db, s)
    return _cooc(co.triple_table(draws), draws, 3, limit, sort, desc, number, [a, b, c])


@router.get("/evolution")
def evolution(
    s: Scope = Depends(), number: int | None = Query(None, ge=1, le=60, description="Dezena para a frequência acumulada"),
    points: int = Query(120, ge=10, le=500), sum_window: int = Query(100, ge=10, le=1000),
    db: Session = Depends(get_db),
):
    draws = _draws(db, s)
    return {
        "meta": svc.meta(draws), "number": number,
        "cumulative_frequency": evo.cumulative_frequency(draws, number, points) if number else None,
        "rolling_sum": evo.rolling_sum(draws, sum_window, points),
        "notes": svc.NOTES[:1],
    }


@router.get("/summary")
def summary(
    s: Scope = Depends(), windows: str | None = Query(None, description="Ex.: 50,100,500 (padrão: STATS_WINDOWS)"),
    mc_sims: int = Query(0, ge=0, le=5000, description="Simulações Monte Carlo para o teste de uniformidade"),
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
):
    try:
        ws = parse_windows(windows or settings.stats_windows)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return svc.summary(_draws(db, s), ws, mc_sims=mc_sims)
