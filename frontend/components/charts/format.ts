import { formatDecimal, formatInt, formatPercent } from "@/lib/format";

/** Formatos serializáveis: Server Components não podem passar funções a Client Components. */
export type ValueFormat = "int" | "pct0" | "pct1" | "dec1";

export function formatBy(format: ValueFormat, v: number): string {
  switch (format) {
    case "int": return formatInt(Math.round(v));
    case "pct0": return formatPercent(v, 0);
    case "pct1": return formatPercent(v, 1);
    case "dec1": return formatDecimal(v, 1);
  }
}
