"""Modelos validados de concurso. Regras duras (dezenas/data) rejeitam o registro."""
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FIRST_DRAW_DATE = date(1996, 3, 11)  # concurso 1
NUMBERS_PER_DRAW = 6
MIN_NUMBER, MAX_NUMBER = 1, 60


class PrizeTierRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    tier: int = Field(ge=1)
    winners: int = Field(ge=0)
    prize_amount: Decimal = Field(ge=0)


class ContestRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    contest_number: int = Field(gt=0)
    draw_date: date
    numbers: tuple[int, ...]
    accumulated: bool
    prize_tiers: tuple[PrizeTierRecord, ...] = ()

    @field_validator("numbers")
    @classmethod
    def _validate_numbers(cls, v: tuple[int, ...]) -> tuple[int, ...]:
        if len(v) != NUMBERS_PER_DRAW:
            raise ValueError(f"esperadas {NUMBERS_PER_DRAW} dezenas, recebidas {len(v)}")
        if len(set(v)) != len(v):
            raise ValueError(f"dezenas repetidas: {sorted(v)}")
        bad = [n for n in v if not MIN_NUMBER <= n <= MAX_NUMBER]
        if bad:
            raise ValueError(f"dezenas fora de {MIN_NUMBER}-{MAX_NUMBER}: {bad}")
        return tuple(sorted(v))

    @field_validator("draw_date")
    @classmethod
    def _validate_date(cls, v: date) -> date:
        if v < FIRST_DRAW_DATE:
            raise ValueError(f"data anterior ao primeiro sorteio ({FIRST_DRAW_DATE}): {v}")
        if v > date.today():
            raise ValueError(f"data no futuro: {v}")
        return v

    @model_validator(mode="after")
    def _unique_tiers(self) -> "ContestRecord":
        tiers = [t.tier for t in self.prize_tiers]
        if len(set(tiers)) != len(tiers):
            raise ValueError(f"faixas de premiação duplicadas: {tiers}")
        return self


def prize_warnings(record: ContestRecord) -> list[str]:
    """Inconsistências de premiação: o concurso é gravado, mas o alerta é registrado."""
    warnings: list[str] = []
    tiers = {t.tier: t for t in record.prize_tiers}
    if not tiers:
        return ["sem dados de premiação"]
    if set(tiers) != {1, 2, 3}:
        warnings.append(f"faixas esperadas 1-3, recebidas {sorted(tiers)}")
    sena = tiers.get(1)
    if sena is not None:
        if record.accumulated != (sena.winners == 0):
            warnings.append(
                f"acumulado={record.accumulated} incoerente com {sena.winners} ganhador(es) da sena"
            )
        if sena.winners > 0 and sena.prize_amount == 0:
            warnings.append("sena com ganhadores e prêmio zero")
    for t in tiers.values():
        if t.winners > 0 and t.prize_amount == 0:
            warnings.append(f"faixa {t.tier} com {t.winners} ganhador(es) e prêmio zero")
    return warnings
