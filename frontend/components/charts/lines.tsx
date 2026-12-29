"use client";

import {
  Area, ComposedChart, CartesianGrid, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { formatDecimal, formatPercent } from "@/lib/format";
import { ChartLegend } from "./legend";
import { AXIS_TICK, CHART } from "./theme";
import { TooltipBox } from "./tooltip";

export interface CumulativePoint {
  contest: number;
  n_contests: number;
  relative_frequency: number;
  ci_low: number;
  ci_high: number;
}

/** Frequência acumulada de uma dezena com IC 95%: converge para a linha de 10%. */
export function CumulativeFrequencyChart({ points, expected, ariaLabel }: { points: CumulativePoint[]; expected: number; ariaLabel: string }) {
  const data = points.map((p) => ({ ...p, band: [p.ci_low, p.ci_high] as [number, number] }));
  return (
    <div>
      <ChartLegend
        items={[
          { label: "Frequência acumulada", color: CHART.series, kind: "line" },
          { label: "Intervalo de confiança de 95%", color: CHART.series },
          { label: `Esperado ao acaso (${formatPercent(expected, 0)})`, color: CHART.reference, kind: "dash" },
        ]}
      />
      <div role="img" aria-label={ariaLabel} style={{ height: 280 }}>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height: 280 }}>
          <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis dataKey="contest" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: CHART.axis }} type="number" domain={["dataMin", "dataMax"]} />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={48} domain={[0.04, 0.2]} tickFormatter={(v) => formatPercent(Number(v), 0)} allowDataOverflow />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as CumulativePoint;
                return (
                  <TooltipBox
                    title={`Até o concurso ${d.contest}`}
                    rows={[
                      { label: "Frequência", value: formatPercent(d.relative_frequency, 2), color: CHART.series },
                      { label: "IC 95%", value: `${formatPercent(d.ci_low, 1)} a ${formatPercent(d.ci_high, 1)}` },
                      { label: "Esperado", value: formatPercent(expected, 1), color: CHART.reference },
                    ]}
                  />
                );
              }}
            />
            <Area dataKey="band" stroke="none" fill={CHART.series} fillOpacity={0.14} isAnimationActive={false} activeDot={false} />
            <ReferenceLine y={expected} stroke={CHART.reference} strokeDasharray="5 4" strokeWidth={1.5} />
            <Line dataKey="relative_frequency" stroke={CHART.series} strokeWidth={2} dot={false} activeDot={{ r: 4, stroke: CHART.surface, strokeWidth: 2 }} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export interface RollingPoint {
  contest: number;
  mean_sum: number;
}

/** Média móvel da soma das dezenas, com a média teórica e ±2 erros-padrão. */
export function RollingSumChart({
  points, theoreticalMean, standardError, window, ariaLabel,
}: { points: RollingPoint[]; theoreticalMean: number; standardError: number; window: number; ariaLabel: string }) {
  const lo = Math.floor((theoreticalMean - 4 * standardError) / 5) * 5;
  const hi = Math.ceil((theoreticalMean + 4 * standardError) / 5) * 5;
  return (
    <div>
      <ChartLegend
        items={[
          { label: `Média móvel de ${window} concursos`, color: CHART.series, kind: "line" },
          { label: `Média teórica (${formatDecimal(theoreticalMean, 0)})`, color: CHART.reference, kind: "dash" },
          { label: "±2 erros-padrão", color: CHART.reference },
        ]}
      />
      <div role="img" aria-label={ariaLabel} style={{ height: 280 }}>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height: 280 }}>
          <ComposedChart data={points} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis dataKey="contest" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: CHART.axis }} type="number" domain={["dataMin", "dataMax"]} />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} domain={[lo, hi]} tickCount={Math.round((hi - lo) / 5) + 1} tickFormatter={(v) => String(Math.round(Number(v)))} allowDataOverflow />
            <ReferenceArea y1={theoreticalMean - 2 * standardError} y2={theoreticalMean + 2 * standardError} fill={CHART.reference} fillOpacity={0.12} ifOverflow="hidden" />
            <ReferenceLine y={theoreticalMean} stroke={CHART.reference} strokeDasharray="5 4" strokeWidth={1.5} />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as RollingPoint;
                return (
                  <TooltipBox
                    title={`Janela de ${window} concursos até o ${d.contest}`}
                    rows={[
                      { label: "Média da soma", value: formatDecimal(d.mean_sum, 1), color: CHART.series },
                      { label: "Teórica", value: formatDecimal(theoreticalMean, 1), color: CHART.reference },
                    ]}
                  />
                );
              }}
            />
            <Line dataKey="mean_sum" stroke={CHART.series} strokeWidth={2} dot={false} activeDot={{ r: 4, stroke: CHART.surface, strokeWidth: 2 }} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
