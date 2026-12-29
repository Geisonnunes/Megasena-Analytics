from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.backtesting import OPTIMIZED_KEYS

StrategyKey = Literal["random", "balanced", "diversified", "coverage", "hybrid", "frequent", "delayed"]
MAX_GAMES = 100
MAX_WORK = 10_000  # jogos otimizados por simulação (~0,03 s cada: até uns 6 minutos)


class BacktestCreate(BaseModel):
    name: str = Field(default="Simulação", min_length=1, max_length=120)
    strategies: list[StrategyKey] = Field(
        default=["random", "balanced", "diversified", "coverage", "hybrid"], min_length=1, max_length=7,
        description="As cinco do gerador e, opcionalmente, os controles históricos `frequent` e `delayed`")
    n_games: int = Field(default=33, ge=1, le=MAX_GAMES)
    ticket_price: Decimal = Field(default=Decimal("6.00"), gt=0, le=Decimal("1000"), decimal_places=2)
    seeds: int = Field(default=20, ge=5, le=100, description="Carteiras independentes por estratégia")
    reference_sims: int = Field(default=200, ge=50, le=1000, description="Carteiras aleatórias de referência")
    base_seed: int = Field(default=2026, ge=0, lt=2**32, description="Mesma seed + mesmos dados = mesmo resultado")
    start_contest: int | None = Field(default=None, ge=1, description="Padrão: o primeiro com 100 concursos anteriores")
    end_contest: int | None = Field(default=None, ge=1, description="Padrão: o último importado")

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("o nome não pode ficar em branco")
        return v.strip()

    @model_validator(mode="after")
    def _check(self):
        if len(set(self.strategies)) != len(self.strategies):
            raise ValueError("estratégias repetidas")
        if self.start_contest and self.end_contest and self.start_contest > self.end_contest:
            raise ValueError("o concurso inicial é posterior ao final")
        heavy = sum(s in OPTIMIZED_KEYS for s in self.strategies)
        if heavy * self.seeds * self.n_games > MAX_WORK:
            raise ValueError(
                f"simulação pesada demais: com {self.n_games} jogos e {heavy} estratégia(s) otimizadora(s), "
                f"use no máximo {MAX_WORK // (heavy * self.n_games)} seeds")
        return self


class BacktestOut(BaseModel):
    id: int
    name: str
    status: Literal["running", "done", "failed"]
    progress: float
    message: str | None
    parameters: dict
    created_at: datetime


class BacktestReport(BacktestOut):
    """`result` é nulo enquanto a simulação não termina."""
    result: dict | None
    conclusion: str | None
    notes: list[str]


class BacktestStrategyInfo(BaseModel):
    key: str
    label: str
    objective: str
    uses_history: bool
