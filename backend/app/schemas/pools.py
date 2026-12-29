from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

MAX_BUDGET = Decimal("10000")
MAX_GAMES = 300
MAX_PARTICIPANTS = 100


class ProfileIn(BaseModel):
    evens: int = Field(ge=0, le=6, description="Quantidade de dezenas pares no jogo (as demais são ímpares)")
    weight: float = Field(default=1.0, gt=0, le=1000)


class WeightsIn(BaseModel):
    """Pesos da pontuação. Campos omitidos assumem o padrão da estratégia escolhida."""
    max_overlap: float | None = Field(default=None, ge=0, le=100)
    mean_overlap: float | None = Field(default=None, ge=0, le=100)
    coverage: float | None = Field(default=None, ge=0, le=100)
    balance: float | None = Field(default=None, ge=0, le=100)
    pair_coverage: float | None = Field(default=None, ge=0, le=100)
    sq_overlap: float | None = Field(default=None, ge=0, le=100)


class StrategyIn(BaseModel):
    strategy: Literal["random", "balanced", "diversified", "coverage", "hybrid"] = Field(
        default="hybrid",
        description="aleatória | equilibrada | diversificada | cobertura | híbrida. Cada uma traz restrições, "
                    "objetivo e método próprios; os demais campos só ajustam a escolhida.",
    )
    algorithm: Literal["random", "greedy", "greedy_local"] | None = Field(
        default=None, description="Método de busca. Padrão: o da estratégia.")
    profiles: list[ProfileIn] | None = Field(
        default=None, max_length=7,
        description="Perfis de paridade. Omitido: padrão da estratégia. Lista vazia: sem controle de paridade.",
    )
    weights: WeightsIn | None = None
    min_bands: int | None = Field(default=None, ge=0, le=6, description="Mínimo de faixas de dez tocadas por jogo")
    seed: int | None = Field(default=None, ge=0, lt=2**32, description="Sem seed, uma é sorteada e registrada")
    local_iterations: int = Field(default=4000, ge=0, le=20000)


class PoolCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    total_budget: Decimal = Field(gt=0, le=MAX_BUDGET, decimal_places=2)
    ticket_price: Decimal = Field(default=Decimal("6.00"), gt=0, le=Decimal("1000"), decimal_places=2)
    participant_count: int | None = Field(default=None, ge=1, le=MAX_PARTICIPANTS)
    participant_names: list[str] | None = Field(default=None, max_length=MAX_PARTICIPANTS)
    n_games: int | None = Field(default=None, ge=1, le=MAX_GAMES, description="Padrão: o máximo que o orçamento paga")
    strategy: StrategyIn = StrategyIn()

    @model_validator(mode="after")
    def _check(self):
        names = self.participant_names
        if names is not None:
            cleaned = [n.strip() for n in names]
            if any(not n or len(n) > 120 for n in cleaned):
                raise ValueError("nomes de participantes devem ter de 1 a 120 caracteres")
            if self.participant_count not in (None, len(cleaned)):
                raise ValueError("participant_count diverge da lista de nomes")
            self.participant_names = cleaned
            self.participant_count = len(cleaned)
        elif self.participant_count is None:
            raise ValueError("informe participant_count ou participant_names")
        max_games = int(self.total_budget // self.ticket_price)
        if max_games < 1:
            raise ValueError("o orçamento não paga nenhuma aposta ao preço informado")
        if self.n_games is not None and self.n_games > max_games:
            raise ValueError(f"o orçamento paga no máximo {max_games} jogos; pedido: {self.n_games}")
        if self.n_games is None and max_games > MAX_GAMES:
            raise ValueError(
                f"o orçamento pagaria {max_games} jogos, acima do limite de {MAX_GAMES} por bolão; "
                f"informe n_games (até {MAX_GAMES}) ou divida em mais de um bolão"
            )
        return self


class GenerateIn(BaseModel):
    seed: int | None = Field(default=None, ge=0, lt=2**32, description="Nova seed; sem ela, sorteia outra")


class ParticipantOut(BaseModel):
    name: str
    contribution: Decimal
    share_percentage: Decimal


class PoolOut(BaseModel):
    id: int
    name: str
    status: str
    total_budget: Decimal
    ticket_price: Decimal
    participant_count: int
    participants: list[ParticipantOut]
    planned_games: int
    games_count: int
    total_cost: Decimal
    balance: Decimal
    strategy: dict
    created_at: datetime


class GameOut(BaseModel):
    game_number: int
    numbers: list[int]
    evens: int
    odds: int
    sum: int
    cost: Decimal


class TopOverlapOut(BaseModel):
    game_a: int
    game_b: int
    shared: int


class ReportOut(BaseModel):
    n_games: int
    usage: list[int]
    coverage: int
    mean_overlap: float
    max_overlap: int
    min_hamming: int
    mean_hamming: float
    overlap_histogram: dict[int, int]
    top_overlaps: list[TopOverlapOut]
    band_usage: list[int]
    bands_per_game: dict[int, int]
    pairs_covered: int
    pairs_total: int
    pairs_max_possible: int
    trios_covered: int
    trios_total: int
    trios_max_possible: int
    sixes_covered: int
    sixes_total: int
    parity_profiles: dict[str, int]
    usage_min: int
    usage_max: int
    usage_cv: float


class StrategyInfo(BaseModel):
    key: str
    label: str
    objective: str
    algorithm: str
    profiles: list[ProfileIn]
    weights: dict[str, float]
    min_bands: int


class PoolGames(BaseModel):
    pool: PoolOut
    games: list[GameOut]
    report: ReportOut | None
    notes: list[str]
