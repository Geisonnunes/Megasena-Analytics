import { apiBase } from "@/services/api";

export const dynamic = "force-dynamic";

/** Repassa a exportação do backend (o navegador nunca fala direto com a API). */
export async function GET(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const format = new URL(req.url).searchParams.get("formato") === "pdf" ? "pdf" : "csv";
  if (!/^\d+$/.test(id)) return new Response("Simulação inválida", { status: 404 });
  let res: Response;
  try {
    res = await fetch(`${apiBase()}/api/v1/backtests/${id}/export?format=${format}`, { cache: "no-store", signal: AbortSignal.timeout(30_000) });
  } catch {
    return new Response("Não foi possível conectar à API.", { status: 502 });
  }
  if (!res.ok) return new Response("Exportação indisponível para esta simulação.", { status: [404, 409].includes(res.status) ? res.status : 502 });
  return new Response(res.body, {
    headers: {
      "content-type": res.headers.get("content-type") ?? "application/octet-stream",
      "content-disposition": res.headers.get("content-disposition") ?? `attachment; filename="simulacao-${id}.${format}"`,
    },
  });
}
