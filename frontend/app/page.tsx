import type { Metadata } from "next";
import Link from "next/link";
import { ChartCard } from "@/components/chart-card";
import { ObservedExpectedBars } from "@/components/charts/bars";
import { CumulativeFrequencyChart, RollingSumChart } from "@/components/charts/lines";
import { DrawNumbers } from "@/components/draw-numbers";
import { ErrorState } from "@/components/error-state";
import { FiguresPanel } from "@/components/figures-panel";
import { NumberSelect } from "@/components/number-select";
import { PageTitle } from "@/components/page-title";
import { SimpleTable } from "@/components/simple-table";
import { SyncPanel } from "@/components/sync-panel";
import { Volante } from "@/components/volante";
import { describeP } from "@/lib/interpret";
import { formatBRL, formatDate, formatDecimal, formatInt, formatP, formatPercent } from "@/lib/format";
import { intParam, type RawParams } from "@/lib/params";
import { settle } from "@/lib/settle";
import { api } from "@/services/api";

export const metadata: Metadata = { title: "Panorama" };
export const dynamic = "force-dynamic";

export default async function DashboardPage({ searchParams }: { searchParams: Promise<RawParams> }) {
  const sp = await searchParams;
  const [health, latest, freq, dist, summary] = await Promise.all([
    settle(api.syncHealth()),
    settle(api.contests({ limit: 1 })),
    settle(api.frequency()),
    settle(api.distribution()),
    settle(api.summary()),
  ]);

  const mostFrequent = freq.ok ? [...freq.data.items].sort((a, b) => b.occurrences - a.occurrences)[0].number : 1;
  const dezena = intParam(sp.dezena, 1, 60) ?? mostFrequent;
  const evo = freq.ok ? await settle(api.evolution({ number: dezena, points: 150, sum_window: 100 })) : null;

  const contest = latest.ok ? latest.data.items[0] : undefined;

  return (
    <>
      <PageTitle title="Panorama">
        Resultados oficiais da Mega-Sena desde 1996 e o que a estatística descritiva mostra sobre eles.
        Descreve o passado; não prevê o próximo sorteio.
      </PageTitle>

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <section aria-label="Último concurso" className="flex flex-col rounded-md border border-border bg-surface p-5 sm:p-6">
          {!latest.ok ? (
            <ErrorState error={latest.error} title="Não foi possível carregar o último concurso" />
          ) : !contest ? (
            <p className="text-muted-foreground">Nenhum concurso importado ainda. Execute a importação do histórico no backend.</p>
          ) : (
            <>
              <h2 className="font-serif text-xl">
                Concurso {contest.contest_number}
                <span className="ml-3 text-base text-muted-foreground">{formatDate(contest.draw_date)}</span>
              </h2>
              <DrawNumbers numbers={contest.numbers} className="mt-5" />
              <ul className="mt-6 space-y-1 text-sm text-muted-foreground">
                {contest.prize_tiers.map((t) => (
                  <li key={t.tier}>
                    {["Sena", "Quina", "Quadra"][t.tier - 1] ?? `Faixa ${t.tier}`}:{" "}
                    {t.winners === 0 ? "sem ganhadores" : `${formatInt(t.winners)} ${t.winners === 1 ? "ganhador" : "ganhadores"}, ${formatBRL(t.prize_amount)} cada`}
                  </li>
                ))}
              </ul>
              {contest.accumulated && <p className="mt-2 text-sm">Acumulou: ninguém acertou as seis dezenas.</p>}
              <p className="mt-auto flex flex-wrap gap-x-6 gap-y-1 pt-6 text-sm">
                <Link href="/historico" className="text-gold hover:underline">Ver todos os concursos</Link>
                <Link href="/estatisticas" className="text-gold hover:underline">Explorar as estatísticas</Link>
              </p>
            </>
          )}
        </section>
        {health.ok ? <SyncPanel health={health.data} /> : <ErrorState error={health.error} title="Estado da sincronização indisponível" />}
      </div>

      <div className="mt-6">
        {summary.ok && freq.ok ? <Indicators summary={summary.data} /> : <ErrorState error={summary.ok ? (freq as { error: unknown }).error : summary.error} title="Indicadores indisponíveis" />}
      </div>

      <section className="mt-10 grid gap-8 lg:grid-cols-[3fr_2fr]" aria-labelledby="volante-titulo">
        <div>
          <h2 id="volante-titulo" className="font-serif text-2xl">Frequência das 60 dezenas</h2>
          <p className="mb-5 mt-1 max-w-prose text-sm text-muted-foreground">
            {freq.ok ? `${formatInt(freq.data.meta.n_contests)} concursos, de ${formatDate(freq.data.meta.first_date)} a ${formatDate(freq.data.meta.last_date)}.` : ""}
          </p>
          {freq.ok ? <Volante items={freq.data.items} /> : <ErrorState error={freq.error} title="Frequências indisponíveis" />}
        </div>
        {freq.ok && summary.ok && <Reading freq={freq.data} summary={summary.data} />}
      </section>

      <section className="mt-10 grid gap-6 lg:grid-cols-2" aria-label="Gráficos de evolução">
        {evo && evo.ok && freq.ok ? (
          <>
            <ChartCard
              title={`Evolução da dezena ${String(dezena).padStart(2, "0")}`}
              description={
                <>
                  Frequência acumulada com intervalo de confiança de 95%. Com mais concursos, a linha se aproxima
                  de 10%. {dezena === mostFrequent ? "Esta é a dezena mais frequente do histórico." : ""}
                </>
              }
              footnote="Exibido a partir de 30 concursos: antes disso a proporção oscila demais para ser lida."
              table={
                <SimpleTable
                  caption={`Frequência acumulada da dezena ${dezena}`}
                  rowKey={(r) => r.contest}
                  rows={(evo.data.cumulative_frequency ?? []).filter((p) => p.n_contests >= 30).filter((_, i) => i % 6 === 0)}
                  columns={[
                    { header: "Até o concurso", cell: (r) => r.contest },
                    { header: "Frequência", align: "right", cell: (r) => formatPercent(r.relative_frequency, 2) },
                    { header: "IC 95%", align: "right", cell: (r) => `${formatPercent(r.ci_low, 1)} a ${formatPercent(r.ci_high, 1)}` },
                  ]}
                />
              }
            >
              <div className="mb-3"><NumberSelect name="dezena" value={dezena} action="/" /></div>
              <CumulativeFrequencyChart
                points={(evo.data.cumulative_frequency ?? []).filter((p) => p.n_contests >= 30)}
                expected={0.1}
                ariaLabel={`Frequência acumulada da dezena ${dezena} convergindo para 10%`}
              />
            </ChartCard>
            <ChartCard
              title="Soma das dezenas ao longo do tempo"
              description={`Média móvel de ${evo.data.rolling_sum.window} concursos. A faixa azul cobre ±2 erros-padrão em torno da média teórica; oscilar dentro dela é o esperado.`}
              table={
                <SimpleTable
                  caption="Média móvel da soma das dezenas"
                  rowKey={(r) => r.contest}
                  rows={evo.data.rolling_sum.points.filter((_, i) => i % 8 === 0)}
                  columns={[
                    { header: "Até o concurso", cell: (r) => r.contest },
                    { header: "Média da soma", align: "right", cell: (r) => formatDecimal(r.mean_sum, 1) },
                  ]}
                />
              }
            >
              {evo.data.rolling_sum.standard_error ? (
                <RollingSumChart
                  points={evo.data.rolling_sum.points}
                  theoreticalMean={evo.data.rolling_sum.theoretical_mean}
                  standardError={evo.data.rolling_sum.standard_error}
                  window={evo.data.rolling_sum.window}
                  ariaLabel="Média móvel da soma das dezenas comparada à média teórica"
                />
              ) : (
                <p className="text-sm text-muted-foreground">Histórico insuficiente para a janela escolhida.</p>
              )}
            </ChartCard>
          </>
        ) : (
          <div className="lg:col-span-2"><ErrorState error={evo && !evo.ok ? evo.error : freq.ok ? null : freq.error} title="Gráficos de evolução indisponíveis" /></div>
        )}
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2" aria-label="Indicadores de distribuição">
        {dist.ok ? (
          <>
            <ChartCard
              title="Pares e ímpares por sorteio"
              description={`Quantas dezenas pares e ímpares saem em cada concurso (rótulo: pares / ímpares), contra o esperado ao acaso. Teste: ${describeP(dist.data.parity.chi2_test?.p_value).label.toLowerCase()} (p = ${formatP(dist.data.parity.chi2_test?.p_value)}).`}
              table={
                <SimpleTable
                  caption="Distribuição de pares e ímpares"
                  rowKey={(r) => r.evens}
                  rows={dist.data.parity.categories}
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
                ariaLabel="Distribuição de dezenas pares por sorteio, observada e esperada"
                format="pct0"
                data={dist.data.parity.categories.map((c) => ({
                  label: `${c.evens} / ${c.odds}`, observed: c.share ?? 0, expected: c.expected_share,
                  extra: [{ label: "Concursos", value: formatInt(c.count) }],
                }))}
              />
            </ChartCard>
            <ChartCard
              title="Distribuição por faixa"
              description={`Dezenas sorteadas por faixa de dez números. Teste: ${describeP(dist.data.ranges.chi2_test?.p_value).label.toLowerCase()} (p = ${formatP(dist.data.ranges.chi2_test?.p_value)}).`}
              table={
                <SimpleTable
                  caption="Ocorrências por faixa"
                  rowKey={(r) => r.band}
                  rows={dist.data.ranges.bands}
                  columns={[
                    { header: "Faixa", cell: (r) => r.band },
                    { header: "Ocorrências", align: "right", cell: (r) => formatInt(r.occurrences) },
                    { header: "Observado", align: "right", cell: (r) => formatPercent(r.share_of_numbers ?? 0, 1) },
                    { header: "Esperado", align: "right", cell: (r) => formatPercent(r.expected_share, 1) },
                  ]}
                />
              }
            >
              <ObservedExpectedBars
                ariaLabel="Participação de cada faixa de dezenas, observada e esperada"
                format="pct0"
                data={dist.data.ranges.bands.map((b) => ({
                  label: b.band, observed: b.share_of_numbers ?? 0, expected: b.expected_share,
                  extra: [{ label: "Ocorrências", value: formatInt(b.occurrences) }],
                }))}
              />
            </ChartCard>
          </>
        ) : (
          <div className="lg:col-span-2"><ErrorState error={dist.error} title="Distribuições indisponíveis" /></div>
        )}
      </section>
    </>
  );
}

function Indicators({ summary }: { summary: import("@/types/api").SummaryResponse }) {
  const u = describeP(summary.uniformity_test.p_value);
  const cmps = Object.entries(summary.window_comparisons);
  const minP = cmps.length ? Math.min(...cmps.map(([, c]) => c.global_p_value)) : undefined;
  const windows = cmps.map(([k]) => k.replace("last_", "").replace("_vs_previous", ""));
  return (
    <FiguresPanel
      label="Indicadores"
      figures={[
        {
          label: "Concursos analisados",
          value: formatInt(summary.meta.n_contests),
          note: `De ${formatDate(summary.meta.first_date)} a ${formatDate(summary.meta.last_date)}.`,
        },
        {
          label: "Uniformidade das 60 dezenas",
          value: `p = ${formatP(summary.uniformity_test.p_value)}`,
          note: `${u.label}. Desvio pequeno, sem poder de previsão.`,
        },
        {
          label: "Pares e trios após correção",
          value: `${summary.pairs_multiple_testing.significant_bh + summary.triples_multiple_testing.significant_bh} achados`,
          note: `Em ${formatInt(summary.pairs_multiple_testing.n_tests)} pares e ${formatInt(summary.triples_multiple_testing.n_tests)} trios testados.`,
        },
        {
          label: "Recentes versus anteriores",
          value: minP === undefined ? "n/d" : describeP(minP).detectable ? "Há diferença" : "Sem diferença",
          note: minP === undefined ? undefined : `Janelas de ${windows.join(", ")} concursos; menor p = ${formatP(minP)}.`,
        },
      ]}
    />
  );
}

function Reading({ freq, summary }: { freq: import("@/types/api").FrequencyResponse; summary: import("@/types/api").SummaryResponse }) {
  const sorted = [...freq.items].sort((a, b) => b.occurrences - a.occurrences);
  const top = sorted[0], bottom = sorted[sorted.length - 1];
  return (
    <aside aria-label="Como ler" className="space-y-4 self-start rounded-md border border-border bg-surface p-5 text-sm">
      <h3 className="font-serif text-lg">Como ler</h3>
      <p>
        Ao acaso, cada dezena aparece em 10% dos concursos. Aqui as frequências vão de{" "}
        {formatPercent(bottom.relative_frequency, 1)} (dezena {String(bottom.number).padStart(2, "0")}) a{" "}
        {formatPercent(top.relative_frequency, 1)} (dezena {String(top.number).padStart(2, "0")}).
      </p>
      <p>
        O teste global rejeita a uniformidade perfeita (p = {formatP(summary.uniformity_test.p_value)}), e{" "}
        {summary.ci_excludes_expected_count} intervalos de confiança excluem 10%, quando cerca de{" "}
        {formatDecimal(summary.ci_excludes_expected_expected_by_chance, 0)} seriam esperados por acaso.
      </p>
      <p className="text-muted-foreground">
        Mesmo que o desvio seja real, ele é pequeno e descreve o passado. Cada sorteio é independente: o
        histórico não muda a chance de nenhuma dezena no próximo concurso.
      </p>
    </aside>
  );
}
