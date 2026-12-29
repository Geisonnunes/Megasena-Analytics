import { formatDiff } from "@/lib/format";
import { niceTicks } from "./ticks";
import { CHART } from "./theme";
import { ChartLegend } from "./legend";

export interface ForestRow {
  label: string;
  diff: number;
  low: number;
  high: number;
}

/** Diferença (ponto) e IC de 95% (traço) de cada estratégia contra o acaso (linha do zero). */
export function ForestPlot({ rows, digits, ariaLabel }: { rows: ForestRow[]; digits: number; ariaLabel: string }) {
  const ticks = niceTicks(Math.max(...rows.flatMap((r) => [Math.abs(r.low), Math.abs(r.high)])), 2);
  const max = ticks[ticks.length - 1];
  const x = (v: number) => `${50 + (v / max) * 50}%`;
  const axis = [...ticks.slice(1).map((t) => -t).reverse(), ...ticks];
  return (
    <div>
      <ChartLegend items={[{ label: "Diferença medida", color: CHART.series }, { label: "Intervalo de confiança de 95%", color: CHART.series, kind: "line" }, { label: "Igual ao acaso", color: CHART.reference, kind: "dash" }]} />
      <div role="img" aria-label={ariaLabel} className="grid grid-cols-[7.5rem_1fr] text-sm">
        {rows.map((r) => (
          <div key={r.label} className="contents">
            <span className="flex h-10 items-center pr-3">{r.label}</span>
            <span className="relative h-10" title={`${r.label}: ${formatDiff(r.diff, digits)} (${formatDiff(r.low, digits)} a ${formatDiff(r.high, digits)})`}>
              <span className="absolute inset-y-0 border-l-2 border-dashed" style={{ left: "50%", borderColor: CHART.reference }} />
              <span className="absolute top-1/2 h-0.5 -translate-y-1/2" style={{ left: x(r.low), right: `calc(100% - ${x(r.high)})`, background: CHART.series }} />
              <span className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2" style={{ left: x(r.diff), background: CHART.series, "--tw-ring-color": CHART.surface } as React.CSSProperties} />
            </span>
          </div>
        ))}
        <span />
        <span className="relative mx-0 h-6 border-t border-border text-xs text-muted-foreground">
          {axis.map((t, i) => (
            <span key={t} className="absolute top-1 whitespace-nowrap" style={{ left: x(t), transform: i === 0 ? "none" : i === axis.length - 1 ? "translateX(-100%)" : "translateX(-50%)" }}>
              {t === 0 ? "0" : formatDiff(t, digits)}
            </span>
          ))}
        </span>
      </div>
    </div>
  );
}
