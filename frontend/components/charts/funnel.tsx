"use client";

import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDecimal, formatDiff, formatInt } from "@/lib/format";
import type { EvolutionPoint } from "@/types/api";
import { ChartLegend } from "./legend";
import { AXIS_TICK, CHART } from "./theme";
import { niceTicks } from "./ticks";
import { TooltipBox } from "./tooltip";

/** Diferença acumulada contra a referência aleatória, dentro da faixa que o acaso produz. */
export function DifferenceFunnel({ points, ariaLabel }: { points: EvolutionPoint[]; ariaLabel: string }) {
  const data = points.map((p) => ({ ...p, range: [-p.band, p.band] as [number, number] }));
  const ticks = niceTicks(Math.max(...points.flatMap((p) => [Math.abs(p.diff), p.band])), 2);
  const axis = [...ticks.slice(1).map((t) => -t).reverse(), ...ticks];
  return (
    <div>
      <ChartLegend
        items={[
          { label: "Diferença acumulada", color: CHART.series, kind: "line" },
          { label: "Faixa de 95% do acaso", color: CHART.reference },
          { label: "Igual ao acaso", color: CHART.reference, kind: "dash" },
        ]}
      />
      <div role="img" aria-label={ariaLabel} style={{ height: 280 }}>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height: 280 }}>
          <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis dataKey="contest" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: CHART.axis }} type="number" domain={["dataMin", "dataMax"]} />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={60} domain={[axis[0], axis[axis.length - 1]]} ticks={axis} tickFormatter={(v) => (Number(v) === 0 ? "0" : formatDiff(Number(v), 3))} />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as EvolutionPoint;
                return (
                  <TooltipBox
                    title={`Até o concurso ${d.contest} (${formatInt(d.n_contests)} avaliados)`}
                    rows={[
                      { label: "Diferença", value: formatDiff(d.diff, 4), color: CHART.series },
                      { label: "Faixa do acaso", value: `±${formatDecimal(d.band, 4)}`, color: CHART.reference },
                    ]}
                  />
                );
              }}
            />
            <Area dataKey="range" stroke="none" fill={CHART.reference} fillOpacity={0.14} isAnimationActive={false} activeDot={false} />
            <ReferenceLine y={0} stroke={CHART.reference} strokeDasharray="5 4" strokeWidth={1.5} />
            <Line dataKey="diff" stroke={CHART.series} strokeWidth={2} dot={false} activeDot={{ r: 4, stroke: CHART.surface, strokeWidth: 2 }} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
