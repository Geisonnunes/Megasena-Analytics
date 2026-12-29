/** Texto de interpretação. Descreve compatibilidade com o acaso; nunca sugere previsão. */
export const ALPHA = 0.05;

export function describeP(p: number | undefined | null): { label: string; detectable: boolean } {
  if (p === undefined || p === null || Number.isNaN(p)) return { label: "Sem dados suficientes", detectable: false };
  return p < ALPHA
    ? { label: "Desvio detectável em relação ao acaso", detectable: true }
    : { label: "Compatível com o acaso", detectable: false };
}

export function describeDeviation(z: number): string {
  const a = Math.abs(z);
  if (a < 1) return "próxima do esperado";
  const dir = z > 0 ? "acima" : "abaixo";
  if (a < 2) return `levemente ${dir} do esperado`;
  if (a < 3) return `${dir} do esperado`;
  return `bem ${dir} do esperado`;
}

export function windowLabel(window?: number): string {
  return window ? `últimos ${window} concursos` : "histórico completo";
}
