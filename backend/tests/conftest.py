from datetime import date, timedelta

import random

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db import Base
from app.integrations.caixa import parse_caixa_contest


@pytest.fixture
def session():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as s:
        yield s
    engine.dispose()


def make_raw(number: int, numbers=None, *, accumulated=None, tiers=None, day=None) -> dict:
    """Resposta no formato da Caixa. Dados sintéticos: usados APENAS em testes."""
    numbers = numbers or random.Random(number).sample(range(1, 61), 6)
    d = day or date(1996, 3, 11) + timedelta(days=3 * (number - 1))
    sena_winners = 0 if accumulated else 1
    tiers = tiers if tiers is not None else [
        {"faixa": 1, "numeroDeGanhadores": sena_winners, "valorPremio": 1000.0 if sena_winners else 0.0},
        {"faixa": 2, "numeroDeGanhadores": 10, "valorPremio": 500.5},
        {"faixa": 3, "numeroDeGanhadores": 100, "valorPremio": 50.25},
    ]
    return {
        "numero": number,
        "dataApuracao": d.strftime("%d/%m/%Y"),
        "listaDezenas": [f"{n:02d}" for n in numbers],
        "acumulado": bool(accumulated),
        "listaRateioPremio": tiers,
    }


class FakeSource:
    """Fonte em memória que implementa ContestSource."""

    def __init__(self, raws: dict[int, dict], latest: int | None = None):
        self.raws = raws
        self.latest = latest or max(raws)
        self.fetched: list[int] = []

    def fetch_latest(self):
        return self.raws[self.latest]

    def fetch_contest(self, number):
        from app.integrations.errors import ContestNotFound
        self.fetched.append(number)
        if number not in self.raws:
            raise ContestNotFound(f"404 {number}")
        return self.raws[number]

    def parse(self, raw, *, expected_number=None):
        return parse_caixa_contest(raw, expected_number=expected_number)
