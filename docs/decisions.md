# Decisões técnicas — Fase 1

1. **Fonte substituível.** `ContestSource` (Protocol) define `fetch_latest`, `fetch_contest` e `parse`. A Caixa é só uma implementação (`CaixaMegaSenaClient`); não há SLA para o endpoint, então o cliente usa timeout, retry com backoff exponencial + jitter (5xx/429/rede), sem retry em 404 e rejeita respostas não-JSON.
2. **Validação em duas camadas.** Pydantic (`ContestRecord`) rejeita: ≠ 6 dezenas, repetidas, fora de 1–60, data inválida/anterior a 11/03/1996/futura, número do concurso diferente do solicitado, faixas duplicadas. O banco repete as regras possíveis (UNIQUE, CHECK 1–60). A regra "exatamente 6 por concurso" é verificada pela auditoria (`services/integrity.py`), que não confia no caminho de importação.
3. **Nada é descartado em silêncio.** Falhas viram linhas em `contest_issues` (com o JSON bruto quando há). Dezenas inválidas → concurso **não** é gravado (`error`). Inconsistência de premiação (ex.: acumulado × ganhadores da sena) → concurso gravado + `warning`.
4. **Histórico imutável.** A sincronização só insere concursos ausentes. Se a fonte devolver dados diferentes do gravado, registra `source_changed` e mantém o original.
5. **Dado bruto preservado** em `contests.raw_response` (JSONB), permitindo reprocessar sem nova consulta.
6. **Uma sincronização por vez** (`sync_runs.status='running'` bloqueia outra; HTTP 409). Limitação: se o processo morrer no meio, o registro fica `running` até ser corrigido manualmente.
7. **Concorrência limitada** (`IMPORT_WORKERS`, padrão 4) para não sobrecarregar a Caixa; a gravação é feita em uma única thread, em lotes de 100.
8. **Tabelas extras** `sync_runs` e `contest_issues` (necessárias para "última sincronização" e "concursos com inconsistências"). As demais tabelas da especificação já existem no schema, mas ficam vazias até suas fases.
9. **Endpoint administrativo** protegido por `X-API-Key` (comparação em tempo constante), desabilitado quando a chave não está configurada.
10. **Alembic na raiz** (`alembic.ini`), porque o Alembic não aceita `..` no caminho de templates; migrations ficam em `database/migrations` como na especificação. Um teste garante que `alembic upgrade head` ≡ modelos.

## Limitações estatísticas (valem para todo o projeto)
Os sorteios são independentes e uniformes; frequência, atraso e coocorrência são **descrições do passado**, sem poder preditivo. Nenhuma tela ou relatório pode sugerir o contrário.

# Decisões técnicas — Fase 2
11. **Cálculos centralizados no backend** (NumPy/SciPy); o motor não acessa o banco (`Draws` em memória), o que o torna testável contra força bruta. Pandas não foi adicionado (sem necessidade).
12. **Referência = H0 uniforme sem reposição.** Valores esperados exatos (hipergeométrica; pares 1/118; trios 1/1711). O qui-quadrado de contagens agregadas usa correção de população finita 54/59, descoberta necessária por teste de calibração.
13. **Múltiplas comparações:** BH e Bonferroni sempre expostos junto ao p-valor bruto em pares/trios.
14. **Reprodutibilidade:** `end_contest` evita dados futuros; Monte Carlo usa `seed` registrada em `analysis_runs`.
15. **Persistência só do histórico completo** (tabelas da especificação); janelas sob demanda. `analysis_runs` guarda parâmetros e resultados de cada recálculo.
16. **Sem linguagem preditiva:** toda resposta de estatística carrega `notes` com a interpretação; `prob_absent_this_long_if_uniform` existe para desfazer a falácia do atraso.

# Decisões técnicas — Fase 3
17. **Servidor consulta a API; navegador não.** Sem CORS e sem expor a URL do backend. Falha da API vira estado de erro explícito, nunca dado de substituição.
18. **Filtros e abas na URL** (formulários GET nativos): links compartilháveis, sem estado cliente. Gráficos recebem apenas dados e um enum de formato serializável.
19. **Volante** (grade 6×10 como o bilhete) colorido pelo z-score vindo do backend, escala divergente azul↔ouro em 7 faixas com contraste de texto ≥ 4,5:1 (testado). Cores de dados validadas com o validador do skill de dataviz.
20. **Acessibilidade:** todo gráfico tem `role="img"`, rótulo e "Ver como tabela"; status sempre com ícone e texto; link de pular conteúdo; movimento reduzido respeitado.
21. **Fuso fixo** (America/Sao_Paulo) nas datas com hora, para texto idêntico em qualquer servidor.
22. **Dependências:** recharts e shadcn/ui (conforme especificação). Sem `@vitejs/plugin-react` (conflito de peer; Vitest compila JSX sozinho).

# Decisões técnicas — Fase 4
23. **`optimizer` independente de banco e web** (NumPy puro, determinístico dada a seed), como pede a especificação; serviço e API só persistem e expõem.
24. **Sem viés por histórico:** o gerador não escolhe dezenas "quentes" ou "frias". A estratégia só organiza o conjunto (sobreposição, cobertura, equilíbrio de uso). Estratégias baseadas em frequência/distribuição ficam para o backtesting (Fase 5), onde serão avaliadas contra o acaso.
25. **Pontuação configurável e documentada** (4 pesos). Restrições rígidas (jogos válidos, distintos, perfil de paridade) nunca entram na pontuação: a busca local só troca dezenas de mesma paridade.
26. **Seed sempre registrada** em `pool_sessions.strategy` com todos os parâmetros; a mesma seed reproduz os mesmos jogos. Regerar substitui os jogos (sem acumular).
27. **Orçamento em `Decimal`**; contribuições dividem o total exatamente (o centavo restante vai ao último participante). Limites de entrada (orçamento ≤ R$ 10.000, ≤ 300 jogos, ≤ 100 participantes) evitam abuso de CPU.
28. **PDF com `fpdf2`** (única dependência nova; biblioteca Python livre, fonte Helvetica embutida cobre o português). CSV com BOM UTF-8 e neutralização de fórmulas (`=`, `+`, `-`, `@`) nos textos livres.
29. **Exportação via servidor do Next** (rota proxy), mantendo a regra de que o navegador não fala com o backend.
30. **Sem autenticação nos bolões:** ferramenta local de usuário único; endpoints de escrita de bolão não são administrativos. Documentado como limitação para qualquer implantação pública.

# Decisões técnicas — auditoria da Fase 4
31. **Cinco estratégias como modalidades próprias** (`random`, `balanced`, `diversified`, `coverage`, `hybrid`), cada uma com restrições, objetivo e método próprios; pesos, perfis e `min_bands` apenas ajustam a escolhida. Nota de rastreabilidade: a especificação original (seções 7 e 8) não nomeia estas cinco; elas foram exigidas na auditoria e implementadas como requisito explícito.
32. **`profiles=[]` significa "sem controle de paridade"** (necessário para a aleatória verdadeira); omitir `profiles` usa o padrão da estratégia. A API tem `GET /pools/strategies` como fonte única do catálogo (a interface não duplica descrições).
33. **Nova restrição `min_bands`** (faixas de dez tocadas por jogo, 0 a 6) e **novos termos de pontuação** `pair_coverage` e `sq_overlap`. A penalidade suave `sq_overlap` foi necessária porque "maior interseção" sozinha tem platô e a busca local não a otimizava (diversificada ficava em 1,6 contra 1,0 ótimo). Pesos calibrados em seeds 100 a 109, separadas das usadas em testes (0 a 9) e no benchmark (0 a 99).
34. **Limite de 300 jogos também quando `n_games` é omitido:** a API rejeita (422) em vez de truncar em silêncio.
35. **Seis faixas de dez** (01-10 ... 51-60). Um erro inicial (10 faixas) foi pego na inspeção visual do PDF e corrigido.
36. **Identidade que explica resultados:** a soma das interseções entre todos os pares de jogos é igual a soma sobre as dezenas de C(uso, 2). Logo, interseção média baixa e uso uniforme são o mesmo objetivo; com 33 jogos todas as estratégias otimizadoras atingem o mínimo teórico de uso (CV 0,1389). As estratégias só se distinguem em interseção máxima e pares distintos (33 jogos) e também em uso (100 jogos).

# Decisões técnicas — Fase 5
37. **A unidade estatística é o concurso, não a seed.** O histórico é um só: 100 seeds sobre os mesmos sorteios não são 100 amostras independentes. A diferença é pareada por concurso e o erro-padrão soma a variação entre carteiras (dois fatores cruzados). Sem a segunda parcela, sorteios sintéticos viciados fizeram a estratégia aleatória "vencer" o acaso em 23 de 40 simulações; com ela, em 2 de 40.
38. **Carteira fixa por seed** para as cinco estratégias do gerador: os jogos são gerados antes do primeiro concurso avaliado e valem para todo o período. Refazê-los a cada concurso custaria cerca de 1 s por carteira e por concurso e equivaleria a usar mais seeds, já que elas não leem o histórico.
39. **Dois controles históricos** (`frequent`, `delayed`), opcionais e só no backtesting. Cumprem a decisão 24 e dão conteúdo à proteção contra vazamento. Não entram no gerador. A seção 8 da especificação, que define as estratégias de backtesting, não estava disponível nesta fase: conferir se pede outras.
40. **Quem lê sorteios fica isolado** em `backtesting/history.py`. O ranking do concurso t usa só t-1 para trás; o sorteio das posições nem recebe os sorteios.
41. **Uma família de testes por simulação** (estratégias × duas métricas de desempenho), com Bonferroni para a conclusão. A taxa de quadras só é testada com ao menos 30 quadras esperadas.
42. **Sem retorno percentual.** Dividir prêmios nominais de 30 anos por um custo a preço de hoje daria um número sem sentido econômico. Senas são contadas, sem valor atribuído.
43. **Execução em segundo plano no próprio processo** (como a sincronização), uma por vez, com progresso e sinal de vida. Sem sinal por 10 minutos, a simulação é marcada como falha e não bloqueia as próximas. Fila externa seria excesso para uma ferramenta local.
44. **`DELETE` para simulações e bolões:** permite cancelar, e é o que faz os e2e não deixarem dados no banco. Sem autenticação, como o resto dos bolões (decisão 30).
