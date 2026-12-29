# MegaSena Analytics

Aplicação web, para uso local, que importa os resultados oficiais da Mega-Sena, mostra estatísticas do histórico, monta conjuntos de apostas dentro de um orçamento e testa essas montagens contra o acaso.

> [!WARNING]
> **Este projeto não prevê resultados, e nenhuma estratégia aumenta a chance de ganhar.**
> Os sorteios são independentes e toda combinação de 6 dezenas tem a mesma chance: 1 em 50.063.860.
> No backtesting com 2.999 concursos reais, nenhuma das cinco estratégias se distinguiu do acaso, e em todas elas os prêmios ficaram, em média, muito abaixo do valor gasto ([resultado completo](docs/phase5-report.md)).

## Telas

| Rota | O que mostra |
|---|---|
| `/` | Panorama: último concurso, situação da importação e principais indicadores |
| `/historico` | Concursos importados, com filtros por número, dezena, período e acúmulo |
| `/estatisticas` | Frequência, atrasos, pares e ímpares, faixas, soma, repetições, pares e trios |
| `/gerador` | Monta jogos por orçamento, com cinco estratégias que só mudam a organização dos jogos. Exporta CSV e PDF |
| `/simulador` | Compara as estratégias com carteiras aleatórias nos concursos passados. Exporta CSV e PDF |

Capturas em [`docs/screens/`](docs/screens/). O preço da aposta (padrão R$ 6) é configurável e não é consultado na Caixa: confirme o valor antes de usar. O gerador produz um conjunto informal de apostas, não um Bolão CAIXA oficial.

## Como rodar

Você precisa de Docker com Docker Compose. Na raiz do repositório:

1. Crie o `.env` a partir do exemplo (`copy .env.example .env` no Prompt de Comando do Windows) e troque a senha em `POSTGRES_PASSWORD` e em `DATABASE_URL`.

   ```bash
   cp .env.example .env
   ```

2. Suba o banco, a API e o site. As migrations são aplicadas quando a API inicia.

   ```bash
   docker compose up -d --build
   ```

3. Importe os concursos da Caixa. O comando só busca os que faltam, então serve também para atualizar.

   ```bash
   docker compose exec backend python -m app.cli sync
   ```

4. Abra http://localhost:3000.

| Serviço | Endereço |
|---|---|
| Site | http://localhost:3000 |
| API (documentação interativa) | http://localhost:8000/docs |
| PostgreSQL | `localhost:5432` |

Se a porta 5432 estiver ocupada, mude `POSTGRES_PORT` e a porta em `DATABASE_URL`.

**A importação falhou com HTTP 403?** A Caixa pode recusar acessos vindos de servidores de nuvem. Rode a importação em um computador com internet comum.

**Não exponha na internet:** os bolões e as simulações não têm autenticação.

## Testes

**Backend** (Python 3.11 ou mais recente). Usa SQLite em memória e dados sintéticos.

```bash
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt    # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                       # Windows: .venv\Scripts\python
```

**Frontend** (Node 22).

```bash
cd frontend
npm ci
npm test
```

**Ponta a ponta** (Playwright). Exige a API na porta 8000 com concursos já importados.

```bash
cd frontend
npx playwright install chromium
npm run build
npm run test:e2e
```

> [!CAUTION]
> Os testes de ponta a ponta gravam no banco que a API estiver usando, inclusive o de desenvolvimento. Antes e depois da execução, eles apagam todos os bolões e simulações cujo nome começa com `[e2e]`. Não use esse prefixo nos seus.

## Estrutura

```text
backend/     API em FastAPI, importação, estatística, gerador, backtesting e testes
database/    migrations do Alembic
frontend/    site em Next.js e testes
docs/        metodologias, decisões técnicas, relatórios e capturas de tela
```

## Documentação

Tudo fica em [`docs/`](docs/):

- **Metodologia:** [estatística](docs/statistics-methodology.md), [gerador](docs/optimizer-methodology.md) e [backtesting](docs/backtesting-methodology.md)
- **Decisões técnicas:** [decisions.md](docs/decisions.md)
- **Relatórios:** [fase 1, dados](docs/phase1-report.md), [fase 2, estatística](docs/phase2-report.md), [fase 3, telas](docs/phase3-report.md), [fase 4, gerador](docs/phase4-report.md) e [fase 5, backtesting](docs/phase5-report.md)
