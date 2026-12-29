import { expect, test } from "@playwright/test";

const API = process.env.API_URL ?? "http://localhost:8000";

/** Todo bolão criado pelos testes leva o prefixo "[e2e]" (limpeza: DELETE FROM pool_sessions WHERE name LIKE '[e2e]%'). */
const named = async (page: import("@playwright/test").Page, name: string) => page.getByLabel("Nome do bolão").fill(`[e2e] ${name}`);

test.describe("Gerador de bolões", () => {
  test("gera o bolão padrão (R$ 200, 10 participantes) e mostra o relatório", async ({ page, request }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.goto("/gerador");
    await expect(page.getByText(/Cabem 33 jogos; saldo de R\$\s?2,00/)).toBeVisible();
    await page.getByLabel("Nome do bolão").fill("[e2e] padrão");
    await page.getByLabel("Seed (opcional)").fill("2024");
    await page.getByRole("button", { name: "Gerar jogos" }).click();
    await expect(page).toHaveURL(/\/gerador\/\d+$/);
    await expect(page.getByRole("heading", { level: 1, name: "[e2e] padrão" })).toBeVisible();

    const rows = page.getByRole("table", { name: "Jogos do bolão" }).getByRole("row");
    await expect(rows).toHaveCount(34);
    const seen = new Set<string>();
    for (const row of (await rows.all()).slice(1)) {
      const label = await row.getByRole("list").getAttribute("aria-label");
      expect(seen.has(label!), `jogo duplicado ${label}`).toBe(false);
      seen.add(label!);
    }
    const summary = page.getByRole("region", { name: "Resumo do bolão" });
    await expect(summary).toContainText("33");
    await expect(summary).toContainText(/R\$\s?198,00/);
    await expect(summary).toContainText("60 de 60");

    // o que a tela mostra bate com a API
    const id = page.url().split("/").pop();
    const api = (await (await request.get(`${API}/api/v1/pools/${id}/games`)).json()) as { games: { numbers: number[] }[]; pool: { strategy: { seed: number } } };
    expect(api.games).toHaveLength(33);
    expect(api.pool.strategy.seed).toBe(2024);
    await expect(page.getByText("Parâmetros registrados")).toBeVisible();
    await expect(page.getByText("2024", { exact: true })).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("mesma seed reproduz os mesmos jogos; seed nova muda", async ({ page }) => {
    await page.goto("/gerador");
    await named(page, "seed");
    await page.getByLabel("Seed (opcional)").fill("77");
    await page.getByRole("button", { name: "Gerar jogos" }).click();
    await expect(page).toHaveURL(/\/gerador\/\d+$/);
    const first = await page.getByRole("table", { name: "Jogos do bolão" }).innerText();
    await page.getByLabel("Seed (vazio = nova)").fill("77");
    await page.getByRole("button", { name: "Gerar de novo" }).click();
    await expect(page.getByRole("table", { name: "Jogos do bolão" })).toBeVisible();
    expect(await page.getByRole("table", { name: "Jogos do bolão" }).innerText()).toBe(first);
    await page.getByLabel("Seed (vazio = nova)").fill("78");
    await page.getByRole("button", { name: "Gerar de novo" }).click();
    await expect.poll(async () => page.getByRole("table", { name: "Jogos do bolão" }).innerText()).not.toBe(first);
  });

  test("orçamento insuficiente bloqueia o envio e explica", async ({ page }) => {
    await page.goto("/gerador");
    await page.getByLabel("Orçamento (R$)").fill("5");
    await expect(page.getByText("O orçamento não paga nenhuma aposta a esse preço.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Gerar jogos" })).toBeDisabled();
  });

  test("erro de validação do servidor aparece no formulário", async ({ page }) => {
    await page.goto("/gerador");
    await named(page, "validação");
    await page.getByLabel("Nomes dos participantes (opcional, um por linha)").fill("Ana\nBia");
    await page.getByLabel("Participantes", { exact: true }).fill("5");
    await page.getByLabel("Quantidade de jogos").fill("34");
    await page.evaluate(() => document.querySelector("form")!.setAttribute("novalidate", ""));
    await page.getByRole("button", { name: "Gerar jogos" }).click();
    await expect(page.getByRole("alert").filter({ hasText: /no máximo 33 jogos/ })).toBeVisible();
    await expect(page).toHaveURL(/\/gerador$/);
  });

  test("exporta CSV e PDF pelo servidor do frontend", async ({ page, request }) => {
    await page.goto("/gerador");
    await named(page, "exportação");
    await page.getByRole("button", { name: "Gerar jogos" }).click();
    await expect(page).toHaveURL(/\/gerador\/\d+$/);
    const base = page.url();
    const csv = await request.get(`${base}/export?formato=csv`);
    expect(csv.status()).toBe(200);
    expect(csv.headers()["content-type"]).toContain("text/csv");
    expect(((await csv.text()).match(/\n/g) ?? []).length).toBeGreaterThanOrEqual(34);
    const pdf = await request.get(`${base}/export?formato=pdf`);
    expect(pdf.headers()["content-type"]).toContain("application/pdf");
    expect((await pdf.body()).subarray(0, 5).toString()).toBe("%PDF-");
    expect((await request.get("/gerador/abc/export")).status()).toBe(404);
  });

  test("bolão inexistente mostra página não encontrada", async ({ page }) => {
    await page.goto("/gerador/99999999");
    await expect(page.getByRole("heading", { name: "Página não encontrada" })).toBeVisible();
  });

  test("as cinco estratégias estão disponíveis, explicadas e geram bolões distintos e válidos", async ({ page, request }) => {
    await page.goto("/gerador");
    const select = page.getByLabel("Estratégia", { exact: true });
    const labels = await select.locator("option").allTextContents();
    expect(labels).toEqual(["Aleatória", "Equilibrada", "Diversificada", "Cobertura", "Híbrida"]);
    const objectives = new Set<string>();
    for (const [value, label] of [["random", "Aleatória"], ["balanced", "Equilibrada"], ["diversified", "Diversificada"], ["coverage", "Cobertura"], ["hybrid", "Híbrida"]]) {
      await page.goto("/gerador");
      await select.selectOption(value);
      objectives.add(await page.getByTestId("strategy-objective").innerText());
      await named(page, `estratégia ${label}`);
      await page.getByLabel("Quantidade de jogos").fill("12");
      await page.getByLabel("Seed (opcional)").fill("5");
      await page.getByRole("button", { name: "Gerar jogos" }).click();
      await expect(page).toHaveURL(/\/gerador\/\d+$/);
      await expect(page.getByText(`Estratégia ${label}, método`)).toBeVisible();
      const id = page.url().split("/").pop();
      const api = (await (await request.get(`${API}/api/v1/pools/${id}/games`)).json()) as { pool: { strategy: { strategy: string } }; games: { numbers: number[] }[] };
      expect(api.pool.strategy.strategy).toBe(value);
      expect(new Set(api.games.map((g) => g.numbers.join(","))).size).toBe(12);
    }
    expect(objectives.size).toBe(5); // cada estratégia tem seu objetivo próprio, exibido na tela
  });

  test("relatório mostra a cobertura combinatória e as métricas, batendo com a API", async ({ page, request }) => {
    await page.goto("/gerador");
    await named(page, "métricas");
    await page.getByLabel("Seed (opcional)").fill("9");
    await page.getByRole("button", { name: "Gerar jogos" }).click();
    await expect(page).toHaveURL(/\/gerador\/\d+$/);
    const id = page.url().split("/").pop();
    const { report } = (await (await request.get(`${API}/api/v1/pools/${id}/games`)).json()) as { report: Record<string, number> };
    const cov = page.getByRole("region", { name: "Cobertura combinatória" });
    await expect(cov).toContainText(`${report.coverage} de 60`);
    await expect(cov).toContainText(report.pairs_covered.toLocaleString("pt-BR"));
    await expect(cov).toContainText(report.trios_covered.toLocaleString("pt-BR"));
    await expect(cov).toContainText("50.063.860");
    const summary = page.getByRole("region", { name: "Resumo do bolão" });
    await expect(summary).toContainText(`mínima ${report.min_hamming}`);
    await expect(summary).toContainText(`máx. ${report.max_overlap}`);
    await expect(page.getByRole("table", { name: "Pares de jogos com maior sobreposição" })).toBeVisible();
    await expect(page.getByRole("table", { name: "Jogos por perfil de paridade" })).toBeVisible();
  });

  test("a tela avisa que o preço é hipotético e que não é Bolão CAIXA oficial", async ({ page }) => {
    await page.goto("/gerador");
    await expect(page.getByText(/Confirme o preço da aposta na Caixa antes de comprar/)).toBeVisible();
    await expect(page.getByText(/não um Bolão CAIXA oficial/)).toBeVisible();
  });
});
