import type { Metadata } from "next";
import Link from "next/link";
import { ErrorState } from "@/components/error-state";
import { PageTitle } from "@/components/page-title";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { enumParam, intParam, type RawParams } from "@/lib/params";
import { href } from "@/lib/url";
import { windowLabel } from "@/lib/interpret";
import { cn } from "@/lib/utils";
import type { Scope } from "@/services/api";
import { CombinationsTab, DelaysTab, FrequencyTab, ParityTab, RangesTab, RepetitionsTab, SumTab } from "./tabs";

export const metadata: Metadata = { title: "Estatísticas" };
export const dynamic = "force-dynamic";

const TABS = [
  ["frequencia", "Frequência"],
  ["atrasos", "Atrasos"],
  ["paridade", "Pares e ímpares"],
  ["faixas", "Faixas"],
  ["soma", "Soma"],
  ["repeticoes", "Repetições"],
  ["combinacoes", "Pares e trios"],
] as const;
const WINDOWS = [50, 100, 500, 1000] as const;

export default async function StatisticsPage({ searchParams }: { searchParams: Promise<RawParams> }) {
  const sp = await searchParams;
  const aba = enumParam(sp.aba, TABS.map((t) => t[0])) ?? "frequencia";
  const janela = intParam(sp.janela);
  const ate = intParam(sp.ate);
  const scope: Scope = { window: janela, end_contest: ate };
  const keep = { janela, ate };

  return (
    <>
      <PageTitle title="Estatísticas">
        Indicadores calculados no servidor a partir do histórico completo ou de uma janela. Todos comparam os dados
        com o que se esperaria ao acaso.
      </PageTitle>

      <form action="/estatisticas" method="get" aria-label="Filtros históricos" className="mb-6 flex flex-wrap items-end gap-4 rounded-md border border-border bg-surface p-4">
        <input type="hidden" name="aba" value={aba} />
        <div className="space-y-1">
          <label htmlFor="janela" className="block text-sm text-muted-foreground">Período analisado</label>
          <select id="janela" name="janela" defaultValue={janela ?? ""} className="block h-8 rounded-md border border-input bg-background px-2 text-sm">
            <option value="">Histórico completo</option>
            {WINDOWS.map((w) => <option key={w} value={w}>Últimos {w} concursos</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="ate" className="block text-sm text-muted-foreground">Até o concurso</label>
          <Input id="ate" name="ate" type="number" min={1} inputMode="numeric" placeholder="o mais recente" defaultValue={ate} className="w-40" />
        </div>
        <Button type="submit">Aplicar</Button>
        {(janela || ate) && <Link href={href("/estatisticas", { aba })} className="pb-1.5 text-sm text-gold hover:underline">Limpar</Link>}
        <p className="basis-full text-sm text-muted-foreground">
          Exibindo: {windowLabel(janela)}{ate ? `, até o concurso ${ate}` : ""}. Com o recorte “até o concurso”, nenhum dado posterior é usado.
        </p>
      </form>

      <nav aria-label="Seções de estatísticas" className="mb-6 flex flex-wrap gap-1 border-b border-border">
        {TABS.map(([id, label]) => (
          <Link
            key={id}
            href={href("/estatisticas", { aba: id, ...keep })}
            aria-current={aba === id ? "page" : undefined}
            className={cn(
              "-mb-px border-b-2 px-3 py-2 text-sm transition-colors",
              aba === id ? "border-gold text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </Link>
        ))}
      </nav>

      <TabContent aba={aba} scope={scope} sp={sp} />
    </>
  );
}

async function TabContent({ aba, scope, sp }: { aba: (typeof TABS)[number][0]; scope: Scope; sp: RawParams }) {
  try {
    switch (aba) {
      case "frequencia": return await FrequencyTab({ scope });
      case "atrasos": return await DelaysTab({ scope });
      case "paridade": return await ParityTab({ scope });
      case "faixas": return await RangesTab({ scope });
      case "soma": return await SumTab({ scope });
      case "repeticoes": return await RepetitionsTab({ scope });
      case "combinacoes": return await CombinationsTab({ scope, sp });
    }
  } catch (error) {
    return <ErrorState error={error} title="Não foi possível carregar esta seção" />;
  }
}
