import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ChartCard } from "@/components/chart-card";
import { SimpleBars } from "@/components/charts/bars";
import { DrawNumbers } from "@/components/draw-numbers";
import { ErrorState } from "@/components/error-state";
import { FiguresPanel } from "@/components/figures-panel";
import { PageTitle } from "@/components/page-title";
import { SimpleTable } from "@/components/simple-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatBRL, formatDecimal, formatInt, pad2 } from "@/lib/format";
import { settle } from "@/lib/settle";
import { ApiError, api } from "@/services/api";
import type { PoolGames } from "@/types/api";
import { regenerateAction } from "../actions";

export const metadata: Metadata = { title: "Bolão" };
export const dynamic = "force-dynamic";

const ALG: Record<string, string> = { greedy_local: "guloso + busca local", greedy: "guloso", random: "sorteio" };
const STRAT: Record<string, string> = { random: "Aleatória", balanced: "Equilibrada", diversified: "Diversificada", coverage: "Cobertura", hybrid: "Híbrida" };
const bandLabel = (i: number) => `${pad2(i * 10 + 1)}-${pad2(i * 10 + 10)}`;

export default async function PoolPage({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ erro?: string }> }) {
  const { id } = await params;
  const { erro } = await searchParams;
  if (!/^\d+$/.test(id)) notFound();
  const result = await settle(api.poolGames(Number(id)));
  if (!result.ok) {
    if (result.error instanceof ApiError && result.error.status === 404) notFound();
    return (
      <>
        <PageTitle title="Bolão" />
        <ErrorState error={result.error} title="Não foi possível carregar o bolão" />
      </>
    );
  }
  return <Report data={result.data} erro={erro} />;
}

function Report({ data, erro }: { data: PoolGames; erro?: string }) {
  const { pool, games, report, notes } = data;
  const s = pool.strategy;
  const mean = report ? (report.n_games * 6) / 60 : 0;
  const usageData = report ? report.usage.map((u, i) => ({ label: pad2(i + 1), value: u })) : [];
  const overlapData = report
    ? Object.entries(report.overlap_histogram).map(([k, v]) => ({ label: k, value: v }))
    : [];
  return (
    <>
      <PageTitle title={pool.name}>
        Bolão com {pool.participant_count} participantes. Estratégia {STRAT[s.strategy] ?? s.strategy}, método {ALG[s.algorithm] ?? s.algorithm}.
      </PageTitle>
      {erro && (
        <p role="alert" className="mb-6 rounded-md border border-destructive/50 bg-surface p-3 text-sm">
          {erro === "seed" ? "A seed deve ser um inteiro entre 0 e 4.294.967.295." : "Não foi possível gerar de novo. Tente outra vez."}
        </p>
      )}
      {report && (
        <FiguresPanel
          label="Resumo do bolão"
          figures={[
            { label: "Jogos distintos", value: formatInt(report.n_games), note: `Aposta simples a ${formatBRL(pool.ticket_price)} (preço hipotético).` },
            { label: "Custo total", value: formatBRL(pool.total_cost), note: `Saldo de ${formatBRL(pool.balance)} do orçamento de ${formatBRL(pool.total_budget)}.` },
            { label: "Cobertura", value: `${report.coverage} de 60`, note: `Cada dezena aparece de ${report.usage_min} a ${report.usage_max} vezes.` },
            {
              label: "Sobreposição",
              value: `máx. ${report.max_overlap}`,
              note: `Média de ${formatDecimal(report.mean_overlap, 2)} dezenas em comum por par. Distância de Hamming: mínima ${report.min_hamming}, média ${formatDecimal(report.mean_hamming, 2)}.`,
            },
          ]}
        />
      )}
      {report && (
        <div className="mt-6">
          <FiguresPanel
            label="Cobertura combinatória"
            figures={[
              { label: "Dezenas cobertas", value: `${report.coverage} de 60`, note: "Dezenas que aparecem em algum jogo." },
              { label: "Pares distintos", value: `${formatInt(report.pairs_covered)}`, note: `De ${formatInt(report.pairs_total)} possíveis; máximo com ${report.n_games} jogos: ${formatInt(report.pairs_max_possible)}.` },
              { label: "Trios distintos", value: `${formatInt(report.trios_covered)}`, note: `De ${formatInt(report.trios_total)} possíveis; máximo com ${report.n_games} jogos: ${formatInt(report.trios_max_possible)}.` },
              { label: "Combinações de 6", value: formatInt(report.sixes_covered), note: `De ${formatInt(report.sixes_total)} possíveis: cobertura de 6 dezenas é praticamente nula, como em qualquer bolão.` },
            ]}
          />
        </div>
      )}
      <p className="mt-3 max-w-prose text-sm text-muted-foreground">
        Cobrir dezenas, pares, trios e combinações de seis são coisas diferentes: cobrir todas as 60 dezenas não faz o bolão cobrir quase nenhuma das 50.063.860 combinações possíveis.
      </p>

      <section aria-labelledby="exportar" className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-md border border-border bg-surface p-5">
        <h2 id="exportar" className="font-serif text-lg">Exportar</h2>
        <a href={`/gerador/${pool.id}/export?formato=csv`} className="text-sm text-gold hover:underline">Baixar CSV</a>
        <a href={`/gerador/${pool.id}/export?formato=pdf`} className="text-sm text-gold hover:underline">Baixar PDF</a>
        <form action={regenerateAction.bind(null, pool.id)} className="ml-auto flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <label htmlFor="r-seed" className="block text-sm text-muted-foreground">Seed (vazio = nova)</label>
            <Input id="r-seed" name="seed" type="number" min={0} max={4294967295} className="w-44" placeholder={String(s.seed)} />
          </div>
          <Button type="submit" variant="outline">Gerar de novo</Button>
        </form>
      </section>

      <section aria-labelledby="jogos" className="mt-10">
        <h2 id="jogos" className="font-serif text-2xl">Jogos</h2>
        <div className="mt-4 overflow-x-auto rounded-md border border-border bg-surface">
          <SimpleTable
            caption="Jogos do bolão"
            rows={games}
            rowKey={(g) => g.game_number}
            columns={[
              { header: "Jogo", cell: (g) => g.game_number },
              { header: "Dezenas", cell: (g) => <DrawNumbers numbers={g.numbers} size="sm" label={`Dezenas do jogo ${g.game_number}`} /> },
              { header: "Pares / ímpares", cell: (g) => `${g.evens} / ${g.odds}` },
              { header: "Faixas", cell: (g) => new Set(g.numbers.map((n) => Math.floor((n - 1) / 10))).size, align: "right" },
              { header: "Soma", cell: (g) => g.sum, align: "right" },
            ]}
          />
        </div>
      </section>

      {report && (
        <section aria-label="Relatório de diversificação" className="mt-10 grid gap-6 lg:grid-cols-2">
          <ChartCard
            title="Uso de cada dezena"
            description={`Quantas vezes cada dezena aparece nos ${report.n_games} jogos. A linha é o uso médio (${formatDecimal(mean, 1)}).`}
            table={<SimpleTable caption="Uso de cada dezena" rows={usageData} rowKey={(r) => r.label} columns={[{ header: "Dezena", cell: (r) => r.label }, { header: "Jogos", cell: (r) => r.value, align: "right" }]} />}
          >
            <SimpleBars data={usageData} valueLabel="Jogos com a dezena" ariaLabel={`Uso de cada dezena nos jogos: de ${report.usage_min} a ${report.usage_max} vezes`} reference={{ value: mean, label: `Uso médio (${formatDecimal(mean, 1)})` }} xInterval={4} />
          </ChartCard>
          <ChartCard
            title="Dezenas em comum entre pares de jogos"
            description="Eixo horizontal: quantas dezenas dois jogos têm em comum (0 a 5). Barras mais à esquerda significam menos redundância."
            table={<SimpleTable caption="Pares de jogos por interseção" rows={overlapData} rowKey={(r) => r.label} columns={[{ header: "Dezenas em comum", cell: (r) => r.label }, { header: "Pares", cell: (r) => formatInt(r.value), align: "right" }]} />}
          >
            <SimpleBars data={overlapData} valueLabel="Pares de jogos" ariaLabel={`Pares de jogos por dezenas em comum: ${overlapData.map((d) => `${d.value} com ${d.label}`).join(", ")}`} />
          </ChartCard>
        </section>
      )}

      {report && (
        <section aria-label="Paridade, faixas e maiores sobreposições" className="mt-6 grid gap-6 lg:grid-cols-3">
          <ChartCard title="Pares e ímpares" description="Quantos jogos têm cada divisão entre pares e ímpares.">
            <SimpleTable
              caption="Jogos por perfil de paridade"
              rows={Object.entries(report.parity_profiles)}
              rowKey={([k]) => k}
              columns={[{ header: "Perfil", cell: ([k]) => k }, { header: "Jogos", cell: ([, v]) => v, align: "right" }]}
            />
          </ChartCard>
          <ChartCard
            title="Faixas de dez"
            description="Quantas dezenas dos jogos caem em cada faixa."
            table={<SimpleTable caption="Dezenas por faixa" rows={report.band_usage.map((v, i) => ({ label: bandLabel(i), value: v }))} rowKey={(r) => r.label} columns={[{ header: "Faixa", cell: (r) => r.label }, { header: "Dezenas", cell: (r) => r.value, align: "right" }]} />}
          >
            <SimpleBars
              data={report.band_usage.map((v, i) => ({ label: bandLabel(i), value: v }))}
              valueLabel="Dezenas nos jogos"
              ariaLabel={`Dezenas dos jogos por faixa de dez: ${report.band_usage.map((v, i) => `${bandLabel(i)}: ${v}`).join(", ")}`}
              height={200}
            />
          </ChartCard>
          <ChartCard title="Maiores sobreposições" description={report.max_overlap <= 1 ? "Nenhum par de jogos tem mais de 1 dezena em comum." : "Pares de jogos com mais dezenas em comum."}>
            <SimpleTable
              caption="Pares de jogos com maior sobreposição"
              rows={report.top_overlaps}
              rowKey={(t) => `${t.game_a}-${t.game_b}`}
              columns={[
                { header: "Jogos", cell: (t) => `${t.game_a} e ${t.game_b}` },
                { header: "Em comum", cell: (t) => t.shared, align: "right" },
              ]}
            />
          </ChartCard>
        </section>
      )}

      <section aria-labelledby="cotas" className="mt-10 grid gap-8 lg:grid-cols-2">
        <div>
          <h2 id="cotas" className="font-serif text-2xl">Participantes e cotas</h2>
          <div className="mt-4 rounded-md border border-border bg-surface">
            <SimpleTable
              caption="Participantes e cotas"
              rows={pool.participants}
              rowKey={(p) => p.name + p.contribution}
              columns={[
                { header: "Participante", cell: (p) => p.name },
                { header: "Cota", cell: (p) => formatBRL(p.contribution), align: "right" },
                { header: "Parte", cell: (p) => `${formatDecimal(Number(p.share_percentage), 2)}%`, align: "right" },
              ]}
            />
          </div>
        </div>
        <div>
          <h2 className="font-serif text-2xl">Parâmetros registrados</h2>
          <dl className="mt-4 space-y-1.5 rounded-md border border-border bg-surface p-5 text-sm [&>div]:flex [&>div]:justify-between [&>div]:gap-4">
            <div><dt className="text-muted-foreground">Estratégia</dt><dd>{STRAT[s.strategy] ?? s.strategy}</dd></div>
            <div><dt className="text-muted-foreground">Método de busca</dt><dd>{ALG[s.algorithm] ?? s.algorithm}</dd></div>
            <div><dt className="text-muted-foreground">Faixas mínimas por jogo</dt><dd className="tabular-nums">{s.min_bands}</dd></div>
            <div><dt className="text-muted-foreground">Seed</dt><dd className="tabular-nums">{s.seed}</dd></div>
            <div><dt className="text-muted-foreground">Perfis (pares/ímpares)</dt><dd className="text-right">{s.profiles.length ? s.profiles.map((p) => `${p.evens}/${6 - p.evens} ×${p.weight}`).join(", ") : "sem controle"}</dd></div>
            <div><dt className="text-muted-foreground">Pesos</dt><dd className="text-right">máx. {s.weights.max_overlap}, média {s.weights.mean_overlap}, interseção² {s.weights.sq_overlap}, cobertura {s.weights.coverage}, equilíbrio {s.weights.balance}, pares {s.weights.pair_coverage}</dd></div>
          </dl>
        </div>
      </section>

      <aside aria-label="Como interpretar" className="mt-10 max-w-prose space-y-2 text-sm text-muted-foreground">
        {notes.map((n) => <p key={n}>{n}</p>)}
      </aside>
      <p className="mt-8 text-sm"><Link href="/gerador" className="text-gold hover:underline">Criar outro bolão</Link></p>
    </>
  );
}
