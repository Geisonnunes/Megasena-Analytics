"""Persistência, execução em segundo plano e leitura dos backtests. O cálculo está em app/backtesting."""
import logging
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import numpy as np
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.backtesting import HISTORY_KEYS, LABELS, MIN_HISTORY, STRATEGY_KEYS, BacktestParams, run_backtest
from app.models import BacktestRun, Contest, PrizeTier
from app.optimizer import STRATEGIES
from app.schemas.backtests import BacktestCreate, BacktestOut, BacktestReport, BacktestStrategyInfo
from app.statistics.dataset import Draws, load_draws

log = logging.getLogger(__name__)
STALE_AFTER = timedelta(minutes=10)
HEARTBEAT_SECONDS = 1.0

HISTORY_OBJECTIVES = {
    "frequent": "Controle: a cada concurso, sorteia os jogos entre as 20 dezenas mais frequentes até o concurso anterior.",
    "delayed": "Controle: a cada concurso, sorteia os jogos entre as 20 dezenas mais atrasadas até o concurso anterior.",
}

NOTES = [
    "Resultado passado não prevê sorteio futuro. Os concursos são independentes e toda combinação de 6 dezenas tem a "
    "mesma chance (1 em 50.063.860).",
    "Em qualquer carteira, a média esperada é 0,6 acerto por jogo e a taxa esperada de quadra ou mais é a mesma. "
    "A estratégia só muda como os acertos se distribuem entre os jogos e entre os concursos.",
    "Cronologia: as cinco estratégias do gerador não usam o histórico, e seus jogos são gerados antes do primeiro concurso "
    "avaliado. Os controles históricos são refeitos a cada concurso, só com os concursos anteriores.",
    "O intervalo de confiança trata o concurso como unidade e soma a variação entre carteiras. Aumentar as seeds reduz o "
    "ruído da geração dos jogos, mas não cria mais histórico.",
    "Os valores-p de desempenho são corrigidos por Bonferroni para todos os testes da simulação. Repetir simulações com outros "
    "períodos ou parâmetros até achar um desvio invalida essa correção.",
    "Dinheiro: o custo usa o preço configurado hoje (confirme-o na Caixa) em todos os concursos. Os prêmios de quadra e quina são os "
    "valores nominais da época, sem correção de inflação e sem considerar que seu bilhete dividiria o prêmio. "
    "Senas são contadas, mas não recebem valor.",
]


class BacktestError(Exception):
    pass


class BacktestAlreadyRunning(Exception):
    pass


class BacktestCancelled(Exception):
    pass


def strategy_catalog() -> list[BacktestStrategyInfo]:
    return [
        BacktestStrategyInfo(
            key=k, label=LABELS[k], uses_history=k in HISTORY_KEYS,
            objective=HISTORY_OBJECTIVES[k] if k in HISTORY_KEYS else STRATEGIES[k].objective)
        for k in STRATEGY_KEYS
    ]


def load_prizes(session: Session, draws: Draws) -> np.ndarray:
    """Prêmio por ganhador de quadra e quina, em centavos, alinhado aos sorteios. Sem registro = 0."""
    out = np.zeros((len(draws), 2), dtype=np.int64)
    pos = {int(c): i for i, c in enumerate(draws.contest_numbers)}
    rows = session.execute(
        select(Contest.contest_number, PrizeTier.tier, PrizeTier.prize_amount)
        .join(PrizeTier, PrizeTier.contest_id == Contest.id).where(PrizeTier.tier.in_((2, 3))))
    for number, tier, amount in rows:
        if number in pos:
            out[pos[number], 0 if tier == 3 else 1] = int(Decimal(amount) * 100)
    return out


def _fail_stale(session: Session) -> None:
    """Uma simulação interrompida (processo encerrado) não pode bloquear as próximas para sempre."""
    session.execute(
        update(BacktestRun)
        .where(BacktestRun.status == "running", BacktestRun.heartbeat_at < datetime.now(timezone.utc) - STALE_AFTER)
        .values(status="failed", message="A simulação foi interrompida antes de terminar."))
    session.commit()


def create_run(session: Session, data: BacktestCreate) -> BacktestRun:
    _fail_stale(session)
    if session.scalars(select(BacktestRun.id).where(BacktestRun.status == "running")).first():
        raise BacktestAlreadyRunning("já existe uma simulação em andamento; aguarde o término ou apague-a")
    contests = session.execute(select(Contest.contest_number, Contest.draw_date).order_by(Contest.contest_number)).all()
    if len(contests) <= MIN_HISTORY:
        raise BacktestError(f"há {len(contests)} concursos importados; o backtesting precisa de mais de {MIN_HISTORY}")
    start = data.start_contest or contests[MIN_HISTORY][0]
    end = data.end_contest or contests[-1][0]
    in_period = [c for c in contests if start <= c[0] <= end]
    if sum(c[0] < start for c in contests) < MIN_HISTORY:
        raise BacktestError(f"o período deve começar no concurso {contests[MIN_HISTORY][0]} ou depois "
                            f"({MIN_HISTORY} concursos de histórico anterior)")
    if len(in_period) < 30:
        raise BacktestError("o período precisa ter ao menos 30 concursos importados")
    params = data.model_dump(mode="json", exclude={"name"}) | {"start_contest": in_period[0][0], "end_contest": in_period[-1][0]}
    run = BacktestRun(
        name=data.name, strategy=",".join(data.strategies), historical_start=in_period[0][1], historical_end=in_period[-1][1],
        parameters=params, metrics={}, status="running", progress=0.0, heartbeat_at=datetime.now(timezone.utc))
    session.add(run)
    session.commit()
    return run


def execute(session: Session, run_id: int) -> None:
    run = session.get(BacktestRun, run_id)
    if run is None:
        return
    p = run.parameters
    last = 0.0

    def beat(fraction: float) -> None:
        nonlocal last
        if time.monotonic() - last < HEARTBEAT_SECONDS:
            return
        last = time.monotonic()
        res = session.execute(update(BacktestRun).where(BacktestRun.id == run_id, BacktestRun.status == "running")
                              .values(progress=fraction, heartbeat_at=datetime.now(timezone.utc)))
        session.commit()
        if res.rowcount == 0:  # apagada pelo usuário: para de gastar CPU
            raise BacktestCancelled

    try:
        draws = load_draws(session, p["end_contest"])
        result = run_backtest(draws, load_prizes(session, draws), BacktestParams(
            strategies=tuple(p["strategies"]), n_games=p["n_games"], seeds=p["seeds"], reference_sims=p["reference_sims"],
            base_seed=p["base_seed"], start_contest=p["start_contest"], end_contest=p["end_contest"]), beat)
        values = {"status": "done", "progress": 1.0, "metrics": result}
    except BacktestCancelled:
        log.info("backtest_cancelled id=%s", run_id)
        return
    except Exception:
        log.exception("backtest_failed id=%s", run_id)
        session.rollback()
        values = {"status": "failed", "message": "Erro inesperado durante a simulação. Veja o log do backend."}
    session.execute(update(BacktestRun).where(BacktestRun.id == run_id).values(**values))
    session.commit()
    log.info("backtest_finished id=%s status=%s", run_id, values["status"])


def delete_run(session: Session, run: BacktestRun) -> None:
    session.delete(run)
    session.commit()


def conclusion(result: dict) -> str:
    found = [s["label"] for s in result["strategies"] if s["deviation_detected"]]
    n = f"{result['data']['n_contests']:,}".replace(",", ".")
    if not found:
        return (f"Nenhuma estratégia se distinguiu do acaso nos {n} concursos avaliados. "
                "As diferenças entre elas são do tamanho que o sorteio produz sozinho.")
    return (f"Desvio detectável em relação ao acaso em: {', '.join(found)}. Isso descreve este período e não indica vantagem futura: "
            "pode ser coincidência ou reflexo de sorteios não perfeitamente uniformes no passado. Para confirmar, fixe a hipótese "
            "agora e teste apenas em concursos que ainda não aconteceram.")


def run_out(run: BacktestRun) -> BacktestOut:
    return BacktestOut(id=run.id, name=run.name, status=run.status, progress=run.progress, message=run.message,
                       parameters=run.parameters, created_at=run.created_at)


def report(run: BacktestRun) -> BacktestReport:
    result = None
    if run.status == "done":
        result = {**run.metrics, "costs": costs(run)}
    return BacktestReport(**run_out(run).model_dump(), result=result, conclusion=conclusion(result) if result else None, notes=NOTES)


def costs(run: BacktestRun) -> dict:
    """Custo por carteira ao preço configurado (Decimal exato, como texto)."""
    price, games = Decimal(run.parameters["ticket_price"]), run.parameters["n_games"]
    n = run.metrics["data"]["n_contests"]
    return {"per_contest": f"{price * games:.2f}", "total": f"{price * games * n:.2f}"}
