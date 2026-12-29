import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { AutoRefresh } from "@/components/auto-refresh";
import { ChartCard } from "@/components/chart-card";
import { ObservedExpectedBars } from "@/components/charts/bars";
import { ForestPlot } from "@/components/charts/forest";
import { DifferenceFunnel } from "@/components/charts/funnel";
import { ErrorState } from "@/components/error-state";
import { FiguresPanel } from "@/components/figures-panel";
import { PageTitle } from "@/components/page-title";
import { SimpleTable } from "@/components/simple-table";
import { Button } from "@/components/ui/button";
import { formatBRL, formatDate, formatDecimal, formatInt, formatP, formatPercent, formatDiff } from "@/lib/format";
import { settle } from "@/lib/settle";
import { ApiError, api } from "@/services/api";
import type { BacktestReport, BacktestResult, BacktestStrategyResult, Spread } from "@/types/api";
import { deleteBacktestAction } from "../actions";

export const metadata: Metadata = { title: "Simulação" };
export const dynamic = "force-dynamic";

const PER = 10_000; // taxa de quadras por 10.000 jogos
const spread = (s: Spread, digits: number) => `${formatDecimal(s.mean, digits)} ± ${formatDecimal(s.sd, digits)}`;

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ estrategia?: string | string[]; erro?: string }> };

export default async function SimulationPage({ params, searchParams }: Props) {
  const { id } = await params;
  const { estrategia, erro } = await searchParams;
  if (!/^\d+$/.test(id)) notFound();
  const res = await settle(api.backtest(Number(id)));
  if (!res.ok) {
    if (res.error instanceof ApiError && res.error.status === 404) notFound();
    return (
      <>
        <PageTitle title="Simulação" />
        <ErrorState error={res.error} title="Não foi possível carregar a simulação" />
      </>
    );
  }
  const run = res.data;
  const p = run.parameters;
  return (
    <>
      <PageTitle title={run.name}>
        Concursos {p.start_contest} a {p.end_contest}, com {p.n_games} jogos por concurso e {p.seeds} carteiras por estratégia (seed base {p.base_seed}).
      </PageTitle>
      {erro && <p role="alert" className="mb-6 rounded-md border border-destructive/50 bg-surface p-3 text-sm">Não foi possível apagar a simulação. Tente outra vez.</p>}
      {run.status === "running" && (
        <section aria-label="Andamento" className="rounded-md border border-border bg-surface p-5">
          <AutoRefresh />
          <p aria-live="polite">Simulando: {formatPercent(run.progress, 0)}</p>
          <progress className="mt-3 h-2 w-full accent-gold" max={1} value={run.progress} aria-label="Progresso da simulação" />
          <p className="mt-2 text-sm text-muted-foreground">Pode sair desta página: a simulação continua e fica na lista do simulador.</p>
        </section>
      )}
      {run.status === "failed" && <p role="alert" className="rounded-md border border-destructive/50 bg-surface p-5">A simulação falhou. {run.message}</p>}
      {run.result && <Report run={run} r={run.result} chosen={[estrategia].flat()[0]} />}
      <div className="mt-10 flex flex-wrap items-center gap-6 text-sm">
        <Link href="/simulador" className="text-gold hover:underline">Voltar ao simulador</Link>
        <form action={deleteBacktestAction.bind(null, run.id)}>
          <Button type="submit" variant="outline" size="sm">{run.status === "running" ? "Cancelar e apagar" : "Apagar simulação"}</Button>
        </form>
      </div>
    </>
  );
}

function Report({ run, r, chosen }: { run: BacktestReport; r: BacktestResult; chosen?: string }) {
  const p = run.parameters;
  const sel = r.strategies.find((s) => s.key === chosen) ?? r.strategies[0];
  const worstMde = Math.max(...r.strategies.map((s) => s.comparisons.mean_hits.mde));
  return (
    <>
      <section aria-labelledby="conclusao" className="rounded-md border border-border bg-surface p-5">
        <h2 id="conclusao" className="font-serif text-2xl">Conclusão</h2>
        <p className="mt-2 max-w-prose">{run.conclusion}</p>
        <p className="mt-3 flex flex-wrap gap-6 text-sm">
          <a href={`/simulador/${run.id}/export?formato=pdf`} className="text-gold hover:underline">Baixar relatório em PDF</a>
          <a href={`/simulador/${run.id}/export?formato=csv`} className="text-gold hover:underline">Baixar dados em CSV</a>
        </p>
      </section>
      <div className="mt-6">
        <FiguresPanel
          label="Resumo da simulação"
          figures={[
            { label: "Concursos avaliados", value: formatInt(r.data.n_contests), note: `De ${formatDate(r.data.first_date)} a ${formatDate(r.data.last_date)}.` },
            { label: "Média do acaso", value: formatDecimal(r.reference.across_sims.mean_hits.mean, 3), note: `Acertos por jogo em ${formatInt(r.reference.sims)} carteiras aleatórias. Teórico: 0,600.` },
            { label: "Diferença detectável", value: `±${formatDecimal(worstMde, 3)}`, note: "Na estratégia menos precisa. Diferenças menores podem passar despercebidas (poder de 80%)." },
            { label: "Custo no período", value: formatBRL(r.costs.total), note: `Por carteira, a ${formatBRL(p.ticket_price)} por aposta (hipotético: confirme na Caixa).` },
          ]}
        />
      </div>

      <div className="mt-6">
        <ChartCard
          title="Acertos por jogo: diferença para o acaso"
          description="Se o traço de uma estratégia cruza a linha do zero, a diferença dela não está demonstrada."
          footnote={`Valores-p corrigidos por Bonferroni para ${r.n_tests} testes.`}
        >
          <ForestPlot
            digits={3}
            rows={r.strategies.map((s) => ({ label: s.label, diff: s.comparisons.mean_hits.diff, low: s.comparisons.mean_hits.ci_low, high: s.comparisons.mean_hits.ci_high }))}
            ariaLabel={`Diferença de acertos por jogo contra o acaso: ${r.strategies.map((s) => `${s.label} ${formatDiff(s.comparisons.mean_hits.diff, 4)}`).join(", ")}`}
          />
          <div className="mt-4 overflow-x-auto">
            <SimpleTable
              caption="Média de acertos por jogo"
              rows={r.strategies}
              rowKey={(s) => s.key}
              columns={[
                { header: "Estratégia", cell: (s) => s.label },
                { header: "Média", cell: (s) => formatDecimal(s.comparisons.mean_hits.strategy, 4), align: "right" },
                { header: "Diferença", cell: (s) => formatDiff(s.comparisons.mean_hits.diff, 4), align: "right" },
                { header: "IC de 95%", cell: (s) => `${formatDiff(s.comparisons.mean_hits.ci_low, 4)} a ${formatDiff(s.comparisons.mean_hits.ci_high, 4)}`, align: "right" },
                { header: "Detectável", cell: (s) => `±${formatDecimal(s.comparisons.mean_hits.mde, 4)}`, align: "right" },
                { header: "p ajustado", cell: (s) => formatP(s.comparisons.mean_hits.p_adjusted_bonferroni), align: "right" },
                { header: "Leitura", cell: (s) => reading(s) },
              ]}
            />
          </div>
        </ChartCard>
      </div>

      <section aria-label="Premiação" className="mt-6">
        <ChartCard
          title="Quadras, quinas e senas por carteira"
          description="Média e desvio-padrão entre as seeds. O desvio mostra quanto o resultado muda só por trocar os jogos sorteados."
          footnote={
            <>
              Taxa teórica: {formatDecimal(r.theory.quadra_rate * PER, 2)} jogos com quadra ou mais a cada 10.000, para qualquer estratégia.
              {!r.quadra_testable && " Quadras esperadas de menos neste período para um teste confiável: sem valor-p."}
              {" "}Os prêmios são valores nominais da época e as senas não recebem valor; por isso não calculamos retorno sobre o custo.
            </>
          }
        >
          <div className="overflow-x-auto">
            <SimpleTable
              caption="Premiação por carteira"
              rows={r.strategies}
              rowKey={(s) => s.key}
              columns={[
                { header: "Estratégia", cell: (s) => s.label },
                { header: "Quadras", cell: (s) => spread(s.across_seeds.quadras, 1), align: "right" },
                { header: "Quinas", cell: (s) => spread(s.across_seeds.quinas, 2), align: "right" },
                { header: "Senas", cell: (s) => spread(s.across_seeds.senas, 2), align: "right" },
                { header: "Prêmios nominais", cell: (s) => `${formatBRL(s.across_seeds.prize_cents.mean / 100)} ± ${formatBRL(s.across_seeds.prize_cents.sd / 100)}`, align: "right" },
                { header: "Quadra ou mais / 10 mil", cell: (s) => formatDecimal(s.comparisons.quadra_rate.strategy * PER, 2), align: "right" },
                { header: "p ajustado", cell: (s) => formatP(s.comparisons.quadra_rate.p_adjusted_bonferroni), align: "right" },
              ]}
            />
          </div>
        </ChartCard>
      </section>

      <section aria-labelledby="detalhe" className="mt-10">
        <h2 id="detalhe" className="font-serif text-2xl">Detalhe por estratégia</h2>
        <nav aria-label="Estratégia detalhada" className="mt-3 flex flex-wrap gap-1">
          {r.strategies.map((s) => (
            <Link
              key={s.key}
              href={`/simulador/${run.id}?estrategia=${s.key}`}
              scroll={false}
              aria-current={s.key === sel.key ? "page" : undefined}
              className={`rounded-md px-3 py-1.5 text-sm ${s.key === sel.key ? "bg-raised text-foreground" : "text-muted-foreground hover:text-foreground"}`}
            >
              {s.label}
            </Link>
          ))}
        </nav>
        <div className="mt-4 grid gap-6 lg:grid-cols-2">
          <ChartCard
            title={`${sel.label}: diferença ao longo do tempo`}
            description="Diferença acumulada de acertos por jogo. A faixa se estreita conforme entram mais concursos."
            table={
              <SimpleTable
                caption="Diferença acumulada"
                rows={sel.evolution}
                rowKey={(e) => e.contest}
                columns={[
                  { header: "Até o concurso", cell: (e) => e.contest },
                  { header: "Diferença", cell: (e) => formatDiff(e.diff, 4), align: "right" },
                  { header: "Faixa do acaso", cell: (e) => `±${formatDecimal(e.band, 4)}`, align: "right" },
                ]}
              />
            }
          >
            <DifferenceFunnel points={sel.evolution} ariaLabel={`Diferença acumulada da estratégia ${sel.label}: termina em ${formatDiff(sel.comparisons.mean_hits.diff, 4)} acerto por jogo`} />
          </ChartCard>
          <ChartCard
            title={`${sel.label}: dezenas acertadas por jogo`}
            description="Proporção de jogos com cada número de acertos, contra a probabilidade teórica."
            table={
              <SimpleTable
                caption="Distribuição de acertos"
                rows={sel.hit_distribution}
                rowKey={(h) => h.hits}
                columns={[
                  { header: "Acertos", cell: (h) => h.hits },
                  { header: "Jogos", cell: (h) => formatInt(h.games), align: "right" },
                  { header: "Observado", cell: (h) => formatPercent(h.share, 4), align: "right" },
                  { header: "Teórico", cell: (h) => formatPercent(h.expected_share, 4), align: "right" },
                ]}
              />
            }
          >
            <ObservedExpectedBars
              data={sel.hit_distribution.map((h) => ({ label: String(h.hits), observed: h.share, expected: h.expected_share }))}
              ariaLabel={`Proporção de jogos por número de acertos: ${sel.hit_distribution.map((h) => `${h.hits}: ${formatPercent(h.share, 1)}`).join(", ")}`}
              expectedLabel="Teórico"
            />
          </ChartCard>
        </div>
      </section>

      <section aria-label="Organização dos jogos" className="mt-6">
        <ChartCard
          title="O que a organização dos jogos muda"
          description="Espalhar as dezenas altera a regularidade dos acertos entre concursos, não a média nem o retorno esperado."
        >
          <div className="overflow-x-auto">
            <SimpleTable
              caption="Regularidade dos acertos"
              rows={[
                ...r.strategies.map((s) => ({ label: s.label, best: s.across_seeds.best_hit.mean, sd: s.across_seeds.sd_total_hits.mean })),
                { label: "Referência aleatória", best: r.reference.across_sims.best_hit.mean, sd: r.reference.across_sims.sd_total_hits.mean },
              ]}
              rowKey={(s) => s.label}
              columns={[
                { header: "Estratégia", cell: (s) => s.label },
                { header: "Acertos do melhor jogo (média)", cell: (s) => formatDecimal(s.best, 3), align: "right" },
                { header: "Oscilação do total de acertos (DP)", cell: (s) => formatDecimal(s.sd, 2), align: "right" },
              ]}
            />
          </div>
        </ChartCard>
      </section>

      <aside aria-label="Como interpretar" className="mt-10 max-w-prose space-y-2 text-sm text-muted-foreground">
        {run.notes.map((n) => <p key={n}>{n}</p>)}
        <p className="break-all">Dados (SHA-256): {r.data.sha256}. Jogos (SHA-256): {r.games_sha256}.</p>
      </aside>
    </>
  );
}

function reading(s: BacktestStrategyResult): string {
  const p = s.comparisons.mean_hits.p_adjusted_bonferroni;
  if (p === undefined) return "Sem teste";
  return p < 0.05 ? "Desvio neste período" : "Compatível com o acaso";
}
