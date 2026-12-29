import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DrawNumbers } from "@/components/draw-numbers";
import { ErrorState } from "@/components/error-state";
import { FiguresPanel } from "@/components/figures-panel";
import { SimpleTable } from "@/components/simple-table";
import { SyncPanel } from "@/components/sync-panel";
import { Volante } from "@/components/volante";
import { ApiError } from "@/services/api";
import type { FrequencyRow, SyncHealth } from "@/types/api";

const row = (n: number, z: number): FrequencyRow => ({
  number: n, occurrences: 300 + n, relative_frequency: 0.1, percent_of_contests: 10, expected_occurrences: 309.9, z_score: z,
  ci_low: 0.09, ci_high: 0.11, ci_excludes_expected: false, last_occurrence_contest: 3000, last_occurrence_date: "2026-01-01",
  current_delay: 3, never_seen: false, prob_absent_this_long_if_uniform: 0.7,
});

describe("DrawNumbers", () => {
  it("mostra as dezenas com dois dígitos e rótulo acessível", () => {
    render(<DrawNumbers numbers={[4, 5, 30, 33, 41, 52]} />);
    const list = screen.getByRole("list", { name: /Dezenas sorteadas: 04, 05, 30, 33, 41, 52/ });
    expect(within(list).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["04", "05", "30", "33", "41", "52"]);
  });
  it("destaca a dezena pesquisada", () => {
    render(<DrawNumbers numbers={[4, 10, 30, 33, 41, 52]} size="sm" highlight={10} />);
    expect(screen.getByText("10").className).toMatch(/text-gold/);
    expect(screen.getByText("04").className).not.toMatch(/text-gold/);
  });
});

describe("Volante", () => {
  const items = Array.from({ length: 60 }, (_, i) => row(i + 1, i === 9 ? 3.3 : i === 25 ? -3.6 : 0.2));
  it("renderiza as 60 dezenas na ordem do volante, com descrição textual do desvio", () => {
    render(<Volante items={items} />);
    const cells = screen.getAllByRole("listitem").filter((li) => li.hasAttribute("aria-label"));
    expect(cells).toHaveLength(60);
    expect(cells[9]).toHaveAttribute("aria-label", expect.stringMatching(/Dezena 10: 310 ocorrências, \+3,3 desvios-padrão, bem acima do esperado/));
    expect(cells[25]).toHaveAttribute("aria-label", expect.stringMatching(/Dezena 26.*−3,6.*bem abaixo/));
  });
  it("explica que o desvio não tem valor de previsão", () => {
    render(<Volante items={items} />);
    expect(screen.getByText(/sem valor de previsão/)).toBeInTheDocument();
  });
});

describe("ErrorState", () => {
  it("mostra a mensagem da API em um alerta, sem dados", () => {
    render(<ErrorState error={new ApiError("Não foi possível conectar à API em http://x.")} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Não foi possível conectar à API");
    expect(alert).toHaveTextContent("Recarregue a página");
  });
  it("usa texto genérico para erros desconhecidos", () => {
    render(<ErrorState error={new Error("segredo interno")} />);
    expect(screen.getByRole("alert")).not.toHaveTextContent("segredo interno");
  });
});

describe("SyncPanel", () => {
  const base: SyncHealth = {
    last_run: { id: 1, status: "success", started_at: "2026-12-29T10:00:00Z", finished_at: "2026-12-29T10:01:00Z", remote_latest: 3099, attempted: 0, inserted: 0, rejected: 0, message: null },
    total_contests: 3099, latest_contest: 3099, remote_latest: 3099, behind_remote: false, open_errors: 0, open_warnings: 906,
  };
  it("mostra estado com texto (não só cor) e contagens", () => {
    render(<SyncPanel health={base} />);
    expect(screen.getByText("Concluída")).toBeInTheDocument();
    expect(screen.getByText("3.099")).toBeInTheDocument();
    expect(screen.getByText("906")).toBeInTheDocument();
  });
  it("sinaliza base defasada e falha", () => {
    render(<SyncPanel health={{ ...base, behind_remote: true, latest_contest: 3000, last_run: { ...base.last_run!, status: "failed", message: "boom" } }} />);
    expect(screen.getByText("Falhou")).toBeInTheDocument();
    expect(screen.getByText(/Defasada \(base em #3000\)/)).toBeInTheDocument();
    expect(screen.getByText("boom")).toBeInTheDocument();
  });
  it("trata ausência de sincronização", () => {
    render(<SyncPanel health={{ ...base, last_run: null }} />);
    expect(screen.getByText(/Nenhuma sincronização registrada/)).toBeInTheDocument();
  });
});

describe("SimpleTable e FiguresPanel", () => {
  it("renderiza cabeçalhos com escopo e células", () => {
    render(<SimpleTable caption="Teste" rowKey={(r) => r.a} rows={[{ a: 1 }, { a: 2 }]} columns={[{ header: "A", cell: (r) => r.a }]} />);
    expect(screen.getByRole("columnheader", { name: "A" })).toHaveAttribute("scope", "col");
    expect(screen.getAllByRole("row")).toHaveLength(3);
  });
  it("lista indicadores como definições", () => {
    render(<FiguresPanel label="Indicadores" figures={[{ label: "Concursos", value: "3.099", note: "desde 1996" }]} />);
    expect(screen.getByRole("region", { name: "Indicadores" })).toBeInTheDocument();
    expect(screen.getByText("Concursos").tagName).toBe("DT");
  });
});
