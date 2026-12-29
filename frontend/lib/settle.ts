export type Settled<T> = { ok: true; data: T } | { ok: false; error: unknown };

/** Resolve uma promise sem lançar: permite que cada seção da página falhe isoladamente. */
export async function settle<T>(p: Promise<T>): Promise<Settled<T>> {
  try {
    return { ok: true, data: await p };
  } catch (error) {
    return { ok: false, error };
  }
}
