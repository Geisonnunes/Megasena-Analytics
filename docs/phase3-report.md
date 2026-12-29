# Fase 3 — Dashboard (relatório)

## Entregue
- **Panorama:** último concurso, estado da sincronização, 4 indicadores, volante de desvios das 60 dezenas, evolução de uma dezena (IC 95%), média móvel da soma, pares/ímpares e faixas (observado × esperado).
- **Histórico:** filtros (concurso, dezena, período, acumulou, ordem), destaque da dezena, paginação.
- **Estatísticas:** abas Frequência, Atrasos, Pares e ímpares, Faixas, Soma, Repetições, Pares e trios; recorte por janela e "até o concurso".
- `loading`, `error` e `not-found`; Dockerfile (standalone) e serviço `frontend` no compose.
- Backend: endpoints `/statistics/evolution`, `/contests/sync/health`, filtros extras em `/contests`, `z_score` em frequência.

## Testes (resultado real)
| Suíte | Resultado |
|---|---|
| Backend Pytest | 92 passed |
| Frontend Vitest (unidade + componentes) | 35 passed |
| Playwright e2e (desktop, mobile, API fora do ar) | 22 passed |
| `tsc --noEmit`, `eslint`, `next build` | sem erros nem avisos |
O e2e confere contra a API real: último concurso, total de concursos, soma das ocorrências = 6 × concursos, filtro por dezena, erro de console/hidratação, ausência de linguagem preditiva, sem rolagem horizontal no celular e erro explícito com backend indisponível.

## Problemas achados e corrigidos
Função passada de Server para Client Component (500); `<p>` aninhado causando erro de hidratação #418; `-0` em `bucket()`; contraste do volante (mínimo medido 3,83 → 4,53); rótulos sobrepostos nos gráficos (legendas em HTML); eixos com marcas irregulares; fuso horário divergente entre servidor e navegador.

## Arquivos
Criados: `frontend/` inteiro (`app/`, `components/`, `lib/`, `services/`, `types/`, `tests/`, `Dockerfile`, configs Vitest/Playwright), `docs/phase3-report.md`, `docs/screens/*`. Modificados: `docker-compose.yml`, `README.md`, `docs/decisions.md`, `backend/app/{api,schemas,repositories,statistics,services}` (itens acima) e testes do backend.
Capturas: `docs/screens/dashboard-desktop.png`, `dashboard-mobile.png`, `historico-desktop.png`, `estatisticas-frequencia.png`.

## Limitações conhecidas
- Gerador e Simulador (Fases 4 e 5) não existem; não há links para eles.
- O e2e depende de backend com dados reais importados e de build prévio.
- `next start` avisa que `output: standalone` prefere `node .next/standalone/server.js` (o contêiner já usa este).
- Sem teste visual automatizado (regressão de pixels); a revisão visual foi manual, em 1280 px e 390 px.
- Select de ordem e rótulos longos foram encurtados; não há tema claro.
