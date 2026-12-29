"use server";

import { redirect } from "next/navigation";
import { ApiError, api } from "@/services/api";

export interface FormState {
  error?: string;
}

const PRESETS: Record<string, { evens: number; weight: number }[] | undefined> = {
  estrategia: undefined, // omitido: vale o padrão da estratégia escolhida
  padrao: [{ evens: 3, weight: 1 }, { evens: 2, weight: 1 }, { evens: 4, weight: 1 }], // 11/11/11
  equilibrado: [{ evens: 3, weight: 1 }],
  livre: [], // sem controle de paridade
};
const STRATEGIES = ["random", "balanced", "diversified", "coverage", "hybrid"];

function num(v: FormDataEntryValue | null): number | undefined {
  const s = String(v ?? "").trim().replace(",", ".");
  if (!s) return undefined;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
}

export async function createPoolAction(_prev: FormState, form: FormData): Promise<FormState> {
  const budget = num(form.get("budget"));
  const price = num(form.get("price"));
  const participants = num(form.get("participants"));
  const games = num(form.get("games"));
  const seed = num(form.get("seed"));
  const names = String(form.get("names") ?? "").split("\n").map((s) => s.trim()).filter(Boolean);
  const preset = String(form.get("profiles") ?? "estrategia");
  const strategy = String(form.get("strategy") ?? "hybrid");
  const w = (k: string) => num(form.get(k));
  const minBands = num(form.get("min_bands"));
  const weights = Object.fromEntries(
    [["max_overlap", "w_max"], ["mean_overlap", "w_mean"], ["coverage", "w_cov"], ["balance", "w_bal"], ["pair_coverage", "w_pair"], ["sq_overlap", "w_sq"]]
      .map(([k, f]) => [k, w(f)] as const)
      .filter(([, v]) => v !== undefined),
  );

  if (!STRATEGIES.includes(strategy)) return { error: "Estratégia desconhecida." };
  if ([budget, price, participants, games, seed, minBands, ...Object.values(weights)].some((v) => Number.isNaN(v))) {
    return { error: "Há um campo numérico com valor inválido." };
  }
  const body = {
    name: String(form.get("name") ?? "").trim() || "Bolão sem nome",
    total_budget: budget,
    ticket_price: price,
    ...(names.length ? { participant_names: names } : { participant_count: participants }),
    n_games: games,
    strategy: {
      strategy,
      profiles: PRESETS[preset],
      seed,
      min_bands: minBands,
      // só envia o que o usuário preencheu: o resto vem do padrão da estratégia
      weights: Object.keys(weights).length ? weights : undefined,
    },
  };
  let id: number;
  try {
    const pool = await api.createPool(body);
    await api.generatePool(pool.id);
    id = pool.id;
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "Não foi possível gerar o bolão." };
  }
  redirect(`/gerador/${id}`);
}

export async function regenerateAction(id: number, form: FormData): Promise<void> {
  const raw = String(form.get("seed") ?? "").trim();
  const seed = raw === "" ? undefined : Number(raw);
  if (seed !== undefined && (!Number.isInteger(seed) || seed < 0 || seed >= 2 ** 32)) {
    redirect(`/gerador/${id}?erro=seed`);
  }
  try {
    await api.generatePool(id, seed);
  } catch {
    redirect(`/gerador/${id}?erro=falha`);
  }
  redirect(`/gerador/${id}`);
}
