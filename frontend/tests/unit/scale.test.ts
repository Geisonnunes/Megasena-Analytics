import { describe, expect, it } from "vitest";
import { MIN_CONTRAST, bucket, contrast, divergingColor, textOn } from "@/lib/scale";

const rgb = (s: string) => (s.match(/\d+/g) ?? []).map(Number) as [number, number, number];

describe("escala divergente do volante", () => {
  it("garante contraste de texto >= 4,5:1 em toda a faixa", () => {
    for (let z = -5; z <= 5; z += 0.05) {
      expect(contrast(rgb(divergingColor(z)), rgb(textOn(z)))).toBeGreaterThanOrEqual(MIN_CONTRAST);
    }
  });
  it("quantiza em faixas simétricas", () => {
    expect(bucket(0.4)).toBe(0);
    expect(bucket(-0.4)).toBe(0);
    expect(bucket(1.0)).toBe(1);
    expect(bucket(-2.0)).toBe(-2);
    expect(bucket(3.6)).toBe(3);
    expect(bucket(-9)).toBe(-3);
  });
  it("usa azul abaixo e ouro acima do esperado", () => {
    const [rb, , bb] = rgb(divergingColor(-3));
    const [ra, , ba] = rgb(divergingColor(3));
    expect(bb).toBeGreaterThan(rb);
    expect(ra).toBeGreaterThan(ba);
    expect(divergingColor(0)).toBe(divergingColor(0.3));
  });
});
