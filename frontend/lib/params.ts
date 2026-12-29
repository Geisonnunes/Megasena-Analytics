/** Parâmetros de URL (searchParams) -> valores validados. Entrada inválida vira undefined. */
export type RawParams = Record<string, string | string[] | undefined>;

export function one(v: string | string[] | undefined): string | undefined {
  return Array.isArray(v) ? v[0] : v;
}

export function intParam(v: string | string[] | undefined, min = 1, max = Number.MAX_SAFE_INTEGER): number | undefined {
  const s = one(v);
  if (s === undefined || !/^\d+$/.test(s)) return undefined;
  const n = Number(s);
  return n >= min && n <= max ? n : undefined;
}

export function dateParam(v: string | string[] | undefined): string | undefined {
  const s = one(v);
  if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return undefined;
  return Number.isNaN(Date.parse(s)) ? undefined : s;
}

export function enumParam<T extends string>(v: string | string[] | undefined, allowed: readonly T[]): T | undefined {
  const s = one(v);
  return allowed.includes(s as T) ? (s as T) : undefined;
}
