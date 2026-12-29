import type { ReactNode } from "react";

/** Moldura de gráfico: título, descrição, gráfico e alternativa em tabela (acessibilidade). */
export function ChartCard({
  title, description, children, table, footnote,
}: { title: string; description?: ReactNode; children: ReactNode; table?: ReactNode; footnote?: ReactNode }) {
  return (
    <section className="rounded-md border border-border bg-surface p-5">
      <h2 className="font-serif text-xl">{title}</h2>
      {description && <p className="mt-1 max-w-prose text-sm text-muted-foreground">{description}</p>}
      <div className="mt-4">{children}</div>
      {footnote && <div className="mt-3 text-sm text-muted-foreground">{footnote}</div>}
      {table && (
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer text-gold hover:underline">Ver como tabela</summary>
          <div className="mt-2 max-h-80 overflow-auto">{table}</div>
        </details>
      )}
    </section>
  );
}
