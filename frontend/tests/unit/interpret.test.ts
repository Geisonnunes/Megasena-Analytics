import { describe, expect, it } from "vitest";
import { describeDeviation, describeP, windowLabel } from "@/lib/interpret";

describe("interpretação", () => {
  it("descreve p-valor como compatibilidade com o acaso, sem linguagem de previsão", () => {
    expect(describeP(0.2).detectable).toBe(false);
    expect(describeP(0.2).label).toMatch(/acaso/);
    expect(describeP(0.0028).detectable).toBe(true);
    expect(describeP(undefined).label).toMatch(/dados/);
    for (const p of [0.001, 0.05, 0.5]) {
      expect(describeP(p).label.toLowerCase()).not.toMatch(/prov[aá]vel|previs|chance|garant/);
    }
  });
  it("classifica desvios", () => {
    expect(describeDeviation(0.4)).toBe("próxima do esperado");
    expect(describeDeviation(1.5)).toBe("levemente acima do esperado");
    expect(describeDeviation(-2.5)).toBe("abaixo do esperado");
    expect(describeDeviation(-3.6)).toBe("bem abaixo do esperado");
  });
  it("nomeia a janela", () => {
    expect(windowLabel()).toBe("histórico completo");
    expect(windowLabel(100)).toBe("últimos 100 concursos");
  });
});
