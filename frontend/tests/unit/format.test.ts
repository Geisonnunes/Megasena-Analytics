import { describe, expect, it } from "vitest";
import { formatBRL, formatDate, formatP, formatPercent, formatSigned, pad2 } from "@/lib/format";

describe("format", () => {
  it("formata datas ISO sem passar por fuso", () => {
    expect(formatDate("2026-12-15")).toBe("15/12/2026");
    expect(formatDate("1996-03-11T00:00:00Z")).toBe("11/03/1996");
  });
  it("formata moeda em reais", () => {
    expect(formatBRL("15317036.35").replace(/\s/g, " ")).toBe("R$ 15.317.036,35");
    expect(formatBRL(0).replace(/\s/g, " ")).toBe("R$ 0,00");
  });
  it("completa dezenas com dois dígitos", () => {
    expect(pad2(4)).toBe("04");
    expect(pad2(60)).toBe("60");
  });
  it("formata p-valores", () => {
    expect(formatP(0.0002)).toBe("< 0,001");
    expect(formatP(0.0028)).toBe("0,0028");
    expect(formatP(0.219)).toBe("0,219");
    expect(formatP(undefined)).toBe("n/d");
    expect(formatP(NaN)).toBe("n/d");
  });
  it("formata percentuais e sinais", () => {
    expect(formatPercent(0.1181, 1)).toBe("11,8%");
    expect(formatSigned(3.3)).toBe("+3,3");
    expect(formatSigned(-3.6)).toBe("−3,6");
  });
});

import { formatDateTime } from "@/lib/format";
describe("formatDateTime", () => {
  it("usa o fuso de Brasília, independente da máquina", () => {
    expect(formatDateTime("2026-12-29T13:00:00Z")).toBe("29/12/2026, 10:00");
  });
});
