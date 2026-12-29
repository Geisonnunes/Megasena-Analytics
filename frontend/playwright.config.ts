import { defineConfig, devices } from "@playwright/test";

const REAL = process.env.E2E_BASE_URL ?? "http://localhost:3100";
const BROKEN = "http://localhost:3101";

export default defineConfig({
  testDir: "./tests/e2e",
  // Nenhum registro "[e2e]" fica no banco: limpa restos de execuções interrompidas e o que esta criar.
  globalSetup: "./tests/e2e/cleanup.ts",
  globalTeardown: "./tests/e2e/cleanup.ts",
  timeout: 45_000,
  expect: { timeout: 15_000 }, // a geração de jogos é CPU-bound no backend e fica mais lenta com testes em paralelo
  fullyParallel: true,
  reporter: [["list"]],
  use: { baseURL: REAL, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } }, testIgnore: /mobile|broken/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile/ },
    { name: "broken-api", use: { ...devices["Desktop Chrome"], baseURL: BROKEN }, testMatch: /broken/ },
  ],
  // Exige `npm run build` e o backend (API_URL) no ar. Reaproveita servidores já iniciados.
  webServer: [
    { command: "npx next start -p 3100", url: REAL, reuseExistingServer: true, env: { API_URL: process.env.API_URL ?? "http://localhost:8000" } },
    { command: "npx next start -p 3101", url: BROKEN, reuseExistingServer: true, env: { API_URL: "http://127.0.0.1:9" } },
  ],
});
