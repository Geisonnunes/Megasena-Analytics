"""CLI: python -m app.cli {sync,audit,issues}"""
import argparse
import json
import sys

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db import get_session_factory
from app.integrations.caixa import CaixaMegaSenaClient
from app.repositories import contests as repo
from app.services import integrity, sync_service


def build_source() -> CaixaMegaSenaClient:
    s = get_settings()
    return CaixaMegaSenaClient(
        s.caixa_base_url, timeout=s.caixa_timeout_seconds,
        max_retries=s.caixa_max_retries, backoff_base=s.caixa_backoff_base_seconds,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="megasena")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync", help="importa/atualiza concursos ausentes")
    sub.add_parser("audit", help="auditoria de integridade do banco (JSON)")
    sub.add_parser("issues", help="lista inconsistências em aberto")
    st = sub.add_parser("stats", help="recalcula e persiste as estatísticas (histórico completo)")
    st.add_argument("--mc-sims", type=int, default=2000)
    st.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # saída JSON/PT-BR consistente ao redirecionar no Windows

    settings = get_settings()
    configure_logging(settings.log_level)
    with get_session_factory()() as session:
        if args.cmd == "sync":
            source = build_source()
            try:
                res = sync_service.run_sync(session, source, workers=settings.import_workers)
            finally:
                source.close()
            print(json.dumps(res.__dict__, indent=2, ensure_ascii=False))
            return 0 if res.status == "success" else 1
        if args.cmd == "audit":
            report = integrity.audit(session)
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 0 if report["ok"] else 1
        if args.cmd == "stats":
            from app.core.config import parse_windows
            from app.services import statistics_service
            res = statistics_service.recompute(session, parse_windows(settings.stats_windows),
                                               mc_sims=args.mc_sims, seed=args.seed)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        for i in repo.open_issues(session):
            print(f"#{i.contest_number} [{i.severity}] {i.code}: {i.message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
