# Relatório técnico — Fase 1 (infraestrutura e integração)

Data: 2026-12-29. Fonte: API pública da Caixa. Banco: PostgreSQL 16 (Docker).

## 1. Resultado da importação
| Item | Valor |
|---|---|
| Concursos importados | **3.099** (nº 1 a 3.099) |
| Período | 11/03/1996 a 15/12/2026 |
| Dezenas gravadas | 18.594 = 3.099 × 6 |
| Concursos ausentes (lacunas 1..3099) | 0 |
| Concursos sem exatamente 6 dezenas únicas | 0 |
| Dezenas fora de 1–60 | 0 |
| Datas fora de ordem | 0 |
| Concursos sem premiação | 0 |
| Banco atrás da fonte | não |
| Erros em aberto | 0 |
| Avisos em aberto | 906 (`raw_sanitized`, ver §3) |

Auditoria completa: [`audit-final.json`](audit-final.json). Logs: `import-run.log` (1ª execução, falhou), `import-run-2.log` (conclusão).

## 2. Evidências de validação
- **Verificação cruzada por amostragem:** 42 concursos (40 aleatórios, seed 7, mais #1 e #3099) rebuscados da Caixa e comparados com o banco: dezenas, data e as 3 faixas de premiação (ganhadores e valor) — **42/42 idênticos**.
- Todas as 60 dezenas aparecem; contagem por dezena entre 250 e 365 (soma 18.594).
- **Idempotência:** um 3º sync (via `POST /api/v1/contests/sync`) tentou 0 concursos e inseriu 0.
- Proteção: `POST /sync` sem chave → 401; com chave → 202.
- **Testes automatizados: 49 passando** (parser, cliente HTTP com retry/backoff, sincronização, integridade, constraints do banco, migrations ≡ modelos, API).
- Build Docker do backend e subida via compose: ok. Migration aplicada no PostgreSQL real.

## 3. Problemas encontrados durante a importação (e correção)
1. **JSON da Caixa com `\u0000`** (campo `nomeTimeCoracaoMesSorte`, concursos ≥ 2194): o JSONB rejeita o caractere. A 1ª execução falhou e perdeu o lote não commitado (2.100 gravados). Correção: o NUL é removido do bruto antes de gravar e cada concurso recebe aviso `raw_sanitized` (906 concursos). **Isso altera o bruto** em um campo irrelevante às dezenas; os valores originais não são recuperáveis do banco.
2. **Inserção sem isolamento:** uma falha de banco derrubava toda a execução. Agora cada concurso usa um savepoint e falha isolada vira `db_error`.
3. **Auditoria otimista:** reportava `ok` com 2.100 de 3.099. Agora falha se o banco está atrás da fonte (`behind_remote_latest`).
Cada correção tem teste de regressão.
4. **Rate limit:** a Caixa respondeu HTTP 429 (381 vezes na 1ª execução); o backoff absorveu e nenhum concurso foi perdido por isso.

## 4. Limitações conhecidas
- A Caixa não tem SLA; formato e disponibilidade podem mudar. A fonte é substituível (`ContestSource`).
- Sync interrompido por queda do processo deixa `sync_runs.status='running'` e bloqueia novos syncs até correção manual.
- A validação de premiação é heurística (faixas 1–3, acumulado × ganhadores da sena); gera aviso, não bloqueio.
- Sem verificação independente completa: a conferência contra a fonte foi por amostra (42), não dos 3.099.
- Sem frontend, estatísticas, gerador ou backtesting (fases seguintes). Tabelas dessas fases existem, vazias.
- Nada aqui permite previsão: os sorteios são independentes.

## 5. Arquivos
Criados: `README.md`, `.env.example`, `.gitignore`, `.dockerignore`, `docker-compose.yml`, `alembic.ini`, `backend/{Dockerfile,requirements*.txt,pytest.ini}`,
`backend/app/{main,db,cli}.py`, `core/{config,logging}.py`, `models/*` (5 arquivos), `schemas/{contest,api}.py`, `integrations/{base,caixa,errors}.py`,
`repositories/contests.py`, `services/{sync_service,integrity}.py`, `api/{deps,contests}.py`, `database/migrations/{env.py,script.py.mako,versions/0001_initial_schema.py}`,
`backend/tests/*` (6 arquivos), `docs/{decisions,phase1-report}.md`, `docs/audit-final.json`, `docs/import-run*.log`.
Não versionado: `.env` (senha do banco e chave de admin geradas localmente; o Postgres usa a porta 5433 porque a 5432 já estava ocupada).
