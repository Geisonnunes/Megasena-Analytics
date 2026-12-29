from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db, get_session_factory
from app.models import BacktestRun
from app.schemas.backtests import BacktestCreate, BacktestOut, BacktestReport, BacktestStrategyInfo
from app.services import backtest_export, backtest_service

router = APIRouter(prefix="/api/v1/backtests", tags=["backtests"])


def _job(run_id: int) -> None:
    with get_session_factory()() as session:
        backtest_service.execute(session, run_id)


def _get(db: Session, run_id: int) -> BacktestRun:
    run = db.get(BacktestRun, run_id)
    if run is None:
        raise HTTPException(404, f"simulação {run_id} não encontrada")
    return run


@router.get("/strategies", response_model=list[BacktestStrategyInfo], summary="Estratégias e controles disponíveis")
def strategies():
    return backtest_service.strategy_catalog()


@router.post("", response_model=BacktestOut, status_code=202,
             summary="Inicia um backtesting cronológico em segundo plano (um por vez)")
def create(body: BacktestCreate, background: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        run = backtest_service.create_run(db, body)
    except backtest_service.BacktestAlreadyRunning as e:
        raise HTTPException(409, str(e)) from e
    except backtest_service.BacktestError as e:
        raise HTTPException(422, str(e)) from e
    background.add_task(_job, run.id)
    return backtest_service.run_out(run)


@router.get("", response_model=list[BacktestOut], summary="Lista simulações, da mais recente à mais antiga")
def list_runs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    runs = db.scalars(select(BacktestRun).order_by(BacktestRun.id.desc()).limit(limit).offset(offset))
    return [backtest_service.run_out(r) for r in runs]


@router.get("/{run_id}", response_model=BacktestReport, summary="Estado e relatório da simulação")
def get_run(run_id: int, db: Session = Depends(get_db)):
    return backtest_service.report(_get(db, run_id))


@router.delete("/{run_id}", status_code=204, summary="Apaga a simulação (se estiver em andamento, cancela)")
def delete(run_id: int, db: Session = Depends(get_db)):
    backtest_service.delete_run(db, _get(db, run_id))


@router.get("/{run_id}/export", summary="Exporta o relatório em PDF ou os dados por seed em CSV")
def export(run_id: int, format: Literal["csv", "pdf"] = Query("csv"), db: Session = Depends(get_db)):
    data = backtest_service.report(_get(db, run_id))
    if data.result is None:
        raise HTTPException(409, "a simulação ainda não tem resultado")
    if format == "csv":
        body, media = backtest_export.to_csv(data), "text/csv; charset=utf-8"
    else:
        body, media = backtest_export.to_pdf(data), "application/pdf"
    return Response(body, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="simulacao-{run_id}.{format}"'})
