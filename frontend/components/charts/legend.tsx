export interface LegendItem {
  label: string;
  color: string;
  /** "line" para séries de linha, "box" (padrão) para barras e áreas, "dash" para referências. */
  kind?: "box" | "line" | "dash";
}

/** Legenda em HTML (ordem previsível, texto em tinta neutra; a cor está só na amostra). */
export function ChartLegend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground">
      {items.map((it) => (
        <li key={it.label} className="flex items-center gap-2">
          {it.kind === "line" ? (
            <span aria-hidden className="h-0.5 w-4" style={{ background: it.color }} />
          ) : it.kind === "dash" ? (
            <span aria-hidden className="h-0 w-4 border-t-2 border-dashed" style={{ borderColor: it.color }} />
          ) : (
            <span aria-hidden className="size-2.5 rounded-[2px]" style={{ background: it.color }} />
          )}
          {it.label}
        </li>
      ))}
    </ul>
  );
}
