"use client";

import type { ReactNode } from "react";

export interface TooltipRow {
  label: string;
  value: ReactNode;
  color?: string;
}

/** Tooltip padrão dos gráficos: título + linhas rótulo/valor. */
export function TooltipBox({ title, rows }: { title: ReactNode; rows: TooltipRow[] }) {
  return (
    <div className="min-w-40 rounded-md border border-border bg-popover px-3 py-2 text-sm text-popover-foreground">
      <div className="mb-1 font-medium">{title}</div>
      <dl className="space-y-0.5">
        {rows.map((r) => (
          <div key={r.label} className="flex items-baseline justify-between gap-4">
            <dt className="flex items-center gap-1.5 text-muted-foreground">
              {r.color && (
                <span aria-hidden className="inline-block size-2.5 rounded-sm" style={{ background: r.color }} />
              )}
              {r.label}
            </dt>
            <dd className="tabular-nums">{r.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
