import { expect, test, type Page } from "@playwright/test";

const API = process.env.API_URL ?? "http://localhost:8000";

/** Falha o teste se houver erro de console (inclui erros de hidratação do React) ou resposta 5xx. */
function watch(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => m.type() === "error" && problems.push(`console: ${m.text()}`));
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
  return problems;
}

test.describe("Panorama", () => {
  test("mostra o último concurso real, o estado da sincronização e o volante", async ({ page, request }) => {
    const problems = watch(page);
    const latest = (await (await request.get(`${API}/api/v1/contests/latest`)).json()) as { contest_number: number; numbers: number[] };
    await page.goto("/");

    await expect(page.getByRole("heading", { level: 1, name: "Panorama" })).toBeVisible();
    await expect(page.getByRole("heading", { name: new RegExp(`Concurso ${latest.contest_number}`) })).toBeVisible();
    const drawn = latest.numbers.map((n) => String(n).padStart(2, "0")).join(", ");
    await expect(page.getByRole("list", { name: `Dezenas sorteadas: ${drawn}` })).toBeVisible();

    const sync = page.getByRole("region", { name: "Estado da sincronização" });
    await expect(sync).toContainText(/Concluída|Parcial|Falhou|Em andamento/);
    await expect(sync).toContainText("Concursos na base");

    const volante = page.getByRole("list", { name: /Desvio de cada dezena/ });
    await expect(volante.getByRole("listitem")).toHaveCount(60);
    expect(problems).toEqual([]);
  });

  test("os números exibidos batem com a API (nada é inventado no cliente)", async ({ page, request }) => {
    const health = (await (await request.get(`${API}/api/v1/contests/sync/health`)).json()) as { total_contests: number };
    await page.goto("/");
    const indicators = page.getByRole("region", { name: "Indicadores", exact: true });
    await expect(indicators).toContainText(health.total_contests.toLocaleString("pt-BR"));
  });

  test("seletor de dezena atualiza o gráfico de evolução", async ({ page }) => {
    await page.goto("/");
    await page.getByLabel("Dezena", { exact: true }).selectOption("26");
    await page.getByRole("button", { name: "Atualizar" }).click();
    await expect(page).toHaveURL(/dezena=26/);
    await expect(page.getByRole("heading", { name: "Evolução da dezena 26" })).toBeVisible();
  });
});

test.describe("Histórico", () => {
  test("filtra por dezena, destaca e pagina", async ({ page, request }) => {
    const problems = watch(page);
    const api = (await (await request.get(`${API}/api/v1/contests?number=10&limit=25`)).json()) as { total: number };
    await page.goto("/historico");
    await page.getByLabel("Dezena sorteada").selectOption("10");
    await page.getByRole("button", { name: "Filtrar" }).click();
    await expect(page).toHaveURL(/dezena=10/);
    await expect(page.getByText(new RegExp(`${api.total.toLocaleString("pt-BR")} concursos`))).toBeVisible();

    const rows = page.getByRole("row").filter({ has: page.getByRole("cell") });
    expect(await rows.count()).toBe(25);
    for (const row of await rows.all()) await expect(row.getByRole("listitem").filter({ hasText: "10" }).first()).toBeVisible();

    await page.getByRole("link", { name: "Próxima página" }).click();
    await expect(page).toHaveURL(/pagina=2/);
    await expect(page.getByText(/Página 2 de/)).toBeVisible();
    expect(problems).toEqual([]);
  });

  test("pesquisa por número de concurso", async ({ page }) => {
    await page.goto("/historico?concurso=1");
    const row = page.getByRole("row").filter({ has: page.getByRole("cell", { name: "1", exact: true }) });
    await expect(row).toContainText("11/03/1996");
    await expect(row.getByRole("list")).toHaveAccessibleName("Dezenas sorteadas: 04, 05, 30, 33, 41, 52");
  });

  test("período inválido e filtro sem resultados têm mensagens úteis", async ({ page }) => {
    await page.goto("/historico?de=2026-02-01&ate=2026-01-01");
    await expect(page.getByRole("alert").filter({ hasText: "data inicial é posterior" })).toBeVisible();
    await page.goto("/historico?concurso=999999");
    await expect(page.getByRole("heading", { name: "Nenhum concurso encontrado" })).toBeVisible();
    await page.getByRole("link", { name: "Ver todos os concursos" }).click();
    await expect(page).toHaveURL(/\/historico$/);
  });
});

test.describe("Estatísticas", () => {
  test("percorre todas as abas sem erros", async ({ page }) => {
    const problems = watch(page);
    await page.goto("/estatisticas");
    for (const aba of ["Atrasos", "Pares e ímpares", "Faixas", "Soma", "Repetições", "Pares e trios", "Frequência"]) {
      await page.getByRole("navigation", { name: "Seções de estatísticas" }).getByRole("link", { name: aba, exact: true }).click();
      await expect(page.getByRole("navigation", { name: "Seções de estatísticas" }).getByRole("link", { name: aba, exact: true })).toHaveAttribute("aria-current", "page");
      // "Pares e trios" é uma tabela com busca; as demais abas trazem gráfico.
      if (aba !== "Pares e trios") await expect(page.getByRole("img").first()).toBeVisible();
      else await expect(page.getByRole("table").first()).toBeVisible();
    }
    expect(problems).toEqual([]);
  });

  test("frequência: 60 linhas e soma das ocorrências = 6 × concursos (integridade)", async ({ page }) => {
    await page.goto("/estatisticas");
    const table = page.getByRole("table", { name: "Frequência de cada dezena" });
    const rows = table.getByRole("row");
    await expect(rows).toHaveCount(61);
    let sum = 0;
    for (const r of (await rows.all()).slice(1)) sum += Number((await r.getByRole("cell").nth(1).innerText()).replace(/\./g, ""));
    const n = Number((await page.getByText(/concursos, de/).first().innerText()).match(/([\d.]+) concursos/)![1].replace(/\./g, ""));
    expect(sum).toBe(6 * n);
  });

  test("janela e recorte 'até o concurso' alteram o escopo", async ({ page }) => {
    await page.goto("/estatisticas");
    await page.getByLabel("Período analisado").selectOption("100");
    await page.getByLabel("Até o concurso").fill("2000");
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(page).toHaveURL(/janela=100/);
    await expect(page).toHaveURL(/ate=2000/);
    await expect(page.getByText("100 concursos, de")).toBeVisible();
    await expect(page.getByText(/Exibindo: últimos 100 concursos, até o concurso 2000/)).toBeVisible();
  });

  test("pares e trios: correção de múltiplas comparações e distribuição por ano", async ({ page }) => {
    await page.goto("/estatisticas?aba=combinacoes");
    await expect(page.getByText(/Foram testadas 1\.770 combinações/)).toBeVisible();
    await expect(page.getByText(/Benjamini-Hochberg/)).toBeVisible();
    await page.getByLabel("Dezena 1").fill("4");
    await page.getByLabel("Dezena 2").fill("17");
    await page.getByRole("button", { name: "Ver distribuição por ano" }).click();
    await expect(page.getByRole("heading", { name: "Combinação 04 17 por ano" })).toBeVisible();
    await page.goto("/estatisticas?aba=combinacoes&tipo=trios");
    await expect(page.getByText(/Foram testadas 34\.220 combinações/)).toBeVisible();
  });

  test("tabela alternativa de gráfico está disponível", async ({ page }) => {
    await page.goto("/estatisticas?aba=paridade");
    await page.getByText("Ver como tabela").click();
    await expect(page.getByRole("table", { name: "Pares e ímpares" })).toBeVisible();
  });
});

test.describe("Acessibilidade e linguagem", () => {
  test("link de pular para o conteúdo e navegação marcada", async ({ page }) => {
    await page.goto("/");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Ir para o conteúdo" })).toBeFocused();
    await expect(page.getByRole("navigation", { name: "Principal" }).getByRole("link", { name: "Panorama" })).toHaveAttribute("aria-current", "page");
  });

  test("nenhuma página sugere previsão e todas trazem o aviso de interpretação", async ({ page }) => {
    for (const url of ["/", "/historico", "/estatisticas", "/estatisticas?aba=atrasos", "/estatisticas?aba=combinacoes"]) {
      await page.goto(url);
      const text = (await page.locator("body").innerText()).toLowerCase();
      expect(text).toContain("nenhuma análise aqui indica qual dezena sairá");
      for (const banned of ["vai sair", "próximo número", "garantid", "dezenas quentes", "dezenas frias", "recomend"]) {
        expect(text, `${url} contém "${banned}"`).not.toContain(banned);
      }
    }
  });
});
