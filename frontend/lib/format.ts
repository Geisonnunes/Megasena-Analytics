const nf = new Intl.NumberFormat("pt-BR");
const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const formatInt = (n: number) => nf.format(n);

export function formatDecimal(n: number, digits = 2): string {
  return n.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function formatPercent(fraction: number, digits = 1): string {
  return `${formatDecimal(fraction * 100, digits)}%`;
}

/** Valor monetário vindo da API como string decimal ("15317036.35"). */
export function formatBRL(value: string | number): string {
  return brl.format(Number(value));
}

/** "2026-12-15" -> "15/12/2026" (sem fuso: não passa por Date). */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  // Fuso fixo: o mesmo texto em qualquer servidor ou navegador.
  return d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" });
}

/** Dezena com dois dígitos: 4 -> "04". */
export const pad2 = (n: number) => String(n).padStart(2, "0");

export function formatP(p: number | undefined | null): string {
  if (p === undefined || p === null || Number.isNaN(p)) return "n/d";
  if (p < 0.001) return "< 0,001";
  return formatDecimal(p, p < 0.01 ? 4 : 3);
}

export function formatSigned(n: number, digits = 1): string {
  const s = formatDecimal(Math.abs(n), digits);
  return n < 0 ? `−${s}` : `+${s}`;
}

/** Como formatSigned, mas sem sinal quando o valor arredonda para zero ("−0,000" sugeriria uma diferença). */
export function formatDiff(n: number, digits: number): string {
  const s = formatDecimal(Math.abs(n), digits);
  return /[1-9]/.test(s) ? formatSigned(n, digits) : s;
}
