from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Contest, DrawnNumber

N_NUMBERS = 60
PICKS = 6


class DataIntegrityError(Exception):
    pass


@dataclass(frozen=True)
class Draws:
    """Sorteios em ordem cronológica. `numbers` tem shape (N, 6), dezenas 1..60 ordenadas."""

    contest_numbers: np.ndarray  # (N,) int
    dates: np.ndarray  # (N,) datetime64[D]
    numbers: np.ndarray  # (N, 6) int

    def __post_init__(self):
        n = len(self.contest_numbers)
        if self.numbers.shape != (n, PICKS) or len(self.dates) != n:
            raise DataIntegrityError("formas inconsistentes em Draws")
        if n and (self.numbers.min() < 1 or self.numbers.max() > N_NUMBERS):
            raise DataIntegrityError("dezena fora de 1..60")
        if n and (np.diff(self.numbers, axis=1) <= 0).any():
            raise DataIntegrityError("dezenas devem ser únicas e ordenadas em cada concurso")
        if n > 1 and (np.diff(self.contest_numbers) <= 0).any():
            raise DataIntegrityError("concursos fora de ordem")

    def __len__(self) -> int:
        return len(self.contest_numbers)

    def matrix(self) -> np.ndarray:
        """Matriz booleana (N, 60): m[i, d-1] = dezena d saiu no concurso i."""
        m = np.zeros((len(self), N_NUMBERS), dtype=bool)
        m[np.repeat(np.arange(len(self)), PICKS), self.numbers.ravel() - 1] = True
        return m

    def _slice(self, s: slice) -> "Draws":
        return Draws(self.contest_numbers[s], self.dates[s], self.numbers[s])

    def last(self, n: int) -> "Draws":
        return self._slice(slice(max(0, len(self) - n), None))

    def before_last(self, n: int) -> "Draws":
        return self._slice(slice(0, max(0, len(self) - n)))

    def up_to(self, end_contest: int) -> "Draws":
        return self._slice(slice(0, int(np.searchsorted(self.contest_numbers, end_contest, side="right"))))


def load_draws(session: Session, end_contest: int | None = None) -> Draws:
    stmt = (
        select(Contest.contest_number, Contest.draw_date, DrawnNumber.number)
        .join(DrawnNumber, DrawnNumber.contest_id == Contest.id)
        .order_by(Contest.contest_number, DrawnNumber.number)
    )
    if end_contest is not None:
        stmt = stmt.where(Contest.contest_number <= end_contest)
    rows = session.execute(stmt).all()
    if not rows:
        return Draws(np.array([], int), np.array([], "datetime64[D]"), np.zeros((0, PICKS), int))
    if len(rows) % PICKS:
        raise DataIntegrityError("total de dezenas não é múltiplo de 6")
    nums = np.array([r[2] for r in rows], dtype=int).reshape(-1, PICKS)
    cn = np.array([r[0] for r in rows], dtype=int).reshape(-1, PICKS)
    if (cn != cn[:, :1]).any():
        raise DataIntegrityError("concurso sem exatamente 6 dezenas")
    dates = np.array([r[1] for r in rows[::PICKS]], dtype="datetime64[D]")
    return Draws(cn[:, 0], dates, nums)
