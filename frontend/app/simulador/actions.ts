"use server";

import { redirect } from "next/navigation";
import { ApiError, api } from "@/services/api";

export interface SimState {
  error?: string;
}

const FIELDS = ["n_games", "ticket_price", "seeds", "reference_sims", "base_seed", "start_contest", "end_contest"] as const;

export async function createBacktestAction(_prev: SimState, form: FormData): Promise<SimState> {
  const strategies = form.getAll("strategies").map(String);
  if (!strategies.length) return { error: "Escolha ao menos uma estratégia." };
  const body: Record<string, unknown> = { name: String(form.get("name") ?? "").trim() || "Simulação", strategies };
  for (const f of FIELDS) {
    const raw = String(form.get(f) ?? "").trim().replace(",", ".");
    if (!raw) continue; // vazio: vale o padrão da API
    if (!Number.isFinite(Number(raw))) return { error: "Há um campo numérico com valor inválido." };
    body[f] = Number(raw);
  }
  let id: number;
  try {
    id = (await api.createBacktest(body)).id;
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "Não foi possível iniciar a simulação." };
  }
  redirect(`/simulador/${id}`);
}

export async function deleteBacktestAction(id: number): Promise<void> {
  try {
    await api.deleteBacktest(id);
  } catch (e) {
    if (!(e instanceof ApiError && e.status === 404)) redirect(`/simulador/${id}?erro=apagar`);
  }
  redirect("/simulador");
}
