"use client";

import {
  Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { formatBy, type ValueFormat } from "./format";
import { ChartLegend } from "./legend";
import { AXIS_TICK, CHART } from "./theme";
import { niceTicks } from "./ticks";
import { TooltipBox, type TooltipRow } from "./tooltip";

export interface BarDatum {
  label: string;
  value: number;
  /** Linhas extras exibidas no tooltip. */
  extra?: TooltipRow[];
}

interface SimpleBarsProps {
  data: BarDatum[];
  ariaLabel: string;
  valueLabel: string;
  height?: number;
  reference?: { value: number; label: string };
  xInterval?: number | "preserveStartEnd";
  format?: ValueFormat;
}

/** Barras de uma série, a partir do zero, com linha de referência opcional ("esperado"). */
export function SimpleBars({
  data, ariaLabel, valueLabel, height = 280, reference, xInterval = 0, format = "int",
}: SimpleBarsProps) {
  const ticks = niceTicks(Math.max(reference?.value ?? 0, ...data.map((d) => d.value)));
  return (
    <div>
      {reference && (
        <ChartLegend
          items={[
            { label: valueLabel, color: CHART.series },
            { label: reference.label, color: CHART.reference, kind: "dash" },
          ]}
        />
      )}
      <div role="img" aria-label={ariaLabel} style={{ height }}>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 800, height }}>
          <BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }} barCategoryGap={2}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis dataKey="label" tick={AXIS_TICK} interval={xInterval} tickLine={false} axisLine={{ stroke: CHART.axis }} />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} domain={[0, ticks[ticks.length - 1]]} ticks={ticks} tickFormatter={(v) => formatBy(format, Number(v))} />
            <Tooltip
              cursor={{ fill: "#ffffff10" }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as BarDatum;
                return (
                  <TooltipBox
                    title={d.label}
                    rows={[{ label: valueLabel, value: formatBy(format, d.value), color: CHART.series }, ...(d.extra ?? [])]}
                  />
                );
              }}
            />
            {reference && <ReferenceLine y={reference.value} stroke={CHART.reference} strokeDasharray="5 4" strokeWidth={1.5} />}
            <Bar dataKey="value" fill={CHART.series} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export interface GroupedDatum {
  label: string;
  observed: number;
  expected: number;
  extra?: TooltipRow[];
}

/** Observado (ouro) × esperado sob o acaso (azul), lado a lado. */
export function ObservedExpectedBars({
  data, ariaLabel, height = 260, format = "pct0", observedLabel = "Observado", expectedLabel = "Esperado ao acaso",
}: {
  data: GroupedDatum[];
  ariaLabel: string;
  height?: number;
  format?: ValueFormat;
  observedLabel?: string;
  expectedLabel?: string;
}) {
  const ticks = niceTicks(Math.max(...data.flatMap((d) => [d.observed, d.expected])), 4);
  return (
    <div>
      <ChartLegend items={[{ label: observedLabel, color: CHART.series }, { label: expectedLabel, color: CHART.reference }]} />
      <div role="img" aria-label={ariaLabel} style={{ height }}>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height }}>
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap="22%" barGap={2}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: CHART.axis }} />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={48} domain={[0, ticks[ticks.length - 1]]} ticks={ticks} tickFormatter={(v) => formatBy(format, Number(v))} />
            <Tooltip
              cursor={{ fill: "#ffffff10" }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as GroupedDatum;
                return (
                  <TooltipBox
                    title={d.label}
                    rows={[
                      { label: observedLabel, value: formatBy(format, d.observed), color: CHART.series },
                      { label: expectedLabel, value: formatBy(format, d.expected), color: CHART.reference },
                      ...(d.extra ?? []),
                    ]}
                  />
                );
              }}
            />
            <Bar name={observedLabel} dataKey="observed" fill={CHART.series} radius={[3, 3, 0, 0]} isAnimationActive={false} />
            <Bar name={expectedLabel} dataKey="expected" fill={CHART.reference} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
