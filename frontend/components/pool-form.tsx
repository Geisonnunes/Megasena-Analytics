"use client";

import { useActionState, useState } from "react";
import { createPoolAction, type FormState } from "@/app/gerador/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { StrategyInfo } from "@/types/api";

const selectClass = "h-8 w-full rounded-md border border-input bg-background px-2 text-sm";

function Field({ label, htmlFor, hint, children }: { label: string; htmlFor: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="block text-sm text-muted-foreground">{label}</label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

const brl = (cents: number) => (cents / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const toCents = (v: string) => Math.round(Number(v.replace(",", ".")) * 100);
const profileText = (s: StrategyInfo) =>
  s.profiles.length ? s.profiles.map((p) => `${p.evens}p/${6 - p.evens}i`).join(", ") : "sem controle de paridade";

export function PoolForm({ strategies }: { strategies: StrategyInfo[] }) {
  const [state, action, pending] = useActionState<FormState, FormData>(createPoolAction, {});
  const [budget, setBudget] = useState("200");
  const [price, setPrice] = useState("6");
  const [participants, setParticipants] = useState("10");
  const [key, setKey] = useState(strategies.find((s) => s.key === "hybrid")?.key ?? strategies[0].key);
  const sel = strategies.find((s) => s.key === key) ?? strategies[0];
  const b = toCents(budget);
  const p = toCents(price);
  const fit = b > 0 && p > 0 ? Math.floor(b / p) : 0;
  const people = Math.max(1, Math.floor(Number(participants) || 1));
  const weightFields: [string, string, keyof StrategyInfo["weights"]][] = [
    ["w_max", "Interseção máxima", "max_overlap"],
    ["w_mean", "Interseção média", "mean_overlap"],
    ["w_sq", "Interseções altas", "sq_overlap"],
    ["w_cov", "Cobertura de dezenas", "coverage"],
    ["w_bal", "Equilíbrio de uso", "balance"],
    ["w_pair", "Pares distintos", "pair_coverage"],
  ];

  return (
    <form action={action} className="space-y-6 rounded-md border border-border bg-surface p-5 sm:p-6">
      {state.error && (
        <p role="alert" className="rounded-md border border-destructive/50 p-3 text-sm">{state.error}</p>
      )}
      <Field label="Nome do bolão" htmlFor="g-name">
        <Input id="g-name" name="name" maxLength={120} defaultValue="Bolão" required />
      </Field>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Orçamento (R$)" htmlFor="g-budget">
          <Input id="g-budget" name="budget" inputMode="decimal" value={budget} onChange={(e) => setBudget(e.target.value)} required />
        </Field>
        <Field label="Preço da aposta simples (R$)" htmlFor="g-price" hint="Valor hipotético e editável.">
          <Input id="g-price" name="price" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} required />
        </Field>
        <Field label="Participantes" htmlFor="g-participants">
          <Input id="g-participants" name="participants" type="number" min={1} max={100} value={participants} onChange={(e) => setParticipants(e.target.value)} />
        </Field>
      </div>
      <p className="text-sm" aria-live="polite">
        {fit > 0
          ? <>Cabem <strong className="font-medium text-foreground">{fit}</strong> jogos; saldo de {brl(b - fit * p)}. Cota por participante: {brl(Math.floor(b / people))}.</>
          : <span className="text-destructive">O orçamento não paga nenhuma aposta a esse preço.</span>}
        {" "}<span className="text-muted-foreground">Confirme o preço da aposta na Caixa antes de comprar.</span>
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Quantidade de jogos" htmlFor="g-games" hint="Vazio = o máximo que o orçamento paga (até 300).">
          <Input id="g-games" name="games" type="number" min={1} max={Math.min(Math.max(fit, 1), 300)} placeholder={String(fit || "")} />
        </Field>
        <Field label="Seed (opcional)" htmlFor="g-seed" hint="Com a mesma seed e os mesmos parâmetros, os jogos se repetem.">
          <Input id="g-seed" name="seed" type="number" min={0} max={4294967295} />
        </Field>
      </div>

      <fieldset className="space-y-3">
        <legend className="text-sm text-muted-foreground">Estratégia</legend>
        <select id="g-strategy" name="strategy" aria-label="Estratégia" value={key} onChange={(e) => setKey(e.target.value as StrategyInfo["key"])} className={selectClass}>
          {strategies.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
        </select>
        <p className="text-sm" aria-live="polite" data-testid="strategy-objective">
          <span className="text-foreground">Objetivo:</span> {sel.objective}
        </p>
        <p className="text-xs text-muted-foreground">
          Padrão desta estratégia: {profileText(sel)}; mínimo de {sel.min_bands} faixas de dez por jogo; método: {sel.algorithm === "random" ? "sorteio" : sel.algorithm === "greedy" ? "guloso" : "guloso + busca local"}.
        </p>
      </fieldset>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Perfis de pares e ímpares" htmlFor="g-prof" hint="Parâmetro experimental; não é regra de superioridade.">
          <select id="g-prof" name="profiles" defaultValue="estrategia" className={selectClass}>
            <option value="estrategia">Padrão da estratégia</option>
            <option value="padrao">Em partes iguais: 3p/3i, 2p/4i e 4p/2i</option>
            <option value="equilibrado">Somente 3 pares e 3 ímpares</option>
            <option value="livre">Sem controle de paridade</option>
          </select>
        </Field>
        <Field label="Mínimo de faixas de dez por jogo" htmlFor="g-bands" hint="0 a 6. Vazio = padrão da estratégia.">
          <Input id="g-bands" name="min_bands" type="number" min={0} max={6} placeholder={String(sel.min_bands)} />
        </Field>
      </div>
      <Field label="Nomes dos participantes (opcional, um por linha)" htmlFor="g-names" hint="Se preencher, a quantidade de participantes vem desta lista.">
        <textarea id="g-names" name="names" rows={3} className="w-full rounded-md border border-input bg-background px-2 py-1.5 text-sm" />
      </Field>
      <details className="text-sm">
        <summary className="cursor-pointer text-gold hover:underline">Pesos da pontuação (avançado)</summary>
        <p className="mt-2 max-w-prose text-muted-foreground">
          Ajustam a pontuação das estratégias que otimizam (diversificada, cobertura e híbrida). Em branco vale o padrão da estratégia, mostrado em cinza.
        </p>
        <div className="mt-3 grid gap-4 sm:grid-cols-3">
          {weightFields.map(([name, label, k]) => (
            <Field key={name} label={label} htmlFor={`g-${name}`}>
              <Input id={`g-${name}`} name={name} type="number" step="0.5" min={0} placeholder={String(sel.weights[k])} />
            </Field>
          ))}
        </div>
      </details>
      <Button type="submit" disabled={pending || fit < 1}>{pending ? "Gerando…" : "Gerar jogos"}</Button>
    </form>
  );
}
