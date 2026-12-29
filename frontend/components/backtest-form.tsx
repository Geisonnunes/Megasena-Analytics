"use client";

import { useActionState, useState } from "react";
import { createBacktestAction, type SimState } from "@/app/simulador/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { BacktestStrategyInfo } from "@/types/api";

function Field({ label, htmlFor, hint, children }: { label: string; htmlFor: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="block text-sm text-muted-foreground">{label}</label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

function Choice({ s, checked, onToggle }: { s: BacktestStrategyInfo; checked: boolean; onToggle: () => void }) {
  return (
    <label className="flex items-start gap-2.5 text-sm">
      <input type="checkbox" name="strategies" value={s.key} checked={checked} onChange={onToggle} aria-label={s.label} className="mt-1 size-4 accent-gold" />
      <span>
        <span className="font-medium">{s.label}</span>
        <span className="block text-xs text-muted-foreground">{s.objective}</span>
      </span>
    </label>
  );
}

export function BacktestForm({ strategies }: { strategies: BacktestStrategyInfo[] }) {
  const [state, action, pending] = useActionState<SimState, FormData>(createBacktestAction, {});
  const [picked, setPicked] = useState<string[]>(strategies.filter((s) => !s.uses_history).map((s) => s.key));
  // Campos controlados: o React limpa os não controlados após a ação, e um erro apagaria o que foi digitado.
  const [v, setV] = useState({ name: "Simulação", n_games: "33", ticket_price: "6", seeds: "20", start_contest: "", end_contest: "", base_seed: "2026", reference_sims: "200" });
  const bind = (k: keyof typeof v) => ({ id: `s-${k}`, name: k, value: v[k], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setV({ ...v, [k]: e.target.value }) });
  const toggle = (k: string) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]));
  const choice = (s: BacktestStrategyInfo) => <Choice key={s.key} s={s} checked={picked.includes(s.key)} onToggle={() => toggle(s.key)} />;

  return (
    <form action={action} className="space-y-6 rounded-md border border-border bg-surface p-5 sm:p-6">
      {state.error && <p role="alert" className="rounded-md border border-destructive/50 p-3 text-sm">{state.error}</p>}
      <Field label="Nome da simulação" htmlFor="s-name">
        <Input {...bind("name")} maxLength={120} required />
      </Field>
      <fieldset className="space-y-3">
        <legend className="mb-2 text-sm text-muted-foreground">Estratégias do gerador (não usam o histórico)</legend>
        {strategies.filter((s) => !s.uses_history).map(choice)}
      </fieldset>
      <fieldset className="space-y-3">
        <legend className="mb-2 text-sm text-muted-foreground">Controles que usam o histórico (opcional)</legend>
        {strategies.filter((s) => s.uses_history).map(choice)}
      </fieldset>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Jogos por concurso" htmlFor="s-n_games" hint="1 a 100.">
          <Input {...bind("n_games")} type="number" min={1} max={100} required />
        </Field>
        <Field label="Preço da aposta (R$)" htmlFor="s-ticket_price" hint="Hipotético: confirme na Caixa.">
          <Input {...bind("ticket_price")} inputMode="decimal" required />
        </Field>
        <Field label="Seeds por estratégia" htmlFor="s-seeds" hint="5 a 100 carteiras independentes.">
          <Input {...bind("seeds")} type="number" min={5} max={100} required />
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Do concurso" htmlFor="s-start_contest" hint="Vazio = o primeiro com 100 concursos anteriores.">
          <Input {...bind("start_contest")} type="number" min={1} />
        </Field>
        <Field label="Até o concurso" htmlFor="s-end_contest" hint="Vazio = o último importado.">
          <Input {...bind("end_contest")} type="number" min={1} />
        </Field>
        <Field label="Seed base" htmlFor="s-base_seed" hint="Mesma seed e mesmos dados dão o mesmo resultado.">
          <Input {...bind("base_seed")} type="number" min={0} max={4294967295} required />
        </Field>
        <Field label="Carteiras aleatórias de referência" htmlFor="s-reference_sims" hint="50 a 1.000.">
          <Input {...bind("reference_sims")} type="number" min={50} max={1000} required />
        </Field>
      </div>
      <Button type="submit" disabled={pending || picked.length === 0}>{pending ? "Iniciando…" : "Simular"}</Button>
    </form>
  );
}
