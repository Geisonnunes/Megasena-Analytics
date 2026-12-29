import type { Metadata } from "next";
import Link from "next/link";
import { ErrorState } from "@/components/error-state";
import { PageTitle } from "@/components/page-title";
import { PoolForm } from "@/components/pool-form";
import { formatBRL, formatDateTime } from "@/lib/format";
import { settle } from "@/lib/settle";
import { api } from "@/services/api";

export const metadata: Metadata = { title: "Gerador de bolões" };
export const dynamic = "force-dynamic";

export default async function GeneratorPage() {
  const [pools, strategies] = await Promise.all([settle(api.pools()), settle(api.strategies())]);
  return (
    <>
      <PageTitle title="Gerador de bolões">
        Monte um conjunto de jogos distintos dentro do orçamento, com pouca redundância entre eles. É organização, não previsão.
      </PageTitle>
      <div className="grid gap-8 lg:grid-cols-[3fr_2fr]">
        {strategies.ok ? (
          <PoolForm strategies={strategies.data} />
        ) : (
          <ErrorState error={strategies.error} title="Não foi possível carregar as estratégias" />
        )}
        <aside aria-label="Como funciona" className="space-y-4 self-start rounded-md border border-border bg-surface p-5 text-sm">
          <h2 className="font-serif text-lg">O que o gerador faz</h2>
          <p>Escolhe jogos sem repetição e com poucas dezenas em comum, cobrindo bem as 60 dezenas e usando cada uma de forma equilibrada.</p>
          <p className="text-muted-foreground">
            Toda combinação de 6 dezenas tem a mesma chance de sair (1 em 50.063.860). Diversificar reduz acertos redundantes entre os jogos do bolão, mas não aumenta a chance de nenhum deles nem o retorno esperado.
          </p>
          <p className="text-muted-foreground">Mesma seed e mesmos parâmetros reproduzem exatamente os mesmos jogos.</p>
          <p className="text-muted-foreground">
            É um conjunto informal de apostas simples, não um Bolão CAIXA oficial (que tem regras, cotas e tarifas próprias). O preço por aposta é hipotético: confirme-o na Caixa antes de comprar.
          </p>
        </aside>
      </div>

      <section aria-labelledby="recentes" className="mt-12">
        <h2 id="recentes" className="font-serif text-2xl">Bolões recentes</h2>
        {!pools.ok ? (
          <div className="mt-4"><ErrorState error={pools.error} title="Não foi possível listar os bolões" /></div>
        ) : pools.data.length === 0 ? (
          <p className="mt-3 text-sm text-muted-foreground">Nenhum bolão ainda. Preencha o formulário para gerar o primeiro.</p>
        ) : (
          <ul className="mt-4 divide-y divide-border rounded-md border border-border bg-surface">
            {pools.data.map((p) => (
              <li key={p.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 p-4">
                <Link href={`/gerador/${p.id}`} className="font-medium text-gold hover:underline">{p.name}</Link>
                <span className="text-sm text-muted-foreground">
                  {p.games_count} jogos · {formatBRL(p.total_cost)} de {formatBRL(p.total_budget)} · {p.participant_count} participantes · {formatDateTime(p.created_at)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
