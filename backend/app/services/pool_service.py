import logging
import secrets
from decimal import ROUND_DOWN, Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import PoolGame, PoolGameNumber, PoolParticipant, PoolSession
from app.optimizer import STRATEGIES, OptimizerParams, ScoreWeights, build_report, generate_games
from app.schemas.pools import GameOut, PoolCreate, PoolGames, PoolOut, ProfileIn, ReportOut, StrategyInfo

log = logging.getLogger(__name__)
CENT = Decimal("0.01")

NOTES = [
    "Os sorteios são independentes: toda combinação de 6 dezenas tem a mesma chance (1 em 50.063.860), "
    "qualquer que seja o conjunto de jogos.",
    "Diversificar reduz a redundância entre os jogos do bolão (menos acertos repetidos nas mesmas dezenas). "
    "Não aumenta a chance de nenhum jogo nem o retorno esperado.",
    "Os perfis de pares e ímpares são parâmetros experimentais, não uma regra de superioridade probabilística.",
    "Este é um conjunto informal de apostas simples, não um Bolão CAIXA oficial (que tem regras, cotas e tarifas próprias). "
    "O preço por aposta é um valor configurável: confirme-o na Caixa antes de qualquer compra.",
]


class PoolError(Exception):
    pass


def _split_contributions(total: Decimal, n: int) -> list[Decimal]:
    base = (total / n).quantize(CENT, rounding=ROUND_DOWN)
    parts = [base] * n
    parts[-1] = total - base * (n - 1)  # o centavo restante vai para o último, somando exatamente o total
    return parts


def build_params(strategy: dict) -> OptimizerParams:
    """Reconstrói os parâmetros registrados. Registros antigos (sem `strategy`/`min_bands`) reproduzem como antes."""
    return OptimizerParams(
        n_games=strategy["n_games"], seed=strategy["seed"], strategy=strategy.get("strategy", "hybrid"),
        algorithm=strategy["algorithm"],
        profiles=tuple((p["evens"], p["weight"]) for p in strategy["profiles"]),
        weights=ScoreWeights(**strategy["weights"]), min_bands=strategy.get("min_bands", 0),
        candidates_per_pick=strategy["candidates_per_pick"], local_iterations=strategy["local_iterations"],
    )


def strategy_catalog() -> list[StrategyInfo]:
    return [
        StrategyInfo(
            key=sp.key, label=sp.label, objective=sp.objective, algorithm=sp.algorithm,
            profiles=[ProfileIn(evens=e, weight=w) for e, w in sp.profiles],
            weights=sp.weights.as_dict(), min_bands=sp.min_bands,
        )
        for sp in STRATEGIES.values()
    ]


def create_pool(session: Session, data: PoolCreate) -> PoolSession:
    n_games = data.n_games or int(data.total_budget // data.ticket_price)
    s = data.strategy
    base = STRATEGIES[s.strategy].weights
    weights = None
    if s.weights is not None:  # campos omitidos mantêm o padrão da estratégia
        weights = ScoreWeights(**{**base.as_dict(), **{k: v for k, v in s.weights.model_dump().items() if v is not None}})
    profiles = None if s.profiles is None else tuple((p.evens, p.weight) for p in s.profiles)
    try:
        params = OptimizerParams(
            n_games=n_games, seed=s.seed if s.seed is not None else secrets.randbelow(2**32),
            strategy=s.strategy, algorithm=s.algorithm, profiles=profiles, weights=weights,
            min_bands=s.min_bands, local_iterations=s.local_iterations,
        )
    except ValueError as e:
        raise PoolError(str(e)) from e
    pool = PoolSession(
        name=data.name.strip(), total_budget=data.total_budget, participant_count=data.participant_count,
        ticket_price=data.ticket_price, strategy=params.as_dict(), status="draft",
    )
    session.add(pool)
    session.flush()
    names = data.participant_names or [f"Participante {i + 1}" for i in range(data.participant_count)]
    for name, amount in zip(names, _split_contributions(data.total_budget, data.participant_count), strict=True):
        session.add(PoolParticipant(
            pool_id=pool.id, participant_name=name, contribution=amount,
            share_percentage=(amount / data.total_budget * 100).quantize(Decimal("0.0001")),
        ))
    session.commit()
    log.info("pool_created id=%s games=%s algorithm=%s seed=%s", pool.id, n_games, params.algorithm, params.seed)
    return pool


def generate(session: Session, pool: PoolSession, seed: int | None = None) -> PoolSession:
    strategy = dict(pool.strategy)
    if seed is not None:
        strategy["seed"] = seed                       # seed explícita: reproduz exatamente os mesmos jogos
    elif pool.status != "draft":
        strategy["seed"] = secrets.randbelow(2**32)   # regerar sem seed = novo sorteio, registrado
    # primeira geração sem seed: usa a seed já registrada na criação do bolão
    params = build_params(strategy)
    games = generate_games(params)
    old = select(PoolGame.id).where(PoolGame.pool_id == pool.id)
    session.execute(delete(PoolGameNumber).where(PoolGameNumber.game_id.in_(old)))
    session.execute(delete(PoolGame).where(PoolGame.pool_id == pool.id))
    for i, g in enumerate(games, start=1):
        row = PoolGame(pool_id=pool.id, game_number=i, game_type="simple", total_cost=pool.ticket_price)
        session.add(row)
        session.flush()
        session.add_all(PoolGameNumber(game_id=row.id, number=n) for n in g)
    pool.strategy = strategy  # reatribui o dict: o SQLAlchemy não detecta mutação interna de JSON
    pool.status = "generated"
    session.commit()
    log.info("pool_generated id=%s games=%s algorithm=%s seed=%s", pool.id, len(games), params.algorithm, params.seed)
    return pool


def delete_pool(session: Session, pool: PoolSession) -> None:
    ids = select(PoolGame.id).where(PoolGame.pool_id == pool.id)
    session.execute(delete(PoolGameNumber).where(PoolGameNumber.game_id.in_(ids)))
    session.execute(delete(PoolGame).where(PoolGame.pool_id == pool.id))
    session.execute(delete(PoolParticipant).where(PoolParticipant.pool_id == pool.id))
    session.delete(pool)
    session.commit()


def stored_games(session: Session, pool_id: int) -> list[tuple[int, tuple[int, ...]]]:
    rows = session.execute(
        select(PoolGame.game_number, PoolGameNumber.number)
        .join(PoolGameNumber, PoolGameNumber.game_id == PoolGame.id)
        .where(PoolGame.pool_id == pool_id).order_by(PoolGame.game_number, PoolGameNumber.number)
    ).all()
    grouped: dict[int, list[int]] = {}
    for gn, n in rows:
        grouped.setdefault(gn, []).append(n)
    return [(gn, tuple(ns)) for gn, ns in sorted(grouped.items())]


def pool_out(session: Session, pool: PoolSession) -> PoolOut:
    count = session.scalar(select(func.count()).select_from(PoolGame).where(PoolGame.pool_id == pool.id)) or 0
    cost = pool.ticket_price * count
    parts = session.scalars(select(PoolParticipant).where(PoolParticipant.pool_id == pool.id).order_by(PoolParticipant.id)).all()
    return PoolOut(
        id=pool.id, name=pool.name, status=pool.status, total_budget=pool.total_budget, ticket_price=pool.ticket_price,
        participant_count=pool.participant_count, planned_games=pool.strategy["n_games"], games_count=count,
        participants=[{"name": p.participant_name, "contribution": p.contribution, "share_percentage": p.share_percentage} for p in parts],
        total_cost=cost, balance=pool.total_budget - cost, strategy=pool.strategy, created_at=pool.created_at,
    )


def pool_games(session: Session, pool: PoolSession) -> PoolGames:
    stored = stored_games(session, pool.id)
    games = [
        GameOut(
            game_number=gn, numbers=list(ns), evens=sum(1 for n in ns if n % 2 == 0),
            odds=sum(1 for n in ns if n % 2), sum=sum(ns), cost=pool.ticket_price,
        )
        for gn, ns in stored
    ]
    report = ReportOut(**build_report([ns for _, ns in stored]).as_dict()) if stored else None
    return PoolGames(pool=pool_out(session, pool), games=games, report=report, notes=NOTES)
