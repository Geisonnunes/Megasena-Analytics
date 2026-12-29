# MegaSena Analytics

Plataforma de **análise estatística descritiva** dos resultados oficiais da Mega-Sena.
O sistema **não faz previsões** e não afirma que frequências históricas aumentam a chance de uma dezena sair:
cada sorteio é independente e todas as combinações têm a mesma probabilidade.

> Princípio do projeto: primeiro dados confiáveis, depois inteligência estatística.

**Status:** Fases 1 (dados), 2 (estatística), 3 (dashboard) e 4 (gerador de bolões) concluídas. Backtesting aguarda aprovação.
Relatórios: [`docs/phase1-report.md`](docs/phase1-report.md), [`docs/phase2-report.md`](docs/phase2-report.md). Metodologia e limitações: [`docs/statistics-methodology.md`](docs/statistics-methodology.md). Decisões: [`docs/decisions.md`](docs/decisions.md).

## Requisitos
- Docker + Docker Compose (PostgreSQL 16)
- Python 3.11+ (para rodar backend/testes fora do Docker)

## Instalação
```bash
cp .env.example .env            # defina POSTGRES_PASSWORD e DATABASE_URL coerentes; gere ADMIN_API_KEY
docker compose up -d db         # PostgreSQL (ajuste POSTGRES_PORT se 5432 estiver ocupada)

cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # Linux/macOS: .venv/bin/pip
cd .. && backend/.venv/Scripts/alembic upgrade head   # cria as tabelas (rodar na raiz do repo)
```

## Execução
```bash
cd backend
.venv/Scripts/python -m app.cli sync     # importa só os concursos ausentes (idempotente)
.venv/Scripts/python -m app.cli audit    # auditoria de integridade do banco (JSON; exit 1 se falhar)
.venv/Scripts/python -m app.cli issues   # inconsistências em aberto
.venv/Scripts/python -m app.cli stats    # recalcula e persiste as estatísticas (histórico completo)
.venv/Scripts/uvicorn app.main:app       # API em http://localhost:8000/docs (OpenAPI)
```
Tudo em containers: `docker compose up --build` (aplica migrations e sobe a API na porta 8000).

## API (Fase 1)
| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/v1/contests?limit&offset&number` | Lista paginada (mais recentes primeiro); `number` filtra por dezena |
| GET | `/api/v1/contests/latest` | Último concurso importado |
| GET | `/api/v1/contests/{n}` | Concurso específico |
| GET | `/api/v1/contests/sync/status` | Última sincronização |
| POST | `/api/v1/contests/sync` | Dispara sincronização (202, background). Exige header `X-API-Key` = `ADMIN_API_KEY`; sem a variável, responde 503 |

## API de estatísticas (Fase 2, somente leitura)
Todos aceitam `window` (últimos N concursos) e `end_contest` (recorte "como visto no concurso X").
`GET /api/v1/statistics/frequency` (IC de Wilson, atraso, teste de uniformidade) · `/delays` · `/distribution` (par/ímpar, faixas, soma, repetições) ·
`/pairs` e `/triples` (`limit`, `sort`, `number`, ou `a,b[,c]` para a distribuição por ano; p-valores ajustados BH/Bonferroni) ·
`/summary` (`windows`, `mc_sims`). Interpretação e limitações: `docs/statistics-methodology.md`.

## Testes
```bash
cd backend && .venv/Scripts/python -m pytest
```
Os testes usam SQLite em memória e fontes simuladas (dados sintéticos **somente em testes**; nunca no banco real).

## Estrutura
`backend/app/{integrations,schemas,models,repositories,services,api,core}` · `database/migrations` (Alembic) · `docs/` ·
## Frontend (Fase 3)
Next.js (App Router) em `frontend/`. Os Server Components consultam a API (`API_URL`); o navegador nunca chama o backend e nenhum cálculo estatístico é feito no cliente.

- Docker: `docker compose up -d --build` sobe db, backend (:8000) e frontend (http://localhost:3000).
- Local: `cd frontend && npm install && npm run build && API_URL=http://localhost:8000 npx next start -p 3100`.
- Páginas: Panorama (`/`), Histórico (`/historico`), Estatísticas (`/estatisticas?aba=...`). Filtros e abas vivem na URL.
- Testes: `npm test` (Vitest), `npm run test:e2e` (Playwright; exige build, backend e dados importados), `npm run typecheck`, `npx eslint .`.

### Gerador de bolões (Fase 4)
Página `/gerador`: orçamento, preço da aposta (hipotético: confirme na Caixa), participantes, quantidade de jogos, uma das **cinco estratégias** (aleatória, equilibrada, diversificada, cobertura, híbrida) e seed; gera, mostra o relatório de diversificação e exporta CSV/PDF. É um conjunto informal de apostas, não um Bolão CAIXA oficial. Padrão: R$ 200, 10 participantes, R$ 6 por aposta = 33 jogos (11 de 3p/3i, 11 de 2p/4i, 11 de 4p/2i).

| Método | Rota | Função |
|---|---|---|
| POST | `/api/v1/pools` | cria o bolão (valida orçamento) |
| GET | `/api/v1/pools` | lista os mais recentes |
| GET | `/api/v1/pools/strategies` | catálogo das cinco estratégias e seus padrões |
| GET | `/api/v1/pools/{id}` | detalhes |
| POST | `/api/v1/pools/{id}/generate` | gera/regera jogos (`seed` opcional) |
| GET | `/api/v1/pools/{id}/games` | jogos + relatório |
| GET | `/api/v1/pools/{id}/export?format=csv\|pdf` | exportação |

Método, estratégias, métricas e resultados medidos: `docs/optimizer-methodology.md`; benchmark reproduzível: `cd backend && python -m scripts.benchmark_optimizer`. Os testes e2e criam bolões com prefixo `[e2e]` no banco de desenvolvimento; limpe com `DELETE FROM pool_sessions WHERE name LIKE '[e2e]%'`. O Simulador (Fase 5) ainda não existe.
