import type { Metadata } from "next";
import Link from "next/link";
import { DrawNumbers } from "@/components/draw-numbers";
import { ErrorState } from "@/components/error-state";
import { PageTitle } from "@/components/page-title";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatBRL, formatDate, formatInt, pad2 } from "@/lib/format";
import { dateParam, enumParam, intParam, type RawParams } from "@/lib/params";
import { settle } from "@/lib/settle";
import { href } from "@/lib/url";
import { api } from "@/services/api";
import type { Contest, PrizeTier } from "@/types/api";

export const metadata: Metadata = { title: "Histórico" };
export const dynamic = "force-dynamic";

const PAGE_SIZE = 25;
const ACC = ["sim", "nao"] as const;
const ORD = ["desc", "asc"] as const;

const selectClass = "h-8 w-full rounded-md border border-input bg-background px-2 text-sm";

export default async function HistoryPage({ searchParams }: { searchParams: Promise<RawParams> }) {
  const sp = await searchParams;
  const f = {
    concurso: intParam(sp.concurso),
    dezena: intParam(sp.dezena, 1, 60),
    de: dateParam(sp.de),
    ate: dateParam(sp.ate),
    acumulou: enumParam(sp.acumulou, ACC),
    ordem: enumParam(sp.ordem, ORD) ?? "desc",
  };
  const page = intParam(sp.pagina) ?? 1;
  const badRange = !!(f.de && f.ate && f.de > f.ate);

  const result = badRange
    ? null
    : await settle(
        api.contests({
          limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE, number: f.dezena, contest: f.concurso,
          date_from: f.de, date_to: f.ate, order: f.ordem,
          accumulated: f.acumulou ? f.acumulou === "sim" : undefined,
        }),
      );

  const keep = { concurso: f.concurso, dezena: f.dezena, de: f.de, ate: f.ate, acumulou: f.acumulou, ordem: f.ordem === "desc" ? undefined : f.ordem };
  const hasFilters = Object.values(keep).some((v) => v !== undefined);
  const total = result?.ok ? result.data.total : 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <>
      <PageTitle title="Histórico">Todos os concursos importados da Caixa, com as dezenas e a premiação de cada faixa.</PageTitle>

      <form action="/historico" method="get" aria-label="Filtros do histórico" className="mb-6 grid gap-3 rounded-md border border-border bg-surface p-4 sm:grid-cols-3 lg:grid-cols-6">
        <Field label="Concurso" htmlFor="f-concurso">
          <Input id="f-concurso" name="concurso" type="number" min={1} inputMode="numeric" placeholder="ex.: 2500" defaultValue={f.concurso} />
        </Field>
        <Field label="Dezena sorteada" htmlFor="f-dezena">
          <select id="f-dezena" name="dezena" defaultValue={f.dezena ?? ""} className={selectClass}>
            <option value="">Todas</option>
            {Array.from({ length: 60 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{pad2(n)}</option>)}
          </select>
        </Field>
        <Field label="De" htmlFor="f-de"><Input id="f-de" name="de" type="date" defaultValue={f.de} /></Field>
        <Field label="Até" htmlFor="f-ate"><Input id="f-ate" name="ate" type="date" defaultValue={f.ate} /></Field>
        <Field label="Acumulou" htmlFor="f-acumulou">
          <select id="f-acumulou" name="acumulou" defaultValue={f.acumulou ?? ""} className={selectClass}>
            <option value="">Todos</option>
            <option value="sim">Sim</option>
            <option value="nao">Não</option>
          </select>
        </Field>
        <Field label="Ordem" htmlFor="f-ordem">
          <select id="f-ordem" name="ordem" defaultValue={f.ordem} className={selectClass}>
            <option value="desc">Mais recentes</option>
            <option value="asc">Mais antigos</option>
          </select>
        </Field>
        <div className="flex items-center gap-3 sm:col-span-3 lg:col-span-6">
          <Button type="submit">Filtrar</Button>
          {hasFilters && <Link href="/historico" className="text-sm text-gold hover:underline">Limpar filtros</Link>}
        </div>
      </form>

      {badRange ? (
        <p role="alert" className="rounded-md border border-border bg-surface p-5">
          A data inicial é posterior à final. Ajuste o período para ver os concursos.
        </p>
      ) : result && !result.ok ? (
        <ErrorState error={result.error} title="Não foi possível carregar o histórico" />
      ) : result && result.ok ? (
        <HistoryTable data={result.data} page={page} pages={pages} keep={keep} highlight={f.dezena} />
      ) : null}
    </>
  );
}

function Field({ label, htmlFor, children }: { label: string; htmlFor: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="block text-sm text-muted-foreground">{label}</label>
      {children}
    </div>
  );
}

function tier(c: Contest, n: number): PrizeTier | undefined {
  return c.prize_tiers.find((t) => t.tier === n);
}

function Prize({ t }: { t?: PrizeTier }) {
  if (!t) return <span className="text-muted-foreground">n/d</span>;
  if (t.winners === 0) return <span className="text-muted-foreground">Sem ganhadores</span>;
  return (
    <span>
      {formatInt(t.winners)} {t.winners === 1 ? "ganhador" : "ganhadores"}
      <span className="block text-muted-foreground">{formatBRL(t.prize_amount)}</span>
    </span>
  );
}

function HistoryTable({ data, page, pages, keep, highlight }: { data: import("@/types/api").ContestPage; page: number; pages: number; keep: Record<string, string | number | undefined>; highlight?: number }) {
  if (data.items.length === 0) {
    return (
      <div className="rounded-md border border-border bg-surface p-6">
        <h2 className="font-serif text-xl">Nenhum concurso encontrado</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {page > 1 ? "Esta página está além do último resultado." : "Nenhum concurso atende a esses filtros. Amplie o período ou remova algum filtro."}
        </p>
        <Link href="/historico" className="mt-3 inline-block text-sm text-gold hover:underline">Ver todos os concursos</Link>
      </div>
    );
  }
  const first = (page - 1) * PAGE_SIZE + 1;
  const last = first + data.items.length - 1;
  return (
    <>
      <p className="mb-3 text-sm text-muted-foreground" aria-live="polite">
        {formatInt(data.total)} {data.total === 1 ? "concurso" : "concursos"}. Mostrando {formatInt(first)} a {formatInt(last)}.
      </p>
      <div className="rounded-md border border-border bg-surface">
        <Table>
          <caption className="sr-only">Concursos da Mega-Sena</caption>
          <TableHeader>
            <TableRow>
              <TableHead scope="col">Concurso</TableHead>
              <TableHead scope="col">Data</TableHead>
              <TableHead scope="col">Dezenas</TableHead>
              <TableHead scope="col">Sena</TableHead>
              <TableHead scope="col" className="hidden md:table-cell">Quina</TableHead>
              <TableHead scope="col" className="hidden md:table-cell">Quadra</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((c) => (
              <TableRow key={c.contest_number}>
                <TableCell className="font-medium tabular-nums">{c.contest_number}</TableCell>
                <TableCell className="whitespace-nowrap tabular-nums">{formatDate(c.draw_date)}</TableCell>
                <TableCell><DrawNumbers numbers={c.numbers} size="sm" highlight={highlight} /></TableCell>
                <TableCell className="text-sm">
                  {c.accumulated ? <span>Acumulou</span> : <Prize t={tier(c, 1)} />}
                </TableCell>
                <TableCell className="hidden text-sm md:table-cell"><Prize t={tier(c, 2)} /></TableCell>
                <TableCell className="hidden text-sm md:table-cell"><Prize t={tier(c, 3)} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <nav aria-label="Paginação" className="mt-4 flex items-center justify-between text-sm">
        {page > 1 ? (
          <Link rel="prev" href={href("/historico", { ...keep, pagina: page - 1 })} className="text-gold hover:underline">Página anterior</Link>
        ) : <span />}
        <span className="text-muted-foreground">Página {formatInt(page)} de {formatInt(pages)}</span>
        {page < pages ? (
          <Link rel="next" href={href("/historico", { ...keep, pagina: page + 1 })} className="text-gold hover:underline">Próxima página</Link>
        ) : <span />}
      </nav>
    </>
  );
}
