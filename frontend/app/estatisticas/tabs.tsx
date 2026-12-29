import { ChartCard } from "@/components/chart-card";
import { ObservedExpectedBars, SimpleBars } from "@/components/charts/bars";
import { RollingSumChart } from "@/components/charts/lines";
import { SimpleTable } from "@/components/simple-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { describeP } from "@/lib/interpret";
import { formatDate, formatDecimal, formatInt, formatP, formatPercent, formatSigned, pad2 } from "@/lib/format";
import { enumParam, intParam, type RawParams } from "@/lib/params";
import { href } from "@/lib/url";
import { api, type Scope } from "@/services/api";
import Link from "next/link";
import type { Chi2Test } from "@/types/api";

function TestLine({ test, what }: { test?: Partial<Chi2Test> | null; what: string }) {
  if (!test || test.p_value === undefined) return <p className="text-sm text-muted-foreground">Histórico curto demais para testar {what}.</p>;
  const d = describeP(test.p_value);
  return (
    <p className="text-sm">
      <strong className="font-medium">{d.label}</strong>
      <span className="text-muted-foreground"> (qui-quadrado {formatDecimal(test.chi2 ?? 0, 1)}, {test.df} g.l., p = {formatP(test.p_value)})</span>
    </p>
  );
}

const Note = ({ children }: { children: React.ReactNode }) => (
  <p className="max-w-prose text-sm text-muted-foreground">{children}</p>
);

export async function FrequencyTab({ scope }: { scope: Scope }) {
  const f = await api.frequency(scope);
  const expected = f.items[0].expected_occurrences;
  return (
    <div className="space-y-6">
      <ChartCard
        title="Ocorrências por dezena"
        description={`${formatInt(f.meta.n_contests)} concursos, de ${formatDate(f.meta.first_date)} a ${formatDate(f.meta.last_date)}. A linha azul é a contagem esperada ao acaso (10% dos concursos).`}
        footnote={<TestLine test={f.uniformity_test} what="a uniformidade" />}
        table={null}
      >
        <SimpleBars
          ariaLabel="Ocorrências de cada dezena de 1 a 60 comparadas ao esperado"
          valueLabel="Ocorrências"
          reference={{ value: expected, label: `esperado ${formatDecimal(expected, 1)}` }}
          xInterval={4}
          format="int"
          data={f.items.map((i) => ({
            label: pad2(i.number), value: i.occurrences,
            extra: [
              { label: "Frequência", value: formatPercent(i.relative_frequency, 2) },
              { label: "Desvio", value: `${formatSigned(i.z_score)} d.p.` },
              { label: "IC 95%", value: `${formatPercent(i.ci_low, 1)} a ${formatPercent(i.ci_high, 1)}` },
            ],
          }))}
        />
      </ChartCard>
      <section className="rounded-md border border-border bg-surface">
        <SimpleTable
          caption="Frequência de cada dezena"
          rowKey={(r) => r.number}
          rows={f.items}
          columns={[
            { header: "Dezena", cell: (r) => pad2(r.number) },
            { header: "Ocorrências", align: "right", cell: (r) => formatInt(r.occurrences) },
            { header: "Frequência", align: "right", cell: (r) => formatPercent(r.relative_frequency, 2) },
            { header: "IC 95%", align: "right", cell: (r) => `${formatPercent(r.ci_low, 1)} a ${formatPercent(r.ci_high, 1)}` },
            { header: "Desvio (d.p.)", align: "right", cell: (r) => formatSigned(r.z_score) },
            { header: "Último concurso", align: "right", cell: (r) => r.last_occurrence_contest ?? "nunca" },
            { header: "Atraso", align: "right", cell: (r) => formatInt(r.current_delay) },
          ]}
        />
      </section>
      <Note>
        Com 60 intervalos de 95%, cerca de 3 excluem 10% só por acaso. Aqui, {f.items.filter((i) => i.ci_excludes_expected).length} excluem.
        O desvio mostra o passado; não altera a chance de nenhuma dezena no próximo sorteio.
      </Note>
    </div>
  );
}

export async function DelaysTab({ scope }: { scope: Scope }) {
  const d = await api.delays(scope);
  const byNumber = [...d.items].sort((a, b) => a.number - b.number);
  return (
    <div className="space-y-6">
      <ChartCard
        title="Atraso atual de cada dezena"
        description="Concursos desde a última vez que a dezena saiu. A linha azul marca o atraso médio esperado ao acaso (9 concursos)."
        footnote="Atraso não indica que a dezena está “devendo” uma aparição: cada sorteio recomeça do zero."
      >
        <SimpleBars
          ariaLabel="Atraso atual de cada dezena em concursos"
          valueLabel="Atraso (concursos)"
          reference={{ value: 9, label: "média esperada 9" }}
          xInterval={4}
          data={byNumber.map((i) => ({
            label: pad2(i.number), value: i.current_delay,
            extra: [{ label: "Último concurso", value: i.last_occurrence_contest ?? "nunca" }],
          }))}
        />
      </ChartCard>
      <section className="rounded-md border border-border bg-surface">
        <SimpleTable
          caption="Atrasos ordenados do maior para o menor"
          rowKey={(r) => r.number}
          rows={d.items.slice(0, 20)}
          columns={[
            { header: "Dezena", cell: (r) => pad2(r.number) },
            { header: "Atraso", align: "right", cell: (r) => formatInt(r.current_delay) },
            { header: "Último concurso", align: "right", cell: (r) => r.last_occurrence_contest ?? "nunca" },
            { header: "Data", align: "right", cell: (r) => (r.last_occurrence_date ? formatDate(r.last_occurrence_date) : "n/d") },
            { header: "Chance de uma ausência assim ao acaso", align: "right", cell: (r) => formatPercent(r.prob_absent_this_long_if_uniform, 1) },
          ]}
        />
      </section>
      <Note>Mostradas as 20 dezenas com maior atraso. A última coluna indica quão comum é uma ausência desse tamanho quando tudo é acaso.</Note>
    </div>
  );
}

export async function ParityTab({ scope }: { scope: Scope }) {
  const d = await api.distribution(scope);
  const p = d.parity;
  return (
    <ChartCard
      title="Pares e ímpares por sorteio"
      description="Quantas das 6 dezenas são pares e quantas são ímpares em cada concurso (rótulo: pares / ímpares), contra a distribuição esperada ao acaso (3 pares e 3 ímpares é a combinação mais comum)."
      footnote={<TestLine test={p.chi2_test} what="a distribuição" />}
      table={
        <SimpleTable
          caption="Pares e ímpares"
          rowKey={(r) => r.evens}
          rows={p.categories}
          columns={[
            { header: "Pares / ímpares", cell: (r) => `${r.evens} / ${r.odds}` },
            { header: "Concursos", align: "right", cell: (r) => formatInt(r.count) },
            { header: "Observado", align: "right", cell: (r) => formatPercent(r.share ?? 0, 1) },
            { header: "Esperado", align: "right", cell: (r) => formatPercent(r.expected_share, 1) },
          ]}
        />
      }
    >
      <ObservedExpectedBars
        ariaLabel="Distribuição de pares e ímpares, observada e esperada"
        format="pct0"
        data={p.categories.map((c) => ({ label: `${c.evens} / ${c.odds}`, observed: c.share ?? 0, expected: c.expected_share, extra: [{ label: "Concursos", value: formatInt(c.count) }] }))}
      />
    </ChartCard>
  );
}

export async function RangesTab({ scope }: { scope: Scope }) {
  const d = await api.distribution(scope);
  const r = d.ranges;
  return (
    <ChartCard
      title="Distribuição por faixa"
      description="Participação de cada faixa de dez dezenas no total sorteado. Ao acaso, cada uma recebe 1/6."
      footnote={<TestLine test={r.chi2_test} what="as faixas" />}
      table={
        <SimpleTable
          caption="Faixas"
          rowKey={(x) => x.band}
          rows={r.bands}
          columns={[
            { header: "Faixa", cell: (x) => x.band },
            { header: "Ocorrências", align: "right", cell: (x) => formatInt(x.occurrences) },
            { header: "Observado", align: "right", cell: (x) => formatPercent(x.share_of_numbers ?? 0, 2) },
            { header: "Esperado", align: "right", cell: (x) => formatPercent(x.expected_share, 2) },
          ]}
        />
      }
    >
      <ObservedExpectedBars
        ariaLabel="Participação de cada faixa de dezenas, observada e esperada"
        format="pct0"
        data={r.bands.map((b) => ({ label: b.band, observed: b.share_of_numbers ?? 0, expected: b.expected_share, extra: [{ label: "Ocorrências", value: formatInt(b.occurrences) }] }))}
      />
    </ChartCard>
  );
}

export async function SumTab({ scope }: { scope: Scope }) {
  const [d, evo] = await Promise.all([api.distribution(scope), api.evolution({ ...scope, sum_window: 100, points: 150 })]);
  const s = d.sum;
  const hist = (s.histogram ?? []).filter((h) => h.count > 0 || (s.min !== undefined && h.to >= (s.min ?? 0) && h.from <= (s.max ?? 0)));
  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-5">
        {[
          ["Mínima", s.min], ["Máxima", s.max], ["Média", s.mean !== undefined ? formatDecimal(s.mean, 1) : undefined],
          ["Mediana", s.median], ["Desvio-padrão", s.std ? formatDecimal(s.std, 1) : undefined],
        ].map(([k, v]) => (
          <div key={String(k)} className="bg-surface p-4">
            <dt className="text-sm text-muted-foreground">{k}</dt>
            <dd className="font-serif text-2xl tabular-nums">{v ?? "n/d"}</dd>
          </div>
        ))}
      </dl>
      <Note>Referência teórica ao acaso: média {formatDecimal(s.theoretical_uniform.mean, 0)}, desvio-padrão {formatDecimal(s.theoretical_uniform.std, 1)}.</Note>
      <ChartCard
        title="Distribuição da soma das seis dezenas"
        description="Número de concursos por faixa de soma (intervalos de 20)."
        table={
          <SimpleTable
            caption="Histograma da soma"
            rowKey={(h) => h.from}
            rows={hist}
            columns={[
              { header: "Soma", cell: (h) => `${h.from} a ${h.to}` },
              { header: "Concursos", align: "right", cell: (h) => formatInt(h.count) },
            ]}
          />
        }
      >
        <SimpleBars
          ariaLabel="Histograma da soma das dezenas por concurso"
          valueLabel="Concursos"
          format="int"
          data={hist.map((h) => ({ label: `${h.from}`, value: h.count, extra: [{ label: "Faixa de soma", value: `${h.from} a ${h.to}` }] }))}
        />
      </ChartCard>
      {evo.rolling_sum.standard_error && (
        <ChartCard
          title="Média móvel da soma"
          description={`Janela de ${evo.rolling_sum.window} concursos. A faixa azul cobre ±2 erros-padrão em torno da média teórica.`}
        >
          <RollingSumChart
            points={evo.rolling_sum.points}
            theoreticalMean={evo.rolling_sum.theoretical_mean}
            standardError={evo.rolling_sum.standard_error}
            window={evo.rolling_sum.window}
            ariaLabel="Média móvel da soma das dezenas comparada à média teórica"
          />
        </ChartCard>
      )}
    </div>
  );
}

export async function RepetitionsTab({ scope }: { scope: Scope }) {
  const d = await api.distribution(scope);
  const r = d.repetitions;
  if (!r.categories) return <Note>Histórico curto demais: são necessários ao menos dois concursos consecutivos.</Note>;
  return (
    <ChartCard
      title="Dezenas repetidas do concurso anterior"
      description={`Quantas dezenas de um concurso já tinham saído no anterior. Média observada ${formatDecimal(r.mean_repeated ?? 0, 2)} contra ${formatDecimal(r.expected_mean_repeated ?? 0, 2)} esperada; ${formatPercent(r.share_with_at_least_one_repeat ?? 0, 1)} dos concursos repetem ao menos uma (esperado ${formatPercent(r.expected_share_with_at_least_one_repeat ?? 0, 1)}).`}
      footnote={<TestLine test={r.chi2_test} what="as repetições" />}
      table={
        <SimpleTable
          caption="Repetições entre concursos consecutivos"
          rowKey={(x) => x.repeated}
          rows={r.categories}
          columns={[
            { header: "Dezenas repetidas", cell: (x) => x.repeated },
            { header: "Casos", align: "right", cell: (x) => formatInt(x.count) },
            { header: "Observado", align: "right", cell: (x) => formatPercent(x.share, 1) },
            { header: "Esperado", align: "right", cell: (x) => formatPercent(x.expected_share, 1) },
          ]}
        />
      }
    >
      <ObservedExpectedBars
        ariaLabel="Distribuição de dezenas repetidas entre concursos consecutivos, observada e esperada"
        format="pct0"
        data={r.categories.map((c) => ({ label: `${c.repeated}`, observed: c.share, expected: c.expected_share, extra: [{ label: "Casos", value: formatInt(c.count) }] }))}
      />
    </ChartCard>
  );
}

const SORTS = ["occurrences", "p_value", "observed_over_expected"] as const;
const SORT_LABEL: Record<(typeof SORTS)[number], string> = {
  occurrences: "Mais ocorrências",
  p_value: "Menor p-valor",
  observed_over_expected: "Maior razão observado/esperado",
};

export async function CombinationsTab({ scope, sp }: { scope: Scope; sp: RawParams }) {
  const tipo = enumParam(sp.tipo, ["pares", "trios"] as const) ?? "pares";
  const sort = enumParam(sp.ordem, SORTS) ?? "occurrences";
  const dezena = intParam(sp.dezena, 1, 60);
  const size = tipo === "pares" ? 2 : 3;
  const picked = (["a", "b", "c"] as const).slice(0, size).map((k) => intParam(sp[k], 1, 60));
  const combo = picked.every((x) => x !== undefined) ? picked : [];
  const query = { ...scope, limit: 20, sort, desc: sort !== "p_value", number: dezena, a: combo[0], b: combo[1], c: combo[2] };
  const r = tipo === "pares" ? await api.pairs(query) : await api.triples(query);
  const mt = r.multiple_testing;
  const base = { aba: "combinacoes", janela: scope.window, ate: scope.end_contest, tipo, ordem: sort === "occurrences" ? undefined : sort, dezena };

  return (
    <div className="space-y-6">
      <div className="rounded-md border border-border bg-surface p-5">
        <h2 className="font-serif text-xl">O que a correção de múltiplas comparações mostra</h2>
        <p className="mt-2 max-w-prose text-sm">
          Foram testadas {formatInt(mt.n_tests)} combinações. Sem correção, {formatInt(mt.significant_raw)} têm p &lt; 0,05
          (ao acaso se aceitam até cerca de {formatInt(Math.round(mt.max_expected_false_positives_raw))}). Após a correção de Benjamini-Hochberg
          restam <strong>{formatInt(mt.significant_bh)}</strong> e, com Bonferroni, <strong>{formatInt(mt.significant_bonferroni)}</strong>.
        </p>
        <p className="mt-2 max-w-prose text-sm text-muted-foreground">
          Coocorrência frequente em um par ou trio específico não é evidência de associação nem de previsão. Leia as colunas ajustadas.
        </p>
      </div>

      <form action="/estatisticas" method="get" className="flex flex-wrap items-end gap-4" aria-label="Opções de pares e trios">
        <input type="hidden" name="aba" value="combinacoes" />
        {scope.window && <input type="hidden" name="janela" value={scope.window} />}
        {scope.end_contest && <input type="hidden" name="ate" value={scope.end_contest} />}
        <div className="space-y-1">
          <label htmlFor="tipo" className="block text-sm text-muted-foreground">Combinação</label>
          <select id="tipo" name="tipo" defaultValue={tipo} className="block h-8 rounded-md border border-input bg-background px-2 text-sm">
            <option value="pares">Pares</option>
            <option value="trios">Trios</option>
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="ordem" className="block text-sm text-muted-foreground">Ordenar por</label>
          <select id="ordem" name="ordem" defaultValue={sort} className="block h-8 rounded-md border border-input bg-background px-2 text-sm">
            {SORTS.map((s) => <option key={s} value={s}>{SORT_LABEL[s]}</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="dezena" className="block text-sm text-muted-foreground">Contendo a dezena</label>
          <select id="dezena" name="dezena" defaultValue={dezena ?? ""} className="block h-8 rounded-md border border-input bg-background px-2 text-sm">
            <option value="">Qualquer</option>
            {Array.from({ length: 60 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{pad2(n)}</option>)}
          </select>
        </div>
        <Button type="submit">Aplicar</Button>
      </form>

      <section className="rounded-md border border-border bg-surface">
        <SimpleTable
          caption={`${tipo === "pares" ? "Pares" : "Trios"} de dezenas`}
          rowKey={(x) => x.numbers.join("-")}
          rows={r.items}
          columns={[
            { header: tipo === "pares" ? "Par" : "Trio", cell: (x) => x.numbers.map(pad2).join(" ") },
            { header: "Ocorrências", align: "right", cell: (x) => formatInt(x.occurrences) },
            { header: "Esperado", align: "right", cell: (x) => formatDecimal(x.expected_occurrences, 1) },
            { header: "Razão", align: "right", cell: (x) => (x.observed_over_expected !== null ? formatDecimal(x.observed_over_expected, 2) : "n/d") },
            { header: "p bruto", align: "right", cell: (x) => formatP(x.p_value) },
            { header: "p (BH)", align: "right", cell: (x) => formatP(x.p_adjusted_bh) },
            { header: "p (Bonferroni)", align: "right", cell: (x) => formatP(x.p_adjusted_bonferroni) },
          ]}
        />
      </section>
      <Note>Mostradas até 20 combinações. {mt.note}</Note>

      <form action="/estatisticas" method="get" className="flex flex-wrap items-end gap-3 rounded-md border border-border bg-surface p-4" aria-label="Consultar uma combinação">
        <input type="hidden" name="aba" value="combinacoes" />
        <input type="hidden" name="tipo" value={tipo} />
        {scope.window && <input type="hidden" name="janela" value={scope.window} />}
        {scope.end_contest && <input type="hidden" name="ate" value={scope.end_contest} />}
        {(["a", "b", "c"] as const).slice(0, size).map((k, i) => (
          <div key={k} className="space-y-1">
            <label htmlFor={`combo-${k}`} className="block text-sm text-muted-foreground">Dezena {i + 1}</label>
            <Input id={`combo-${k}`} name={k} type="number" min={1} max={60} defaultValue={picked[i]} className="w-24" required />
          </div>
        ))}
        <Button type="submit" variant="outline">Ver distribuição por ano</Button>
        {combo.length > 0 && <Link href={href("/estatisticas", base)} className="pb-1.5 text-sm text-gold hover:underline">Limpar</Link>}
      </form>

      {r.temporal && (
        <ChartCard
          title={`Combinação ${r.temporal.numbers.map(pad2).join(" ")} por ano`}
          description={`Saiu ${formatInt(r.temporal.total_occurrences)} ${r.temporal.total_occurrences === 1 ? "vez" : "vezes"}${r.temporal.last_occurrence_contest ? `; última no concurso ${r.temporal.last_occurrence_contest}` : ""}.`}
          table={
            <SimpleTable
              caption="Ocorrências por ano"
              rowKey={(y) => y.year}
              rows={r.temporal.by_year}
              columns={[
                { header: "Ano", cell: (y) => y.year },
                { header: "Concursos no ano", align: "right", cell: (y) => formatInt(y.contests) },
                { header: "Ocorrências", align: "right", cell: (y) => formatInt(y.occurrences) },
              ]}
            />
          }
        >
          <SimpleBars
            ariaLabel="Ocorrências da combinação por ano"
            valueLabel="Ocorrências"
            height={220}
            xInterval="preserveStartEnd"
            data={r.temporal.by_year.map((y) => ({ label: String(y.year), value: y.occurrences, extra: [{ label: "Concursos no ano", value: formatInt(y.contests) }] }))}
          />
        </ChartCard>
      )}
    </div>
  );
}
