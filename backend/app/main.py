from fastapi import FastAPI

from app.api import backtests, contests, pools, statistics
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging(get_settings().log_level)

app = FastAPI(
    title="MegaSena Analytics API",
    version="0.1.0",
    description="Análise estatística descritiva dos resultados oficiais. Não faz previsões.",
)
app.include_router(contests.router)
app.include_router(statistics.router)
app.include_router(pools.router)
app.include_router(backtests.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
