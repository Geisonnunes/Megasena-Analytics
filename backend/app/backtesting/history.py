"""Controles que usam o histórico. É o único ponto do backtesting em que sorteios influenciam a escolha dos jogos.

A separação é proposital: `rank_*` recebe os sorteios e devolve, para cada concurso t, um ranking calculado só com
os concursos anteriores a t; `random_patterns` sorteia posições nesse ranking sem ver nenhum sorteio.
"""
import numpy as np

from app.statistics.dataset import N_NUMBERS, PICKS

POOL_SIZE = 20  # os jogos são sorteados entre as 20 primeiras dezenas do ranking


def rank_frequent(m: np.ndarray, start: int) -> np.ndarray:
    """Dezenas (1..60) da mais à menos frequente antes de cada concurso t >= start. Empate: menor dezena."""
    before = np.cumsum(m, axis=0, dtype=np.int64) - m  # exclui o próprio concurso t
    return np.argsort(-before[start:], axis=1, kind="stable") + 1


def rank_delayed(m: np.ndarray, start: int) -> np.ndarray:
    """Dezenas (1..60) da mais à menos atrasada antes de cada concurso t >= start. Empate: menor dezena."""
    idx = np.arange(len(m))[:, None]
    seen = np.maximum.accumulate(np.where(m, idx, -1), axis=0)
    last = np.vstack([np.full((1, N_NUMBERS), -1), seen[:-1]])  # última ocorrência até t-1 (-1 = nunca saiu)
    return np.argsort(last[start:], axis=1, kind="stable") + 1


def random_patterns(rng: np.random.Generator, n_contests: int, n_games: int) -> np.ndarray:
    """Posições no ranking, shape (concursos, jogos, 6), com jogos distintos dentro de cada concurso."""
    out = np.empty((n_contests, n_games, PICKS), dtype=np.int64)
    todo = np.arange(n_contests)
    while len(todo):
        pick = rng.random((len(todo), n_games, POOL_SIZE)).argpartition(PICKS, axis=2)[:, :, :PICKS]
        out[todo] = pick
        codes = np.sort((1 << pick).sum(axis=2), axis=1)
        todo = todo[(np.diff(codes, axis=1) == 0).any(axis=1)]  # concurso com jogo repetido: sorteia de novo
    return out


RANKINGS = {"frequent": rank_frequent, "delayed": rank_delayed}


def play(m: np.ndarray, ranking: np.ndarray, patterns: np.ndarray, start: int) -> tuple[np.ndarray, np.ndarray]:
    """Devolve (jogos, acertos): shapes (concursos, jogos, 6) e (jogos, concursos)."""
    t = np.arange(len(ranking))[:, None, None]
    games = ranking[t, patterns]
    return games, m[start:][t, games - 1].sum(axis=2).T
