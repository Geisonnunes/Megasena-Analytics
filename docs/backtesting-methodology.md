# Backtesting — metodologia

## O que responde
"Nos concursos passados, esta forma de montar jogos acertou mais do que jogos aleatórios, além do que o acaso explica?" **Não** responde qual estratégia acertará mais no futuro.

Sob sorteios uniformes a resposta é conhecida de antemão: qualquer jogo tem esperança de 0,6 acerto (6 × 6/60) e a mesma chance de quadra (1 em 2.332), quina (1 em 154.518) e sena (1 em 50.063.860). As cinco estratégias do gerador nem leem o histórico. O backtesting serve para verificar isso e dizer com que precisão.

## Cronologia, sem vazamento
| Grupo | Quando os jogos são escolhidos | O que enxerga |
|---|---|---|
| Aleatória, Equilibrada, Diversificada, Cobertura, Híbrida | antes do primeiro concurso avaliado; fixos no período | nenhum sorteio |
| Mais frequentes, Mais atrasadas (controles) | de novo a cada concurso t | só os concursos anteriores a t |

Os controles sorteiam os jogos entre as 20 primeiras dezenas do ranking (empate: menor dezena). O período começa com ao menos 100 concursos de histórico anterior e tem ao menos 30 concursos. Nada depois do fim do período entra na conta.

Provas em `tests/test_backtesting_engine.py`: comparação com força bruta que só recebe os concursos anteriores; reescrever o concurso t e os seguintes não muda nenhuma escolha feita até t; um ranking adulterado para ver o próprio concurso é detectado; dados posteriores ao período não alteram o resultado.

## Comparação
1. **Referência:** 200 carteiras aleatórias (padrão) com o mesmo número de jogos, nos mesmos concursos e com seeds próprias. A "Aleatória" testada usa outras seeds e funciona como controle negativo.
2. **Diferença por concurso:** média da estratégia (entre seeds) menos média da referência.
3. **Erro-padrão:** variância das diferenças entre concursos, dividida pelo número de concursos, mais o excesso de variância entre carteiras. Mais seeds reduzem o ruído da geração, mas não criam histórico.
4. **Teste:** t bilateral; Bonferroni sobre estratégias × (acertos por jogo, quadra ou mais por jogo). Benjamini-Hochberg também é gravado.
5. **Menor diferença detectável** (poder de 80%): informa o que a simulação seria incapaz de ver. "Compatível com o acaso" não é prova de igualdade.

### Calibração (sorteios sintéticos)
| Situação | Rejeições a 5% |
|---|---|
| Sorteios uniformes, estratégia aleatória | 6 de 300 (2%): conservador |
| Sorteios viciados, estratégia aleatória | 2 de 40; só com o erro entre concursos seriam 23 de 40 |

O segundo caso importa porque o histórico real rejeita a uniformidade perfeita (p ≈ 0,003, Fase 2). Com sorteios viciados o controle "mais frequentes" é detectado, então o teste não é cego.

## Resultado com o histórico real
Nos 2.999 concursos de 101 a 3099, com os valores padrão, nenhuma das cinco estratégias se distinguiu do acaso. A maior diferença foi de +0,0007 acerto por jogo (IC de 95%: −0,0007 a +0,0021), e a simulação detectaria, com poder de 80%, diferenças a partir de 0,0005 a 0,0020 conforme a estratégia. Tabelas completas em `phase5-report.md`.

## O que a organização dos jogos muda
Diversificada, Cobertura e Híbrida tornam o total de acertos mais regular entre concursos e elevam um pouco o acerto do melhor jogo. É efeito de sobreposição menor, previsto pela matemática. Não altera a média, a taxa esperada de prêmios por jogo nem o retorno esperado, e por isso aparece fora dos testes de desempenho. No histórico real esse efeito foi de +0,045 a +0,048 acerto no melhor jogo, com p minúsculo. O p baixo confirma o efeito da sobreposição, não que a estratégia acerte mais.

## Reprodutibilidade
Mesma seed base, mesmos parâmetros e mesmos concursos dão o mesmo resultado. Cada estratégia tem sua sequência de seeds, independente das demais escolhidas. O relatório grava o SHA-256 dos dados e dos jogos. Trocar a versão do NumPy pode mudar os jogos.

## Limitações
- Um único histórico: nenhuma simulação substitui concursos ainda não realizados.
- Rodar várias simulações e escolher a mais favorável anula a correção de múltiplas comparações, que vale dentro de cada uma.
- Só apostas simples de 6 dezenas.
- Custo a preço único configurável (padrão R$ 6, confirmar na Caixa). Prêmios de quadra e quina são nominais e ignoram que o bilhete simulado dividiria o prêmio. Acertos em faixa sem valor registrado contam zero e são informados no CSV.
