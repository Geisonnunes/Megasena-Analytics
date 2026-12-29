# Fase 4 — Relatório de auditoria técnica

Status: **auditada e corrigida; aguardando aprovação explícita. A Fase 5 não foi iniciada.**

## 1. Resumo da auditoria
- A Fase 4 entregue tinha **três algoritmos** (aleatório, guloso, guloso + busca local), não **cinco estratégias**. As cinco (Aleatória, Equilibrada, Diversificada, Cobertura, Híbrida) foram exigidas na mensagem de auditoria; a especificação original (§7, §8) não as nomeia. Foram implementadas como requisito explícito.
- Métricas, PDF, orçamento e benchmark foram revistos; foram achados e corrigidos 6 defeitos (seção 3).
- Fases 1 a 3 intactas (seção 6).

## 2. Matriz de conformidade
| Item | Status | Evidência |
|---|---|---|
| Estratégia aleatória | Conforme | `test_strategies.py`; média de interseção 0,605 vs teoria 0,600 |
| Estratégia equilibrada | Conforme | 11/11/11 e ≥ 4 faixas impostos; sobreposição ≈ aleatória (documentado, não é defeito) |
| Estratégia diversificada | Conforme | interseção máx. 1,00 e Hamming mín. 10 em 100 de 100 seeds (33 jogos) |
| Estratégia de cobertura | Conforme | 60/60 dezenas, 0,998 dos pares possíveis; CV no mínimo teórico |
| Estratégia híbrida | Conforme | restrições nunca violadas; melhor equilíbrio de uso com 100 jogos |
| Métricas estatísticas | Conforme | conferidas por força bruta (pares, trios, Hamming em todos os pares, faixas) e entre API, CSV e PDF (`test_pool_consistency.py`) |
| Benchmarks reproduzíveis | Conforme | 100 e 30 seeds, mesmos parâmetros, IC 95%; hashes idênticos, inclusive em processo separado |
| Respeito ao orçamento | Conforme | 10 cenários com invariantes, centavos exatos, teto de 300 jogos rejeitado (422) |
| Exportação CSV | Conforme | BOM, neutralização de fórmulas, colunas conferidas contra o motor |
| Exportação PDF | Conforme | 2 páginas (padrão) e 10 (300 jogos, 100 participantes) renderizadas e inspecionadas |
| Testes automatizados | Conforme | seção 5 |
| Integridade dos dados | Conforme | seção 6 |

## 3. Lacunas e correções
1. Só havia três algoritmos: criadas as cinco estratégias (`StrategySpec`), catálogo em `GET /api/v1/pools/strategies`, seletor na interface.
2. **Faixas de dez erradas** (10 faixas, "91-100"): são 6. Achado ao renderizar o PDF; corrigido, com testes. Meu teste anterior repetia o mesmo erro.
3. Diversificada não otimizava a própria meta (1,6 contra ótimo 1,0): adicionado o termo `sq_overlap`, calibrado em seeds separadas.
4. Teto de 300 jogos só valia com `n_games` explícito: agora também no padrão (422, sem truncar em silêncio).
5. PDF: título com travessão virava "?" e uma linha órfã caía numa 3ª página; corrigidos, com teste de regressão.
6. Aviso "confirme o preço na Caixa antes de comprar" e "não é Bolão CAIXA oficial" adicionados na tela, na API (`notes`) e no PDF.
Mudança semântica a destacar: `profiles=[]` passou a significar "sem controle de paridade"; o teste de parâmetros inválidos perdeu esse caso (agora é válido) e ganhou três outros.

## 4. Benchmarks
Detalhe e leitura com variabilidade em `docs/optimizer-methodology.md`; dados em `docs/optimizer-benchmark.json`. Resumo (33 jogos, 100 seeds): interseção máxima 3,25 / 3,12 / **1,00** / 1,35 / 1,62 (aleatória, equilibrada, diversificada, cobertura, híbrida). Equilibrada ≈ aleatória; as três otimizadoras diferem muito da aleatória e entre si com 33 jogos só em interseção máxima e pares.

## 5. Testes (executados após as últimas alterações)
- Pytest: **180 passaram**, 0 falhas, 0 pulados.
- Vitest: 41 passaram (9 arquivos).
- Playwright: 33 passaram (desktop, mobile, API quebrada).
- `tsc --noEmit` e `eslint`: sem erros. `next build`: compilado.
- Dois testes e2e foram atualizados porque a tela mudou (rótulo "Estratégia X, método Y" e a falha agora também cobre o carregamento das estratégias); nenhum teste foi removido ou enfraquecido.

## 6. Integridade
3.099 concursos, 18.594 dezenas, 9.297 faixas de prêmio, 0 lacunas, md5 das dezenas igual ao medido antes e depois; qui-quadrado 93,6245, p = 0,002754 (igual a `docs/stats-summary.json`). 906 avisos `raw_sanitized` pré-existentes. Os 8 bolões de teste anteriores foram removidos e os criados pelos e2e (prefixo `[e2e]`) apagados ao final; `pool_sessions` = 0.

## 7. Pendências e limitações
- Heurísticas sem prova de otimalidade; só apostas simples.
- O preço padrão não é consultado na Caixa.
- Os e2e gravam no banco de desenvolvimento (limpeza manual documentada no README).
- Nenhuma métrica prevê acertos. Fase 5 (backtesting) não iniciada.

## 8. Arquivos
Criados: `backend/scripts/{__init__,benchmark_optimizer}.py`, `backend/tests/{test_strategies,test_pool_consistency}.py`, `frontend/tests/unit/pool-form.test.tsx`, `docs/screens/{gerador-form,gerador-relatorio,pdf-pagina-1,pdf-pagina-2}.png`.
Alterados: `backend/app/optimizer/*`, `schemas/pools.py`, `services/{pool_service,pool_export}.py`, `api/pools.py`, `tests/test_optimizer.py`, `frontend/{types/api.ts,services/api.ts,components/pool-form.tsx,app/gerador/**,tests/e2e/*}`, `docs/{optimizer-methodology.md,optimizer-benchmark.json,phase4-report.md,decisions.md,screens/exemplo-bolao.pdf}`, `README.md`.

## 9. Avaliação final
**Conforme**, com as ressalvas da seção 7. A fase não está aprovada: aguarda sua decisão explícita.
