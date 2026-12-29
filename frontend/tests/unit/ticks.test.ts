import { describe, expect, it } from "vitest";
import { niceTicks } from "@/components/charts/ticks";

describe("niceTicks", () => {
  it("gera marcas redondas que cobrem o máximo", () => {
    expect(niceTicks(365)).toEqual([0, 100, 200, 300, 400]);
    expect(niceTicks(0.34, 4)).toEqual([0, 0.1, 0.2, 0.3, 0.4]);
    expect(niceTicks(9)).toEqual([0, 2, 4, 6, 8, 10]);
  });
  it("lida com zero e valores inválidos", () => {
    expect(niceTicks(0)).toEqual([0, 1]);
    expect(niceTicks(NaN)).toEqual([0, 1]);
  });
  it("sempre inclui o máximo", () => {
    for (const m of [3, 17, 250, 1234, 0.07]) {
      const t = niceTicks(m);
      expect(t[t.length - 1]).toBeGreaterThanOrEqual(m);
      expect(t[0]).toBe(0);
    }
  });
});
