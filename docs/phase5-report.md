# Fase 5 — Backtesting (relatório)

Status: **implementada, testada, executada com os 3.099 concursos reais e aprovada pelo Geison em 29/12/2026.**

> **Resultado:** nenhuma estratégia se distinguiu do acaso nos 2.999 concursos avaliados.

## Resultado com os concursos reais
Execução de 29/12/2026 no computador do Geison, pela tela `/simulador`, com os valores padrão: 5 estratégias, 33 jogos por concurso, R$ 6,00 por aposta, 20 seeds, 200 carteiras de referência, seed base 2026. Período: concursos 101 a 3099 (08/02/1998 a 15/12/2026). Os números foram transcritos do relatório dessa execução; o PDF e o CSV exportados estão naquele computador e ainda não foram incluídos no repositório.

**Acertos por jogo.** Referência aleatória: 0,5997. Teoria: 0,6000.

| Estratégia | Diferença | IC de 95% | p ajustado | Menor diferença detectável |
|---|---|---|---|---|
| Aleatória | 0,0000 | −0,0010 a +0,0010 | 1,000 | 0,0014 |
| Equilibrada | +0,0007 | −0,0007 a +0,0021 | 1,000 | 0,0020 |
| Diversificada | +0,0004 | −0,0001 a +0,0009 | 1,000 | 0,0007 |
| Cobertura | +0,0003 | −0,0002 a +0,0008 | 1,000 | 0,0007 |
| Híbrida | +0,0003 | −0,0001 a +0,0007 | 1,000 | 0,0005 |

**Quadra ou mais, por 10.000 jogos.** Teoria: 4,35.

| Estratégia | Taxa | Diferença | IC de 95% |
|---|---|---|---|
| Aleatória | 4,54 | +0,17 | −0,16 a +0,49 |
| Equilibrada | 4,31 | −0,07 | −0,37 a +0,24 |
| Diversificada | 4,31 | −0,07 | −0,43 a +0,29 |
| Cobertura | 4,47 | +0,09 | −0,21 a +0,39 |
| Híbrida | 4,44 | +0,06 | −0,25 a +0,37 |

**Por carteira** (média ± desvio-padrão entre as 20 seeds). Custo de cada uma: R$ 593.802.

| Estratégia | Quadras | Quinas | Senas | Prêmios nominais |
|---|---|---|---|---|
| Aleatória | 43,9 ± 7,1 | 1,05 ± 1,00 | 0 | R$ 58.781 ± 32.443 |
| Equilibrada | 41,9 ± 5,9 | 0,75 ± 1,02 | 0 | R$ 49.414 ± 41.301 |
| Diversificada | 41,9 ± 7,8 | 0,75 ± 0,72 | 0 | R$ 44.835 ± 24.425 |
| Cobertura | 43,5 ± 6,1 | 0,70 ± 0,80 | 0 | R$ 50.834 ± 33.527 |
| Híbrida | 43,3 ± 6,7 | 0,60 ± 1,05 | 0 | R$ 45.833 ± 42.723 |

### Como ler
- **Não há estratégia vencedora.** Todos os intervalos incluem zero. As diferenças de prêmio entre carteiras vêm de poucas quinas e são do tamanho do próprio desvio-padrão.
- **O gasto superou em muito os prêmios.** Quadras e quinas somaram de R$ 45 mil a R$ 59 mil em média, contra R$ 593.802 gastos. Os prêmios são nominais, o custo usa o preço atual, e nenhuma carteira acertou a sena; por isso não calculamos retorno.
- **"Melhor acerto" não é desempenho.** Diversificada, Cobertura e Híbrida tiveram o melhor jogo do concurso de 0,045 a 0,048 acerto acima da referência, com p entre 1e-62 e 1e-97. É o efeito, previsto pela matemática, de jogos com menos dezenas repetidas. Não aumenta a média de acertos nem a taxa esperada de prêmios, e por isso fica fora dos testes de desempenho.
- **Ausência de diferença não prova igualdade.** Com poder de 80%, a simulação detecta diferenças a partir de 0,0005 a 0,0020 acerto por jogo, conforme a estratégia. Algo menor poderia passar despercebido.

**Reprodutibilidade:** o Geison rodou a simulação duas vezes com os mesmos parâmetros. Resultados e hashes foram idênticos: jogos `3f48240b…`, dados `b41f7537…`.

**Integridade:** 3.099 concursos, 18.594 dezenas e nenhuma lacuna. O hash das dezenas (`e653c309…`) é o mesmo antes da troca de branch e depois dos testes.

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
| Concursos preservados | Conforme | o código da fase só lê as tabelas de concursos; hash das dezenas igual antes e depois |
| e2e sem resíduos | Conforme | 0 registros `[e2e]` após a suíte |
| Resultado com os 3.099 concursos reais | Conforme | seção "Resultado com os concursos reais" |
| Estratégias da seção 8 da especificação | **Não verificado** | o texto da seção não estava disponível |

## Testes
| Suíte | Resultado |
|---|---|
| Pytest | 233 passaram (53 novos) |
| Vitest | 46 passaram (5 novos) |
| Playwright | 39 passaram (6 novos), com sorteios sintéticos no banco de teste |
| `tsc --noEmit`, `eslint`, `next build` | sem erros |

Migration aplicada em PostgreSQL 16 sobre uma tabela com registro anterior, sem perda. As três suítes também passaram no computador do Geison (Windows), com o banco real e os serviços no Docker, onde a migration `0002` foi aplicada.

## Problema encontrado e corrigido
O primeiro erro-padrão considerava só a variação entre concursos. Com sorteios viciados, a sorte de algumas carteiras aleatórias aparecia como mérito: 23 falsos positivos em 40 simulações. O histórico real tem um pequeno desvio de uniformidade, então isso poderia ter ocorrido com os dados reais. Com a variação entre carteiras somada, caíram para 2 em 40.

## Limitações
Ver `docs/backtesting-methodology.md`. Em especial: um único histórico; "compatível com o acaso" não prova igualdade; o teste é um pouco conservador; uma simulação por vez, no processo da API; sem autenticação (uso local).

## Arquivos
Criados: `backend/app/backtesting/{engine,history}.py`, `backend/app/api/backtests.py`, `backend/app/schemas/backtests.py`, `backend/app/services/{backtest_service,backtest_export}.py`, `backend/tests/{test_backtesting_engine,test_backtests_api}.py`, `database/migrations/versions/0002_backtest_run_status.py`, `frontend/app/simulador/**`, `frontend/components/{auto-refresh,backtest-form}.tsx`, `frontend/components/charts/{forest,funnel}.tsx`, `frontend/tests/{unit/backtest.test.tsx,e2e/simulator.spec.ts,e2e/cleanup.ts}`, `docs/{backtesting-methodology,phase5-report}.md`, `docs/screens/simulador-*.png`.
Alterados: `backend/app/{main.py,models/backtest.py,backtesting/__init__.py,api/pools.py,services/pool_service.py}`, `frontend/{components/site-header.tsx,lib/format.ts,services/api.ts,types/api.ts,playwright.config.ts}`, `frontend/tests/e2e/{broken-api,generator,mobile}.spec.ts`, `README.md`, `docs/decisions.md`.
