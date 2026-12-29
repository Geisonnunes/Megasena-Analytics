import { expect, test } from "@playwright/test";

for (const url of ["/", "/historico", "/estatisticas", "/estatisticas?aba=combinacoes", "/estatisticas?aba=soma", "/gerador", "/simulador"]) {
  test(`sem rolagem horizontal da página em tela estreita: ${url}`, async ({ page }) => {
    await page.goto(url);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const { scroll, inner } = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, inner: window.innerWidth }));
    expect(scroll).toBeLessThanOrEqual(inner);
  });
}

test("volante cabe e as 60 dezenas continuam acessíveis no celular", async ({ page }) => {
  await page.goto("/");
  const cells = page.getByRole("list", { name: /Desvio de cada dezena/ }).getByRole("listitem");
  await expect(cells).toHaveCount(60);
  const box = await cells.first().boundingBox();
  expect(box!.width).toBeGreaterThanOrEqual(28);
});
