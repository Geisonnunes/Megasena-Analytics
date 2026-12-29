import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DrawNumbers } from "@/components/draw-numbers";
import { readDetail } from "@/services/api";

describe("readDetail", () => {
  it("aceita texto, lista de erros de validação e valores desconhecidos", () => {
    expect(readDetail("orçamento insuficiente")).toBe("orçamento insuficiente");
    expect(readDetail([{ loc: ["body", "total_budget"], msg: "Input should be greater than 0" }])).toBe("total_budget: Input should be greater than 0");
    expect(readDetail([{ loc: ["body"], msg: "Value error, o orçamento paga no máximo 33 jogos" }])).toBe("o orçamento paga no máximo 33 jogos");
    expect(readDetail(undefined)).toBe("");
    expect(readDetail(42)).toBe("");
  });
});

describe("DrawNumbers com rótulo próprio", () => {
  it("nomeia a lista como jogo do bolão, não como sorteio", () => {
    render(<DrawNumbers numbers={[1, 7, 17, 23, 32, 46]} size="sm" label="Dezenas do jogo 1" />);
    expect(screen.getByRole("list", { name: "Dezenas do jogo 1: 01, 07, 17, 23, 32, 46" })).toBeInTheDocument();
  });
});
