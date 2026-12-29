# Metodologia estatística (Fase 2)

**Hipótese nula (H0) de referência:** cada concurso sorteia 6 dezenas distintas de 60, de forma uniforme, e os concursos são independentes. Tudo abaixo mede *compatibilidade dos dados históricos com H0*. Nada aqui estima a chance de uma dezena sair no próximo sorteio: sob H0 ela é sempre 10% (6/60), qualquer que seja o histórico.

## Indicadores
| Indicador | Definição |
|---|---|
| Frequência relativa | ocorrências / total de concursos (= % de concursos em que saiu ÷ 100, pois a dezena sai no máximo 1×/concurso). Esperado sob H0: 0,10 |
| Atraso atual | concursos transcorridos desde a última ocorrência (0 = saiu no último). Se nunca saiu na janela: tamanho da janela, `never_seen=true` |
| `prob_absent_this_long_if_uniform` | 0,9^atraso: quão comum é, sob H0, uma dezena ficar ausente por tanto tempo (contexto contra a "falácia do atraso") |
| Janelas | últimos N concursos (`window`, configurável; padrão 50/100/500 via `STATS_WINDOWS`). `end_contest` recorta "como visto no concurso X" (sem dados futuros) |
| Par / trio | esperado exato por concurso: C(58,4)/C(60,6) = 1/118 e C(57,3)/C(60,6) = 1/1711 |
| Soma | referência teórica: média 183, desvio 40,58 (variância com correção de população finita) |
| Repetições | dezenas em comum entre concursos consecutivos; sob H0 ~ Hipergeométrica(60, 6, 6), média 0,6 |

## Testes
- **Intervalos de confiança:** Wilson (95% por padrão, configurável). São 60 intervalos *individuais*: ~3 deles (5%) excluirão 0,10 só por acaso.
- **Uniformidade das 60 dezenas:** qui-quadrado (df=59) **com correção de população finita 54/59**. Sem ela o teste era conservador (rejeitava ~0,7% no lugar de 5% sob dados simulados; descoberto pelos testes de calibração). Opcional: p-valor Monte Carlo (`mc_sims`, com seed) para validar a aproximação.
- **Faixas:** mesmo ajuste 54/59. **Pares de pares/ímpares** e **repetições:** qui-quadrado simples contra a hipergeométrica (categorias com esperado < 5 são agrupadas).
- **Pares e trios:** binomial bilateral por combinação (1.770 e 34.220 testes), com **Benjamini-Hochberg** (FDR) e **Bonferroni**. Interprete só as colunas ajustadas. O bilateral discreto é conservador para contagens esperadas baixas (trios ≈ 1,8).
- **Comparação entre janelas:** últimos N × anteriores. Global: qui-quadrado de homogeneidade (com 54/59). Por dezena: z de duas proporções + BH sobre 60 comparações.

## Limitações
1. Os testes só detectam desvios de H0; "não significativo" **não** prova uniformidade perfeita (poder limitado, sobretudo em janelas curtas).
2. Mesmo um desvio significativo seria descritivo e pequeno: não é base para afirmar que uma dezena "está mais propensa".
3. Muitos testes são executados no conjunto; resultados isolados devem ser lidos à luz disso (por isso BH/Bonferroni nos pares/trios; nos testes globais, aplique cautela adicional).
4. Análises exploratórias (recortes escolhidos depois de ver os dados) não têm valor confirmatório. Para confirmar, use dados ainda não vistos (concursos futuros) com hipótese fixada antes.
5. Repetições entre consecutivos usam pares de concursos sobrepostos (dependência fraca); leia como descritivo.
