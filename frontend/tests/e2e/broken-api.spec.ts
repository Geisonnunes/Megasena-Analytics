import { expect, test } from "@playwright/test";

// Servidor iniciado com API_URL apontando para uma porta sem serviço.
for (const url of ["/", "/historico", "/estatisticas"]) {
  test(`falha da API é explícita em ${url}, sem dados de substituição`, async ({ page }) => {
    const response = await page.goto(url);
    expect(response?.status()).toBe(200);
    const alert = page.getByRole("alert").first();
    await expect(alert).toContainText(/Não foi possível/);
    await expect(alert).toContainText(/backend|API/);
    const body = await page.locator("body").innerText();
    expect(body).not.toMatch(/3\.099|Concurso 3099/); // nenhum número "de enfeite"
    await expect(page.getByRole("list", { name: /Desvio de cada dezena/ })).toHaveCount(0);
  });
}

test("gerador: sem a API não há estratégias nem bolões; a falha é explícita e nenhum formulário de enfeite aparece", async ({ page }) => {
  await page.goto("/gerador");
  await expect(page.getByRole("alert").filter({ hasText: "Não foi possível carregar as estratégias" })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Não foi possível listar os bolões" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Gerar jogos" })).toHaveCount(0);
});

test("simulador: sem a API a falha é explícita e não há formulário de enfeite", async ({ page }) => {
  await page.goto("/simulador");
  await expect(page.getByRole("alert").filter({ hasText: "Não foi possível carregar as estratégias" })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Não foi possível listar as simulações" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Simular" })).toHaveCount(0);
});
