const API = process.env.API_URL ?? "http://localhost:8000";
const PREFIX = "[e2e]";

/** Apaga tudo que os testes criaram (só registros com o prefixo "[e2e]"). Roda antes e depois da suíte. */
export default async function cleanup() {
  for (const kind of ["pools", "backtests"]) {
    const found: number[] = [];
    for (let offset = 0; ; offset += 100) {
      const res = await fetch(`${API}/api/v1/${kind}?limit=100&offset=${offset}`);
      if (!res.ok) throw new Error(`limpeza e2e: ${kind} respondeu ${res.status}`);
      const page = (await res.json()) as { id: number; name: string }[];
      found.push(...page.filter((x) => x.name.startsWith(PREFIX)).map((x) => x.id));
      if (page.length < 100) break;
    }
    for (const id of found) {
      const res = await fetch(`${API}/api/v1/${kind}/${id}`, { method: "DELETE" });
      if (!res.ok && res.status !== 404) throw new Error(`limpeza e2e: não apagou ${kind}/${id} (${res.status})`);
    }
  }
}
