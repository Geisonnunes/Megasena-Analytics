# Motor de otimização de bolões — metodologia

## O que ele faz (e o que não faz)
Dado um orçamento, escolhe `n = floor(orçamento / preço)` jogos simples (6 dezenas de 1 a 60), distintos, com restrições e objetivo conforme a **estratégia**.
**Não** aumenta a chance de nenhum jogo: todas as C(60,6) = 50.063.860 combinações são equiprováveis, qualquer que seja o conjunto. O número esperado de acertos por jogo (6×6/60 = 0,6 dezenas) é o mesmo para todas as estratégias. O ganho é só de organização do conjunto (menos acertos redundantes entre os jogos, cobertura mais uniforme). O conjunto é um **arranjo informal de apostas simples**, não um Bolão CAIXA oficial (regras, cotas e tarifas próprias). O preço da aposta (padrão R$ 6,00) é hipotético e editável: confirme-o na Caixa antes de comprar.

> Nota de rastreabilidade: a especificação original (§7 e §8) não nomeia as cinco estratégias abaixo (§7 pede a estratégia inicial 11/11/11, algoritmos gulosos e busca local; §8 define quatro estratégias de *backtesting*). As cinco foram exigidas na auditoria da Fase 4 e implementadas como requisito explícito.

## As cinco estratégias
Cada uma é uma modalidade própria (restrições + objetivo + método). Pesos, perfis e `min_bands` só ajustam a estratégia escolhida; não a substituem.

| | Funcionamento técnico | Objetivo | Parâmetros configuráveis | Diferença para as demais |
|---|---|---|---|---|
| **Aleatória** (`random`) | Sorteio uniforme de jogos distintos, sem restrição e sem otimização | Nenhum: é a referência | seed; (opcional) perfis, `min_bands` | Não controla paridade, faixas nem sobreposição |
| **Equilibrada** (`balanced`) | Sorteio dentro de restrições por jogo: perfil de paridade 11/11/11 (3p/3i, 2p/4i, 4p/2i) e ≥ 4 faixas de dez tocadas | Jogos individualmente "espalhados" | seed, perfis e pesos dos perfis, `min_bands` | Restringe cada jogo, mas **não otimiza entre jogos**: sobreposição ≈ aleatória |
| **Diversificada** (`diversified`) | Guloso + busca local maximizando `-2·maior interseção -1·média -10·média((inter/5)²)` | Minimizar sobreposição = maximizar a distância de Hamming mínima | seed, pesos, `local_iterations`, método | Sem restrição de paridade; só olha interseção entre jogos |
| **Cobertura** (`coverage`) | Guloso + busca local maximizando `-0,5·maior interseção +4·dezenas cobertas -2·CV do uso +2·pares distintos` | Cobrir todas as 60 dezenas e o máximo de pares, com uso uniforme | seed, pesos, `local_iterations`, método | Prioriza cobertura de dezenas/pares e uso uniforme; a interseção máxima é secundária |
| **Híbrida** (`hybrid`, padrão) | Restrições da equilibrada (11/11/11, ≥ 4 faixas) + guloso + busca local com pontuação composta (máx 3, média 1, cobertura 2, equilíbrio 1) | Baixa sobreposição, cobertura e uso equilibrado **dentro** das restrições | seed, perfis, `min_bands`, pesos, `local_iterations`, método | Única que combina restrições por jogo com otimização entre jogos |

Catálogo completo e padrões: `GET /api/v1/pools/strategies` (fonte única também para a interface).

### Pontuação (diversificada, cobertura e híbrida)
`J(S) = - w_max·(maior interseção)/5 - w_mean·(interseção média)/6 - w_sq·média((inter/5)²) + w_cov·(dezenas distintas)/60 - w_bal·CV(uso por dezena) + w_pair·(pares distintos)/min(15n, 1770)`
Restrições rígidas (nunca violadas, nem pela busca local): jogos válidos e distintos, perfil de paridade (quando há perfis) e `min_bands`. Os termos `sq_overlap` e `pair_coverage` foram adicionados na auditoria: com apenas "maior interseção" a busca local não tem gradiente (a diversificada parava em 1,6 enquanto o ótimo é 1,0). Pesos calibrados em seeds 100–109, separadas das de teste (0–9) e do benchmark (0–99).

### Identidade a ter em mente
Soma das interseções entre todos os pares de jogos = Σ sobre as dezenas de C(uso, 2). Logo, **interseção média baixa e uso uniforme são o mesmo objetivo**; com 33 jogos todas as estratégias otimizadoras atingem o mínimo teórico de uso (18 dezenas ×4 e 42 ×3; CV = 0,1389). O que as distingue com 33 jogos é a interseção máxima e os pares distintos; com 100 jogos, também o uso.

## Métricas (todas calculadas pelo mesmo motor e exibidas na API, interface, PDF; CSV traz as métricas por jogo)
| Métrica | Definição | Observação |
|---|---|---|
| Jogos distintos | `n_games`, validado (sem duplicatas) | |
| Dezenas cobertas | dezenas (de 60) em algum jogo | cobertura de **dezenas** |
| Uso por dezena | vezes que cada dezena aparece | + mín., máx., CV |
| Interseção entre todos os pares | matriz n×n (`intersection_matrix`); histograma 0–5 cobre todos os pares; API traz os 10 pares de maior interseção | |
| Interseção média / máxima | sobre os n(n−1)/2 pares | |
| Distância de Hamming | `2 × (6 − dezenas em comum)`, conferida contra vetores binários de 60 posições | mínima e média |
| Paridade | jogos por perfil (p pares / i ímpares) | |
| Faixas | dezenas por faixa de dez (6 faixas: 01-10 … 51-60) e faixas distintas por jogo | |
| Pares distintos | pares de dezenas que aparecem juntos em algum jogo | de 1.770; máximo possível min(15n, 1.770) |
| Trios distintos | idem para trios | de 34.220; máximo possível min(20n, 34.220) |
| Cobertura combinatória de sextas | combinações de 6 dezenas no bolão (= n) | de 50.063.860: praticamente nula, como em qualquer bolão |
Cobertura de dezenas, de pares, de trios e de sextas são grandezas diferentes e aparecem separadas.

## Benchmark (reproduzível)
Comando: `cd backend && python -m scripts.benchmark_optimizer` (≈ 9 min). Resultado: `docs/optimizer-benchmark.json`.
**Equidade:** em cada cenário as cinco estratégias usam o mesmo orçamento, preço, nº de jogos, seeds e a mesma função de avaliação; nenhum dado histórico é usado. Cenário A: R$ 200 / R$ 6 = 33 jogos, custo R$ 198,00, saldo R$ 2,00, **100 seeds**. Cenário B: R$ 600 = 100 jogos, saldo R$ 0, 30 seeds. IC 95% por aproximação normal; diferenças contra a aleatória por Welch.
**Reprodutibilidade:** hashes SHA-256 dos jogos (seeds 0–2, 5 estratégias, 2 cenários) idênticos entre execuções, inclusive em processo separado.
**Referência aleatória adequada:** interseção média observada 0,605 (teoria 0,600), dezenas cobertas 58,10 (teoria 58,15), pares e trios distintos dentro do IC no cenário A. No cenário B a checagem de cobertura de dezenas ficou marcada "fora do IC" apenas porque o IC é degenerado (sempre 60; teoria 59,998; diferença 0,002, irrelevante).
**Cuidado de interpretação:** uma estratégia ganha, por construção, na métrica que otimiza. Os números abaixo medem se cada uma cumpre seu objetivo, **não** chance de ganhar.

### Cenário A — 33 jogos, 100 seeds (média ± desvio-padrão)
| Métrica | Aleatória | Equilibrada | Diversificada | Cobertura | Híbrida |
|---|---|---|---|---|---|
| Interseção máxima (↓) | 3,25 ± 0,46 | 3,12 ± 0,33 | **1,00 ± 0,00** | 1,35 ± 0,48 | 1,62 ± 0,49 |
| Interseção média (↓) | 0,605 ± 0,029 | 0,595 ± 0,034 | 0,443 | 0,443 | 0,443 |
| Hamming mínimo (↑) | 5,50 ± 0,92 | 5,76 ± 0,65 | **10,00** | 9,30 ± 0,96 | 8,76 ± 0,98 |
| Dezenas cobertas (↑) | 58,10 ± 1,25 | 58,18 ± 1,27 | 60 | 60 | 60 |
| CV do uso (↓) | 0,528 ± 0,044 | 0,511 ± 0,054 | 0,1389 | 0,1389 | 0,1389 |
| Pares distintos / máx. (↑) | 0,874 ± 0,016 | 0,877 ± 0,015 | **1,000** | 0,998 ± 0,003 | 0,991 ± 0,008 |
| Trios distintos / máx. (↑) | 0,990 | 0,991 | 1,000 | 1,000 | 1,000 |
| Tempo por geração | 0,001 s | 0,001 s | 0,72 s | 1,25 s | 0,83 s |

### Cenário B — 100 jogos, 30 seeds
| Métrica | Aleatória | Equilibrada | Diversificada | Cobertura | Híbrida |
|---|---|---|---|---|---|
| Interseção máxima (↓) | 3,83 ± 0,53 | 3,97 ± 0,41 | **2,00** | 2,23 ± 0,43 | **2,00** |
| Hamming mínimo (↑) | 4,33 | 4,07 | **8,00** | 7,53 | **8,00** |
| CV do uso (↓) | 0,301 | 0,299 | 0,061 | 0,0135 | **0,011** |
| Pares distintos / máx. (↑) | 0,675 | 0,674 | **0,887** | 0,855 | 0,755 |
| Tempo por geração | 0,002 s | 0,003 s | 2,4 s | 3,6 s | 2,6 s |

### Leitura com a variabilidade (sem superioridade fantasiosa)
- **Aleatória × Equilibrada:** diferença de interseção máxima no A (−0,13) tem IC que exclui zero, mas é pequena (≈ 0,3 DP) e some no B (+0,13, IC inclui zero); pares e uso não se distinguem. A equilibrada é, para efeito de sobreposição, equivalente à aleatória: ela só garante paridade e faixas por jogo.
- **As três otimizadoras × aleatória:** diferenças enormes e inequívocas (A: interseção máxima −1,6 a −2,25; pares +0,117 a +0,126, todos IC fora de zero).
- **Entre as otimizadoras:** com 33 jogos empatam em uso e dezenas; diferem em interseção máxima (diversificada 1,00 < cobertura 1,35 < híbrida 1,62; as DP mostram sobreposição de distribuições entre cobertura e híbrida). Com 100 jogos a cobertura e a híbrida equilibram melhor o uso (CV 0,0135 e 0,011 contra 0,061), enquanto a diversificada cobre mais pares (0,887). A híbrida paga, em pares, o preço das restrições de paridade/faixas (0,755 contra 0,887).
- Comparação com a versão anterior do benchmark (50 seeds, `greedy_local` sem restrição de faixas): interseção máxima 1,48, CV 0,139 e cobertura 60. A híbrida atual (com `min_bands=4`) dá 1,62 e CV 0,1389: coerente (a restrição adicional custa ~0,14 de interseção máxima). A versão anterior declarava `greedy_local` o "padrão" sem que a interseção máxima fosse ótima: a diversificada atual chega ao ótimo teórico.

## Limitações
- Heurística: não há prova de otimalidade; só a diversificada com 33 jogos atinge o ótimo comprovável (interseção ≤ 1 ⇒ 495 pares distintos, o máximo).
- Só apostas simples (6 dezenas); apostas múltiplas (7–20 dezenas) não implementadas.
- O preço padrão não é consultado na Caixa; a interface e o PDF avisam para confirmá-lo.
- Nenhuma métrica aqui prevê acertos. O backtesting (Fase 5) é que compararia estratégias contra simulações aleatórias equivalentes (não implementado).
