# Fase 5 — Backtesting (relatório)

Status: **implementada e testada; aguardando aprovação e a execução com os 3.099 concursos reais.**

> **O que falta:** esta fase foi desenvolvida em um ambiente sem os dados reais (eles estão no banco local do Geison e a API da Caixa recusa acessos desta nuvem com HTTP 403). Todos os números abaixo vêm de testes ou de **sorteios sintéticos**. Nenhum resultado histórico real é afirmado aqui. Para obtê-lo: aplicar a migration, abrir `/simulador` e simular com os valores padrão.

## Entregue
- **Motor** (`backend/app/backtesting/`): cinco estratégias do gerador, dois controles históricos, referência aleatória, comparação pareada por concurso, correção de múltiplas comparações e menor diferença detectável.
- **API** `/api/v1/backtests`: criar, acompanhar, listar, apagar/cancelar e exportar (PDF e CSV).
- **Tela** `/simulador`: formulário, progresso, conclusão em texto, gráfico de diferenças com IC, premiação, evolução no tempo, distribuição de acertos e avisos.
- **Migration `0002`**: cinco colunas novas em `backtest_runs`. Nenhuma outra tabela muda.
- **Limpeza dos e2e**: a suíte apaga tudo que cria. Exigiu `DELETE /api/v1/pools/{id}`, um acréscimo à API da Fase 4.

## Matriz de conformidade
| Item | Status | Evidência |
|---|---|---|
| Cronologia sem vazamento | Conforme | força bruta, reescrita do futuro e ranking adulterado (`test_backtesting_engine.py`) |
| Cinco estratégias contra referência aleatória | Conforme | mesmos concursos, mesmo número de jogos, seeds separadas |
| Variabilidade e intervalos de confiança | Conforme | IC por concurso e entre carteiras; DP entre seeds; menor diferença detectável |
| Não vender diferença pequena como superioridade | Conforme | Bonferroni; calibração; texto da conclusão testado |
| Reprodutibilidade por seed | Conforme | resultado idêntico entre execuções; SHA-256 dos dados e dos jogos |
| Preço configurável, padrão R$ 6, com aviso | Conforme | formulário, relatório e PDF |
| Relatórios e exportação | Conforme | PDF (2 páginas) renderizado e inspecionado; CSV conferido com a API |
| Fases 1 a 4 preservadas | Conforme | os 180 testes anteriores passam sem alteração |
| Concursos preservados | Conforme por construção | o código da fase só lê `contests`, `drawn_numbers` e `prize_tiers` |
| e2e sem resíduos | Conforme | 0 registros `[e2e]` após a suíte |
| Resultado com os 3.099 concursos reais | **Pendente** | sem os dados neste ambiente |
| Estratégias da seção 8 da especificação | **Não verificado** | o texto da seção não estava disponível |

## Testes
| Suíte | Resultado |
|---|---|
| Pytest | 233 passaram (53 novos) |
| Vitest | 46 passaram (5 novos) |
| Playwright | 39 passaram (6 novos), com sorteios sintéticos no banco de teste |
| `tsc --noEmit`, `eslint`, `next build` | sem erros |

Migration aplicada em PostgreSQL 16 sobre uma tabela com registro anterior, sem perda. Não testado: `docker compose` e Windows.

## Problema encontrado e corrigido
O primeiro erro-padrão considerava só a variação entre concursos. Com sorteios viciados, a sorte de algumas carteiras aleatórias aparecia como mérito: 23 falsos positivos em 40 simulações. O histórico real tem um pequeno desvio de uniformidade, então isso poderia ocorrer com os dados reais. Com a variação entre carteiras somada, caíram para 2 em 40.

## Limitações
Ver `docs/backtesting-methodology.md`. Em especial: um único histórico; "compatível com o acaso" não prova igualdade; o teste é um pouco conservador; uma simulação por vez, no processo da API; sem autenticação (uso local).

## Arquivos
Criados: `backend/app/backtesting/{engine,history}.py`, `backend/app/api/backtests.py`, `backend/app/schemas/backtests.py`, `backend/app/services/{backtest_service,backtest_export}.py`, `backend/tests/{test_backtesting_engine,test_backtests_api}.py`, `database/migrations/versions/0002_backtest_run_status.py`, `frontend/app/simulador/**`, `frontend/components/{auto-refresh,backtest-form}.tsx`, `frontend/components/charts/{forest,funnel}.tsx`, `frontend/tests/{unit/backtest.test.tsx,e2e/simulator.spec.ts,e2e/cleanup.ts}`, `docs/{backtesting-methodology,phase5-report}.md`, `docs/screens/simulador-*.png`.
Alterados: `backend/app/{main.py,models/backtest.py,backtesting/__init__.py,api/pools.py,services/pool_service.py}`, `frontend/{components/site-header.tsx,lib/format.ts,services/api.ts,types/api.ts,playwright.config.ts}`, `frontend/tests/e2e/{broken-api,generator,mobile}.spec.ts`, `README.md`, `docs/decisions.md`.
