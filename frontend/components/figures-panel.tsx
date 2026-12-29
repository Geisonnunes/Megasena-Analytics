import type { ReactNode } from "react";

export interface Figure {
  label: string;
  value: ReactNode;
  note?: ReactNode;
}

/** Faixa de indicadores separada por fios (uma superfície, não uma grade de cartões). */
export function FiguresPanel({ figures, label }: { figures: Figure[]; label: string }) {
  return (
    <section aria-label={label} className="rounded-md border border-border bg-surface">
      <dl className="grid grid-cols-1 divide-y divide-border sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x [&>div]:p-5 sm:[&>div]:border-b sm:[&>div]:border-border lg:[&>div]:border-b-0">
        {figures.map((f) => (
          <div key={f.label}>
            <dt className="text-sm text-muted-foreground">{f.label}</dt>
            <dd className="mt-1 font-serif text-3xl tabular-nums leading-tight">{f.value}</dd>
            {f.note && <p className="mt-1.5 text-sm text-muted-foreground">{f.note}</p>}
          </div>
        ))}
      </dl>
    </section>
  );
}
