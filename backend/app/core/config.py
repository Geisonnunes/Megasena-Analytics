from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://megasena:change-me@localhost:5432/megasena"
    caixa_base_url: str = "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena"
    caixa_timeout_seconds: float = 15.0
    caixa_max_retries: int = 4
    caixa_backoff_base_seconds: float = 1.0
    import_workers: int = 4
    admin_api_key: str = ""
    log_level: str = "INFO"
    stats_windows: str = "50,100,500"  # janelas (últimos N concursos), separadas por vírgula


def parse_windows(value: str) -> list[int]:
    ws = sorted({int(x) for x in value.split(",") if x.strip()})
    if not ws or ws[0] < 1:
        raise ValueError("STATS_WINDOWS deve conter inteiros positivos")
    return ws


@lru_cache
def get_settings() -> Settings:
    return Settings()
