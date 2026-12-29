import { expect, test, type Page } from "@playwright/test";

const API = process.env.API_URL ?? "http://localhost:8000";

// O backend executa uma simulação por vez: estes testes rodam em série.
test.describe.configure({ mode: "serial" });

async function fill(page: Page, name: string) {
  await page.goto("/simulador");
  await page.getByLabel("Nome da simulação").fill(`[e2e] ${name}`);
  await page.getByLabel("Jogos por concurso").fill("5");
  await page.getByLabel("Seeds por estratégia").fill("5");
  await page.getByLabel("Carteiras aleatórias de referência").fill("50");
  await page.getByLabel("Do concurso", { exact: true }).fill("2500");
}

test("simula, mostra o relatório igual ao da API, exporta e apaga", async ({ page, request }) => {
  const errors: string[] = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await fill(page, "completa");
  await page.getByLabel("Mais frequentes").check();
  await page.getByLabel("Mais atrasadas").check();
  await page.getByRole("button", { name: "Simular" }).click();
  await expect(page).toHaveURL(/\/simulador\/\d+$/);
  await expect(page.getByRole("heading", { name: "Conclusão" })).toBeVisible({ timeout: 40_000 }); // atualiza sozinha

  const id = page.url().split("/").pop();
  const api = await (await request.get(`${API}/api/v1/backtests/${id}`)).json();
  await expect(page.getByText(api.conclusion)).toBeVisible();
  const rows = page.getByRole("table", { name: "Média de acertos por jogo" }).getByRole("row");
  await expect(rows).toHaveCount(8);
  for (const s of api.result.strategies) {
    await expect(rows.filter({ hasText: s.label })).toContainText(s.comparisons.mean_hits.strategy.toLocaleString("pt-BR", { minimumFractionDigits: 4, maximumFractionDigits: 4 }));
  }
  await expect(page.getByRole("region", { name: "Resumo da simulação" })).toContainText(api.result.data.n_contests.toLocaleString("pt-BR"));

  await page.getByRole("navigation", { name: "Estratégia detalhada" }).getByRole("link", { name: "Mais atrasadas" }).click();
  await expect(page.getByRole("heading", { name: "Mais atrasadas: diferença ao longo do tempo" })).toBeVisible();

  const text = (await page.locator("body").innerText()).toLowerCase();
  for (const banned of ["vai sair", "garantid", "recomend", "superior", "vencedora"]) expect(text).not.toContain(banned);

  const csv = await request.get(`/simulador/${id}/export?formato=csv`);
  expect(((await csv.text()).match(/\n/g) ?? []).length).toBe(1 + 7 * 5);
  const pdf = await request.get(`/simulador/${id}/export?formato=pdf`);
  expect((await pdf.body()).subarray(0, 5).toString()).toBe("%PDF-");
  expect(errors).toEqual([]);

  await page.getByRole("button", { name: "Apagar simulação" }).click();
  await expect(page).toHaveURL(/\/simulador$/);
  expect((await request.get(`${API}/api/v1/backtests/${id}`)).status()).toBe(404);
});

test("período inválido é explicado e o formulário mantém o que foi digitado", async ({ page }) => {
  await fill(page, "inválida");
  await page.getByLabel("Do concurso", { exact: true }).fill("50");
  await page.getByRole("button", { name: "Simular" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /100 concursos de histórico anterior/ })).toBeVisible();
  await expect(page.getByLabel("Nome da simulação")).toHaveValue("[e2e] inválida");
});

test("cancelar uma simulação em andamento libera a próxima", async ({ page, request }) => {
  await fill(page, "cancelada");
  await page.getByLabel("Jogos por concurso").fill("33");
  await page.getByLabel("Seeds por estratégia").fill("40");
  await page.getByRole("button", { name: "Simular" }).click();
  await expect(page.getByRole("progressbar", { name: "Progresso da simulação" })).toBeVisible();
  const id = page.url().split("/").pop();
  await page.getByRole("button", { name: "Cancelar e apagar" }).click();
  await expect(page).toHaveURL(/\/simulador$/);
  expect((await request.get(`${API}/api/v1/backtests/${id}`)).status()).toBe(404);
});

test("simulação inexistente mostra página não encontrada", async ({ page, request }) => {
  await page.goto("/simulador/99999999");
  await expect(page.getByRole("heading", { name: "Página não encontrada" })).toBeVisible();
  expect((await request.get("/simulador/abc/export")).status()).toBe(404);
});
