import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiGet, buildQuery } from "@/services/api";

afterEach(() => vi.restoreAllMocks());

/** Espera a promessa falhar e devolve o erro tipado. */
async function fail(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error("esperava que a chamada falhasse");
}

describe("buildQuery", () => {
  it("omite valores vazios e codifica o resto", () => {
    expect(buildQuery({ a: 1, b: undefined, c: null, d: "", e: "x y", f: false })).toBe("?a=1&e=x+y&f=false");
    expect(buildQuery()).toBe("");
  });
});

describe("apiGet", () => {
  it("devolve o JSON em caso de sucesso e consulta sem cache", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    await expect(apiGet("/x", { n: 2 })).resolves.toEqual({ ok: 1 });
    expect(String(spy.mock.calls[0][0])).toMatch(/\/x\?n=2$/);
    expect(spy.mock.calls[0][1]).toMatchObject({ cache: "no-store" });
  });
  it("transforma falha de rede em ApiError explicativo (sem dados falsos)", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("fetch failed"));
    const err = await fail(apiGet("/x"));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toMatch(/Não foi possível conectar/);
    expect(err.status).toBeUndefined();
  });
  it("propaga o detail da API em erros HTTP", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ detail: "concurso 9 não encontrado" }), { status: 404 }));
    const err = await fail(apiGet("/c/9"));
    expect(err.status).toBe(404);
    expect(err.message).toBe("concurso 9 não encontrado");
  });
  it("lida com erro HTTP de corpo não-JSON", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>", { status: 502 }));
    const err = await fail(apiGet("/x"));
    expect(err.message).toMatch(/502/);
  });
});
