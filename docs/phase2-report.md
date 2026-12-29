# Relatório técnico — Fase 2 (motor estatístico)

Data: 2026-12-29. Dados: 3.099 concursos (1–3099) da Fase 1. Metodologia: [`statistics-methodology.md`](statistics-methodology.md). Saída completa: [`stats-summary.json`](stats-summary.json).

## 1. Entregue
- `app/statistics/` (NumPy/SciPy, sem banco): `dataset`, `frequency`, `distributions`, `cooccurrence`, `inference`.
- `services/statistics_service.py`: resumo e **recálculo persistente** (`number_statistics` 60 linhas, `number_pairs` 1.770, `number_triples` 34.220, `analysis_runs`), substituindo (não duplicando) a cada execução. CLI: `python -m app.cli stats` (~12 s, inclui 2.000 simulações Monte Carlo).
- API `GET /api/v1/statistics/{frequency,delays,distribution,pairs,triples,summary}` com `window`, `end_contest`, filtros/ordenação em pares/trios e distribuição temporal por ano. OpenAPI em `/docs`.
- Janelas 50/100/500 configuráveis (`STATS_WINDOWS` ou `?windows=`).

## 2. Verificação (86 testes passando; 37 novos)
- **Força bruta × motor** (dados simulados): frequência, atraso, pares, trios (amostra), paridade, repetições, soma, faixas e distribuição temporal.
- **Valores teóricos:** probabilidades de par/trio por combinatória exata; hipergeométrica soma 1; intervalo de Wilson contra valor de referência (0,0552–0,1744); Benjamini-Hochberg e Bonferroni contra exemplo conhecido; qui-quadrado contra `scipy.stats.chisquare`.
- **Calibração sob o acaso** (o teste que mais importa): com sorteios simulados, os testes de uniformidade, faixas, paridade e comparação de janelas rejeitam ~5% ao nível 5%, e pares/trios têm 0 achados após correção.
  - Isso **encontrou um erro meu**: o qui-quadrado das dezenas rejeitava só 0,7%. Corrigido com o fator 54/59 (e aplicado às faixas e às janelas).
- **Sem dados futuros:** `end_contest` recorta o histórico; teste confirma 30 concursos → 180 ocorrências.
- **Dados reais, independente do motor:** somas fecham (Σ dezenas 18.594 = 6N; Σ pares 46.485 = 15N; Σ trios 61.980 = 20N). Consultas SQL diretas coincidem (dezena 10: 365 ocorrências, última em #3090, atraso 9; dezena 26: 250).

## 3. O que os dados reais mostram
| Análise | Resultado | Leitura |
|---|---|---|
| Uniformidade das 60 dezenas (histórico completo) | χ²=93,6, df=59, **p=0,0028**; Monte Carlo p=0,0025 | Desvio estatisticamente significativo de H0 |
| Frequências | de 250 (dez. 26) a 365 (dez. 10); esperado 309,9; z entre −3,6 e +3,3 | Desvios ≤ ~18%; |z|máx esperado sob o acaso ≈ 2,4 |
| IC95 que exclui 0,10 | 6 dezenas (acaso: ~3) | Coerente com o teste global |
| Janelas 50/100/500 | p da uniformidade 0,30 / 0,18 / 0,65 | Sem desvio nas janelas recentes |
| Últimos N × anteriores (50/100/500) | p global 0,46 / 0,33 / 0,97; 0 dezenas após BH | Sem mudança de comportamento detectável |
| Pares par/ímpar (3×3 etc.) | p=0,22 | Compatível com o acaso |
| Faixas de 10 | p=0,37 | Compatível |
| Repetições entre concursos | média 0,581 (esperado 0,6); p=0,067 | Compatível (limítrofe) |
| Soma | média 183,07 (teórico 183), desvio 39,97 (40,58), min 63, máx 331 | Compatível |
| Pares (1.770 testes) | 90 significativos brutos (esperado ≤ 88,5); **0 após BH e Bonferroni** | Nenhuma associação detectável |
| Trios (34.220 testes) | 368 brutos; **0 após BH e Bonferroni** | Idem |

### O achado que merece atenção (e cautela)
O teste global rejeita a uniformidade perfeita (p≈0,003, confirmado por simulação). Isso foi pré-especificado como o teste principal, então não é fruto de garimpo. Ainda assim:
- Ao todo executamos ~10 testes globais; com Bonferroni o p ajustado ≈ 0,03, ainda abaixo de 0,05 mas sem folga.
- **Exploratório (recorte escolhido depois de ver o resultado, sem valor confirmatório):** o desvio parece concentrado nos concursos 2001–3099 (p<0,001), enquanto 1–1000 (p=0,15) e 1001–2000 (p=0,31) são compatíveis com o acaso. As janelas recentes (últimos 500) não destoam. Pode haver explicação não-física (ex.: mudança de equipamento/procedimento) ou ser acaso.
- Mesmo que o desvio seja real, é **pequeno e não preditivo**: não autoriza dizer que alguma dezena "tem mais chance". A forma honesta de confirmar é fixar a hipótese agora e testar nos concursos futuros (3100+). A Fase 5 (backtesting) deve tratá-lo assim.

## 4. Limitações conhecidas
- A correção 54/59 é uma aproximação assintótica; para janelas < 50 concursos o esperado por dezena (<5) força agrupamentos e o teste perde sentido (nesses casos o agrupamento é aproximado).
- Pares/trios usam binomial bilateral discreto, conservador para contagens baixas (trios): sensibilidade reduzida.
- As repetições entre concursos consecutivos usam pares sobrepostos (dependência fraca ignorada).
- `number_statistics`/`pairs`/`triples` guardam só o histórico completo; janelas são calculadas sob demanda (rápido: `summary` ≈ 0,3 s).
- Sem frontend ainda (Fase 3); os endpoints não têm autenticação (somente leitura de dados públicos).
- Teste do qui-quadrado para repetições assume categorias independentes entre pares de concursos (ver acima).

## 5. Arquivos
Criados: `app/statistics/{__init__,dataset,frequency,distributions,cooccurrence,inference}.py`, `app/services/statistics_service.py`, `app/schemas/statistics.py`, `app/api/statistics.py`, `tests/test_statistics_engine.py`, `tests/test_statistics_api.py`, `docs/{statistics-methodology,phase2-report}.md`, `docs/stats-summary.json`, `docs/stats-run.log`.
Modificados: `app/main.py` (router), `app/cli.py` (`stats`, saída UTF-8), `app/core/config.py` (`STATS_WINDOWS`, `parse_windows`), `requirements.txt` (numpy, scipy), `README.md`.
