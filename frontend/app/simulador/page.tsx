import type { Metadata } from "next";
import Link from "next/link";
import { BacktestForm } from "@/components/backtest-form";
import { ErrorState } from "@/components/error-state";
import { PageTitle } from "@/components/page-title";
import { formatDateTime, formatInt, formatPercent } from "@/lib/format";
import { settle } from "@/lib/settle";
import { api } from "@/services/api";

export const metadata: Metadata = { title: "Simulador" };
export const dynamic = "force-dynamic";

const STATUS = { running: "em andamento", done: "concluída", failed: "falhou" } as const;

export default async function SimulatorPage() {
  const [runs, strategies] = await Promise.all([settle(api.backtests()), settle(api.backtestStrategies())]);
  return (
    <>
      <PageTitle title="Simulador">
        Confronta estratégias com concursos passados, em ordem cronológica, e compara com jogos aleatórios. Mede o passado, não prevê sorteios.
      </PageTitle>
      <div className="grid gap-8 lg:grid-cols-[3fr_2fr]">
        {strategies.ok ? (
          <BacktestForm strategies={strategies.data} />
        ) : (
          <ErrorState error={strategies.error} title="Não foi possível carregar as estratégias" />
        )}
        <aside aria-label="O que esperar" className="space-y-4 self-start rounded-md border border-border bg-surface p-5 text-sm">
          <h2 className="font-serif text-lg">O que esperar do resultado</h2>
          <p>
            As cinco estratégias do gerador não olham o histórico. Em média, qualquer jogo acerta 0,6 dezena, então o resultado mais provável é nenhuma delas se distinguir do acaso.
          </p>
          <p className="text-muted-foreground">
            Os controles históricos testam a crença de que dezenas frequentes ou atrasadas acertam mais. A cada concurso, eles só enxergam os concursos anteriores.
          </p>
          <p className="text-muted-foreground">
            Repetir a simulação com outros períodos até achar uma diferença não prova nada: com tentativas suficientes, o acaso sempre produz uma.
          </p>
          <p className="text-muted-foreground">Com os valores padrão, a simulação leva cerca de um minuto.</p>
        </aside>
      </div>
      <section aria-labelledby="recentes" className="mt-12">
        <h2 id="recentes" className="font-serif text-2xl">Simulações recentes</h2>
        {!runs.ok ? (
          <div className="mt-4"><ErrorState error={runs.error} title="Não foi possível listar as simulações" /></div>
        ) : runs.data.length === 0 ? (
          <p className="mt-3 text-sm text-muted-foreground">Nenhuma simulação ainda. Escolha as estratégias e inicie a primeira.</p>
        ) : (
          <ul className="mt-4 divide-y divide-border rounded-md border border-border bg-surface">
            {runs.data.map((r) => (
              <li key={r.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 p-4">
                <Link href={`/simulador/${r.id}`} className="font-medium text-gold hover:underline">{r.name}</Link>
                <span className="text-sm text-muted-foreground">
                  {STATUS[r.status]}{r.status === "running" && ` (${formatPercent(r.progress, 0)})`} · concursos {r.parameters.start_contest} a {r.parameters.end_contest} · {formatInt(r.parameters.n_games)} jogos · {r.parameters.seeds} seeds · {formatDateTime(r.created_at)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
