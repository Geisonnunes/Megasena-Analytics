"""Adaptador da API pública da Caixa (sem SLA nem contrato de estabilidade conhecidos)."""
import logging
import random
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation

import httpx
from pydantic import ValidationError

from app.integrations.errors import ContestNotFound, ContestValidationError, SourceError
from app.schemas.contest import ContestRecord, PrizeTierRecord

log = logging.getLogger(__name__)

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class CaixaMegaSenaClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 15.0,
        max_retries: int = 4,
        backoff_base: float = 1.0,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
    ):
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        self._sleep = sleep
        self._http = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "Mozilla/5.0 (compatible; MegaSenaAnalytics/1.0)", "Accept": "application/json"},
        )

    def close(self) -> None:
        self._http.close()

    # ---- acesso ----------------------------------------------------------
    def fetch_latest(self) -> dict:
        return self._get(self._base_url)

    def fetch_contest(self, number: int) -> dict:
        return self._get(f"{self._base_url}/{number}")

    def _get(self, url: str) -> dict:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._http.get(url)
            except httpx.TransportError as exc:  # timeout, DNS, conexão
                last_error = exc
                log.warning("falha de rede em %s (tentativa %d): %s", url, attempt + 1, exc)
            else:
                if resp.status_code == 404:
                    raise ContestNotFound(f"404 em {url}")
                if resp.status_code in RETRYABLE_STATUS:
                    last_error = SourceError(f"HTTP {resp.status_code} em {url}")
                    log.warning("HTTP %s em %s (tentativa %d)", resp.status_code, url, attempt + 1)
                elif resp.status_code != 200:
                    raise SourceError(f"HTTP {resp.status_code} inesperado em {url}")
                else:
                    try:
                        data = resp.json()
                    except ValueError as exc:
                        raise SourceError(f"resposta não-JSON em {url}") from exc
                    if not isinstance(data, dict):
                        raise SourceError(f"JSON inesperado (não é objeto) em {url}")
                    return data
            if attempt < self._max_retries:
                delay = self._backoff_base * (2**attempt) * (0.5 + random.random() / 2)
                self._sleep(delay)
        raise SourceError(f"esgotadas {self._max_retries + 1} tentativas em {url}: {last_error}")

    # ---- normalização ----------------------------------------------------
    def parse(self, raw: dict, *, expected_number: int | None = None) -> ContestRecord:
        return parse_caixa_contest(raw, expected_number=expected_number)


def _to_decimal(value) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"valor monetário inválido: {value!r}") from exc


def parse_caixa_contest(raw: dict, *, expected_number: int | None = None) -> ContestRecord:
    """Converte a resposta da Caixa em ContestRecord. Nada é inferido ou preenchido por padrão."""
    try:
        number = raw["numero"]
        date_str = raw["dataApuracao"]
        dezenas = raw["listaDezenas"]
        accumulated = raw["acumulado"]
    except KeyError as exc:
        raise ContestValidationError(f"campo obrigatório ausente: {exc.args[0]}", raw) from exc

    if expected_number is not None and number != expected_number:
        raise ContestValidationError(
            f"concurso retornado ({number}) difere do solicitado ({expected_number})", raw
        )
    if not isinstance(dezenas, list) or not isinstance(accumulated, bool):
        raise ContestValidationError("tipos inesperados em listaDezenas/acumulado", raw)

    try:
        draw_date = datetime.strptime(date_str, "%d/%m/%Y").date()
        numbers = tuple(int(d) for d in dezenas)
        tiers = tuple(
            PrizeTierRecord(
                tier=t["faixa"], winners=t["numeroDeGanhadores"], prize_amount=_to_decimal(t["valorPremio"])
            )
            for t in (raw.get("listaRateioPremio") or [])
        )
        return ContestRecord(
            contest_number=number, draw_date=draw_date, numbers=numbers,
            accumulated=accumulated, prize_tiers=tiers,
        )
    except (ValueError, TypeError, KeyError, ValidationError) as exc:
        raise ContestValidationError(str(exc), raw) from exc
