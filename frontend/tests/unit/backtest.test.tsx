import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { BacktestStrategyInfo } from "@/types/api";

const { create } = vi.hoisted(() => ({ create: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: (u: string) => { throw new Error(`REDIRECT ${u}`); } }));
vi.mock("@/services/api", async (orig) => ({ ...(await orig<object>()), api: { createBacktest: create } }));
import { createBacktestAction } from "@/app/simulador/actions";
import { BacktestForm } from "@/components/backtest-form";
import { ForestPlot } from "@/components/charts/forest";
import { ApiError } from "@/services/api";

const S: BacktestStrategyInfo[] = [
  { key: "random", label: "Aleatória", objective: "Referência.", uses_history: false },
  { key: "hybrid", label: "Híbrida", objective: "Composta.", uses_history: false },
  { key: "frequent", label: "Mais frequentes", objective: "Controle.", uses_history: true },
];

function form(entries: [string, string][]) {
  const f = new FormData();
  entries.forEach(([k, v]) => f.append(k, v));
  return f;
}

describe("BacktestForm", () => {
  it("marca as estratégias do gerador e deixa os controles históricos opcionais", () => {
    render(<BacktestForm strategies={S} />);
    expect(screen.getByLabelText("Aleatória")).toBeChecked();
    expect(screen.getByLabelText("Mais frequentes")).not.toBeChecked();
    expect(screen.getByLabelText("Preço da aposta (R$)")).toHaveValue("6");
    expect(screen.getByText(/confirme na Caixa/)).toBeInTheDocument();
  });

  it("não permite simular sem estratégia", () => {
    render(<BacktestForm strategies={S} />);
    fireEvent.click(screen.getByLabelText("Aleatória"));
    fireEvent.click(screen.getByLabelText("Híbrida"));
    expect(screen.getByRole("button", { name: "Simular" })).toBeDisabled();
  });
});

describe("createBacktestAction", () => {
  it("envia só o que foi preenchido, aceita vírgula decimal e leva à simulação", async () => {
    create.mockResolvedValueOnce({ id: 7 });
    const f = form([["name", " A "], ["strategies", "random"], ["strategies", "hybrid"], ["ticket_price", "6,50"], ["start_contest", ""]]);
    await expect(createBacktestAction({}, f)).rejects.toThrow("REDIRECT /simulador/7");
    expect(create).toHaveBeenCalledWith({ name: "A", strategies: ["random", "hybrid"], ticket_price: 6.5 });
  });

  it("mostra erros de entrada e da API", async () => {
    expect((await createBacktestAction({}, form([]))).error).toMatch(/ao menos uma estratégia/);
    expect((await createBacktestAction({}, form([["strategies", "random"], ["seeds", "abc"]]))).error).toMatch(/inválido/);
    create.mockRejectedValueOnce(new ApiError("já existe uma simulação em andamento", 409));
    expect((await createBacktestAction({}, form([["strategies", "random"]]))).error).toMatch(/em andamento/);
  });
});

describe("ForestPlot", () => {
  it("posiciona ponto e intervalo em relação ao zero central", () => {
    render(<ForestPlot digits={2} ariaLabel="g" rows={[{ label: "X", diff: 0, low: -0.1, high: 0.1 }]} />);
    const marks = screen.getByTitle(/^X: 0,00 \(−0,10 a \+0,10\)$/).children;
    expect((marks[2] as HTMLElement).style.left).toBe("50%");
    expect((marks[1] as HTMLElement).style.left).toBe("0%");
  });
});
