import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { StrategyInfo } from "@/types/api";

vi.mock("@/app/gerador/actions", () => ({ createPoolAction: vi.fn(async () => ({})) }));
import { PoolForm } from "@/components/pool-form";

const W = { max_overlap: 0, mean_overlap: 0, coverage: 0, balance: 0, pair_coverage: 0, sq_overlap: 0 };
const STRATS: StrategyInfo[] = [
  { key: "random", label: "Aleatória", objective: "Nenhum (referência).", algorithm: "random", profiles: [], weights: W, min_bands: 0 },
  { key: "balanced", label: "Equilibrada", objective: "Paridade e faixas por jogo.", algorithm: "random", profiles: [{ evens: 3, weight: 1 }, { evens: 2, weight: 1 }, { evens: 4, weight: 1 }], weights: W, min_bands: 4 },
  { key: "diversified", label: "Diversificada", objective: "Minimizar sobreposição.", algorithm: "greedy_local", profiles: [], weights: { ...W, max_overlap: 2, sq_overlap: 10 }, min_bands: 0 },
  { key: "coverage", label: "Cobertura", objective: "Maximizar cobertura.", algorithm: "greedy_local", profiles: [], weights: { ...W, coverage: 4, pair_coverage: 2 }, min_bands: 0 },
  { key: "hybrid", label: "Híbrida", objective: "Equilibrada + objetivo composto.", algorithm: "greedy_local", profiles: [{ evens: 3, weight: 1 }], weights: { ...W, max_overlap: 3 }, min_bands: 4 },
];

describe("PoolForm", () => {
  it("lista as cinco estratégias, com híbrida selecionada por padrão", () => {
    render(<PoolForm strategies={STRATS} />);
    const select = screen.getByLabelText("Estratégia", { selector: "select" }) as HTMLSelectElement;
    expect(Array.from(select.options).map((o) => o.text)).toEqual(["Aleatória", "Equilibrada", "Diversificada", "Cobertura", "Híbrida"]);
    expect(select.value).toBe("hybrid");
  });

  it("mostra o objetivo e os padrões da estratégia escolhida", () => {
    render(<PoolForm strategies={STRATS} />);
    const select = screen.getByLabelText("Estratégia", { selector: "select" });
    fireEvent.change(select, { target: { value: "coverage" } });
    expect(screen.getByTestId("strategy-objective")).toHaveTextContent("Maximizar cobertura.");
    expect(screen.getByLabelText("Cobertura de dezenas")).toHaveAttribute("placeholder", "4");
    expect(screen.getByLabelText("Pares distintos")).toHaveAttribute("placeholder", "2");
    fireEvent.change(select, { target: { value: "balanced" } });
    expect(screen.getByLabelText("Mínimo de faixas de dez por jogo")).toHaveAttribute("placeholder", "4");
    expect(screen.getByText(/Padrão desta estratégia: 3p\/3i, 2p\/4i, 4p\/2i/)).toBeInTheDocument();
    fireEvent.change(select, { target: { value: "random" } });
    expect(screen.getByText(/sem controle de paridade/)).toBeInTheDocument();
  });

  it("calcula na hora jogos, saldo e cota (cenário padrão: 33 jogos, saldo R$ 2,00, cota R$ 20,00)", () => {
    render(<PoolForm strategies={STRATS} />);
    const status = screen.getByText(/Cabem/).closest("p")!;
    expect(status).toHaveTextContent("Cabem 33 jogos");
    expect(status.textContent?.replace(/\s/g, " ")).toContain("saldo de R$ 2,00");
    expect(status.textContent?.replace(/\s/g, " ")).toContain("Cota por participante: R$ 20,00");
    expect(status).toHaveTextContent("Confirme o preço da aposta na Caixa antes de comprar");
  });

  it("bloqueia o envio quando o orçamento não paga nenhuma aposta e respeita o preço configurado", () => {
    render(<PoolForm strategies={STRATS} />);
    fireEvent.change(screen.getByLabelText("Orçamento (R$)"), { target: { value: "5" } });
    expect(screen.getByText("O orçamento não paga nenhuma aposta a esse preço.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Gerar jogos" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Orçamento (R$)"), { target: { value: "200" } });
    fireEvent.change(screen.getByLabelText("Preço da aposta simples (R$)"), { target: { value: "7,5" } });
    expect(screen.getByText(/Cabem/).closest("p")).toHaveTextContent("Cabem 26 jogos");
  });
});
