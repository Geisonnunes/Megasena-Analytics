"""Motor de otimização de bolões (independente de banco e de web).

Não usa o histórico para "escolher dezenas": a estratégia só organiza o conjunto de jogos para
reduzir redundância entre eles. Nenhum conjunto aumenta a chance de uma combinação específica.
"""
from app.optimizer.engine import (
    ALGORITHMS,
    STRATEGIES,
    STRATEGY_KEYS,
    OptimizerParams,
    ScoreWeights,
    generate_games,
    split_by_profile,
)
from app.optimizer.metrics import GamesReport, build_report, validate_games

__all__ = [
    "ALGORITHMS", "STRATEGIES", "STRATEGY_KEYS", "OptimizerParams", "ScoreWeights", "GamesReport",
    "build_report", "generate_games", "split_by_profile", "validate_games",
]
