"""Backtesting cronológico (independente de banco e de web).

Compara estratégias com carteiras aleatórias equivalentes nos mesmos concursos. Mede o passado: um resultado
melhor ou pior aqui não prevê o próximo sorteio.
"""
from app.backtesting.engine import (
    HISTORY_KEYS, LABELS, MIN_HISTORY, OPTIMIZED_KEYS, STRATEGY_KEYS, BacktestParams, run_backtest,
)

__all__ = [
    "HISTORY_KEYS", "LABELS", "MIN_HISTORY", "OPTIMIZED_KEYS", "STRATEGY_KEYS", "BacktestParams", "run_backtest",
]
