from typing import Protocol

from app.schemas.contest import ContestRecord


class ContestSource(Protocol):
    """Contrato de uma fonte de resultados. Permite trocar a Caixa por outra fonte."""

    def fetch_latest(self) -> dict: ...

    def fetch_contest(self, number: int) -> dict: ...

    def parse(self, raw: dict, *, expected_number: int | None = None) -> ContestRecord:
        """Valida e normaliza o dado bruto. Levanta ContestValidationError."""
        ...
