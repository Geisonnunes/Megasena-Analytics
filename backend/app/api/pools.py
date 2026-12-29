import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import PoolSession
from app.schemas.pools import GenerateIn, PoolCreate, PoolGames, PoolOut, StrategyInfo
from app.services import pool_export, pool_service

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/pools", tags=["pools"])


def _get(db: Session, pool_id: int) -> PoolSession:
    pool = db.get(PoolSession, pool_id)
    if pool is None:
        raise HTTPException(404, f"bolão {pool_id} não encontrado")
    return pool


@router.get("/strategies", response_model=list[StrategyInfo], summary="Catálogo das cinco estratégias e seus padrões")
def strategies():
    return pool_service.strategy_catalog()


@router.post("", response_model=PoolOut, status_code=201, summary="Cria um bolão (ainda sem jogos)")
def create_pool(body: PoolCreate, db: Session = Depends(get_db)):
    try:
        pool = pool_service.create_pool(db, body)
    except pool_service.PoolError as e:
        raise HTTPException(422, str(e)) from e
    return pool_service.pool_out(db, pool)


@router.get("", response_model=list[PoolOut], summary="Lista bolões, do mais recente ao mais antigo")
def list_pools(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    pools = db.scalars(select(PoolSession).order_by(PoolSession.id.desc()).limit(limit).offset(offset)).all()
    return [pool_service.pool_out(db, p) for p in pools]


@router.get("/{pool_id}", response_model=PoolOut)
def get_pool(pool_id: int, db: Session = Depends(get_db)):
    return pool_service.pool_out(db, _get(db, pool_id))


@router.post(
    "/{pool_id}/generate", response_model=PoolGames,
    summary="Gera (ou regera) os jogos. A seed usada fica registrada; a mesma seed reproduz os mesmos jogos",
)
def generate(pool_id: int, body: GenerateIn | None = None, db: Session = Depends(get_db)):
    pool = _get(db, pool_id)
    try:
        pool_service.generate(db, pool, seed=body.seed if body else None)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return pool_service.pool_games(db, pool)


@router.get("/{pool_id}/games", response_model=PoolGames, summary="Jogos e relatório de diversificação")
def games(pool_id: int, db: Session = Depends(get_db)):
    return pool_service.pool_games(db, _get(db, pool_id))


@router.delete("/{pool_id}", status_code=204, summary="Apaga o bolão com seus jogos e participantes")
def delete_pool(pool_id: int, db: Session = Depends(get_db)):
    pool_service.delete_pool(db, _get(db, pool_id))


@router.get("/{pool_id}/export", summary="Exporta os jogos em CSV ou PDF")
def export(pool_id: int, format: Literal["csv", "pdf"] = Query("csv"), db: Session = Depends(get_db)):
    pool = _get(db, pool_id)
    data = pool_service.pool_games(db, pool)
    if not data.games:
        raise HTTPException(409, "o bolão ainda não tem jogos gerados")
    if format == "csv":
        body, media = pool_export.to_csv(data), "text/csv; charset=utf-8"
    else:
        body, media = pool_export.to_pdf(data), "application/pdf"
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="bolao-{pool.id}.{format}"'})
