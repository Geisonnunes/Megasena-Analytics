import type {
  Backtest, BacktestReport, BacktestStrategyInfo,
  ContestPage, CoocResponse, DelayResponse, DistributionResponse, EvolutionResponse,
  FrequencyResponse, Pool, PoolGames, StrategyInfo, SummaryResponse, SyncHealth,
} from "@/types/api";

/** URL base da API (lida no servidor; o navegador nunca fala direto com o backend). */
export function apiBase(): string {
  return (process.env.API_URL ?? "http://localhost:8000").replace(/\/$/, "");
}

export class ApiError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "ApiError";
  }
}

export type Query = Record<string, string | number | boolean | undefined | null>;

export function buildQuery(params: Query = {}): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export async function apiGet<T>(path: string, params?: Query): Promise<T> {
  const url = `${apiBase()}${path}${buildQuery(params)}`;
  let res: Response;
  try {
    res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(20_000) });
  } catch {
    throw new ApiError(
      `Não foi possível conectar à API em ${apiBase()}. Verifique se o backend está em execução.`,
      undefined,
    );
  }
  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      detail = readDetail(body.detail);
    } catch {
      /* corpo não-JSON */
    }
    throw new ApiError(detail || `A API respondeu ${res.status} em ${path}.`, res.status);
  }
  return (await res.json()) as T;
}

/** FastAPI devolve `detail` como texto (erros de negócio) ou lista (validação de campos). */
export function readDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const msg = String((d as { msg?: string }).msg ?? "").replace(/^Value error, /, "");
        const loc = ((d as { loc?: unknown[] }).loc ?? []).filter((x) => x !== "body").join(".");
        return loc ? `${loc}: ${msg}` : msg;
      })
      .filter(Boolean)
      .join("; ");
  }
  return "";
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, {
      method: "POST",
      cache: "no-store",
      headers: { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new ApiError(`Não foi possível conectar à API em ${apiBase()}. Verifique se o backend está em execução.`);
  }
  if (!res.ok) {
    let detail = "";
    try {
      detail = readDetail((await res.json()).detail);
    } catch {
      /* corpo não-JSON */
    }
    throw new ApiError(detail || `A API respondeu ${res.status} em ${path}.`, res.status);
  }
  return (await res.json()) as T;
}

export async function apiDelete(path: string): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, { method: "DELETE", cache: "no-store", signal: AbortSignal.timeout(20_000) });
  } catch {
    throw new ApiError(`Não foi possível conectar à API em ${apiBase()}. Verifique se o backend está em execução.`);
  }
  if (!res.ok) throw new ApiError(`A API respondeu ${res.status} em ${path}.`, res.status);
}

export type Scope = {
  window?: number;
  end_contest?: number;
};

export const api = {
  syncHealth: () => apiGet<SyncHealth>("/api/v1/contests/sync/health"),
  contests: (q: Query) => apiGet<ContestPage>("/api/v1/contests", q),
  frequency: (s: Scope = {}) => apiGet<FrequencyResponse>("/api/v1/statistics/frequency", s),
  delays: (s: Scope = {}) => apiGet<DelayResponse>("/api/v1/statistics/delays", s),
  distribution: (s: Scope = {}) => apiGet<DistributionResponse>("/api/v1/statistics/distribution", s),
  summary: (s: Scope = {}) => apiGet<SummaryResponse>("/api/v1/statistics/summary", s),
  evolution: (q: Query) => apiGet<EvolutionResponse>("/api/v1/statistics/evolution", q),
  pairs: (q: Query) => apiGet<CoocResponse>("/api/v1/statistics/pairs", q),
  triples: (q: Query) => apiGet<CoocResponse>("/api/v1/statistics/triples", q),
  pools: () => apiGet<Pool[]>("/api/v1/pools", { limit: 10 }),
  strategies: () => apiGet<StrategyInfo[]>("/api/v1/pools/strategies"),
  backtests: () => apiGet<Backtest[]>("/api/v1/backtests", { limit: 10 }),
  backtestStrategies: () => apiGet<BacktestStrategyInfo[]>("/api/v1/backtests/strategies"),
  backtest: (id: number) => apiGet<BacktestReport>(`/api/v1/backtests/${id}`),
  createBacktest: (body: unknown) => apiPost<Backtest>("/api/v1/backtests", body),
  deleteBacktest: (id: number) => apiDelete(`/api/v1/backtests/${id}`),
  poolGames: (id: number) => apiGet<PoolGames>(`/api/v1/pools/${id}/games`),
  createPool: (body: unknown) => apiPost<Pool>("/api/v1/pools", body),
  generatePool: (id: number, seed?: number) => apiPost<PoolGames>(`/api/v1/pools/${id}/generate`, seed === undefined ? {} : { seed }),
};
