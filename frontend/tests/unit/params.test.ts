import { describe, expect, it } from "vitest";
import { dateParam, enumParam, intParam } from "@/lib/params";
import { href } from "@/lib/url";

describe("params de URL", () => {
  it("aceita inteiros válidos e rejeita o resto", () => {
    expect(intParam("10", 1, 60)).toBe(10);
    expect(intParam("61", 1, 60)).toBeUndefined();
    expect(intParam("0")).toBeUndefined();
    expect(intParam("-3")).toBeUndefined();
    expect(intParam("1e3")).toBeUndefined();
    expect(intParam("abc")).toBeUndefined();
    expect(intParam(undefined)).toBeUndefined();
    expect(intParam(["7", "8"])).toBe(7);
  });
  it("valida datas AAAA-MM-DD", () => {
    expect(dateParam("2024-02-29")).toBe("2024-02-29");
    expect(dateParam("29/02/2024")).toBeUndefined();
    expect(dateParam("2024-13-01")).toBeUndefined();
  });
  it("valida enumerações", () => {
    expect(enumParam("sim", ["sim", "nao"] as const)).toBe("sim");
    expect(enumParam("talvez", ["sim", "nao"] as const)).toBeUndefined();
  });
  it("monta href omitindo vazios", () => {
    expect(href("/historico", { dezena: 10, de: undefined, ate: "", pagina: 2 })).toBe("/historico?dezena=10&pagina=2");
    expect(href("/x", {})).toBe("/x");
  });
});
