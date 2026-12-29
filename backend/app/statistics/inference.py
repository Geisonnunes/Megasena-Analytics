"""Ferramentas de inferência: intervalos, qui-quadrado, múltiplas comparações, janelas."""
import numpy as np
from scipy import stats

from app.statistics.dataset import N_NUMBERS, PICKS

# Fator de população finita: as 6 dezenas de um sorteio saem SEM reposição, o que reduz a variância das
# contagens agregadas (dezenas, faixas) em (60-6)/(60-1) em relação ao modelo multinomial. Sem essa correção
# o qui-quadrado clássico fica conservador (rejeita muito menos que o nível nominal).
FPC = (N_NUMBERS - PICKS) / (N_NUMBERS - 1)


def wilson_interval(k, n: int, level: float = 0.95):
    """Intervalo de Wilson para proporção. Vetorizado em k."""
    k = np.asarray(k, float)
    if n <= 0:
        return np.full_like(k, np.nan), np.full_like(k, np.nan)
    z = stats.norm.ppf(0.5 + level / 2)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    lo, hi = np.clip(centre - half, 0, 1), np.clip(centre + half, 0, 1)
    return np.where(k == 0, 0.0, lo), np.where(k == n, 1.0, hi)


def chi2_gof(observed, probs, min_expected: float = 5.0, variance_factor: float = 1.0) -> dict | None:
    """Qui-quadrado de aderência. Categorias adjacentes são agrupadas até esperado >= min_expected.

    `variance_factor` (<1 para contagens agregadas de sorteios sem reposição) divide a estatística.
    """
    obs = np.asarray(observed, float)
    probs = np.asarray(probs, float)
    if not np.isclose(probs.sum(), 1.0):
        raise ValueError("probabilidades devem somar 1")
    exp = obs.sum() * probs
    o_pool: list[float] = []
    e_pool: list[float] = []
    co = ce = 0.0
    for o, e in zip(obs, exp):
        co, ce = co + o, ce + e
        if ce >= min_expected:
            o_pool.append(co), e_pool.append(ce)
            co = ce = 0.0
    if ce > 0:
        if e_pool:
            o_pool[-1] += co
            e_pool[-1] += ce
        else:
            o_pool.append(co), e_pool.append(ce)
    df = len(o_pool) - 1
    if df < 1:
        return None
    o_a, e_a = np.array(o_pool), np.array(e_pool)
    chi2 = float(((o_a - e_a) ** 2 / e_a).sum()) / variance_factor
    return {"chi2": chi2, "df": df, "p_value": float(stats.chi2.sf(chi2, df)), "categories_after_pooling": len(o_pool)}


def benjamini_hochberg(p) -> np.ndarray:
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    adj = np.minimum(np.minimum.accumulate(ranked[::-1])[::-1], 1.0)
    out = np.empty(n)
    out[order] = adj
    return out


def bonferroni(p) -> np.ndarray:
    p = np.asarray(p, float)
    return np.minimum(p * len(p), 1.0)


def binom_two_sided_p(k, n: int, p0: float) -> np.ndarray:
    """p-valor bilateral (2 × menor cauda, limitado a 1) de Binomial(n, p0). Aproximação conservadora usual."""
    k = np.asarray(k)
    lower = stats.binom.cdf(k, n, p0)
    upper = stats.binom.sf(k - 1, n, p0)
    return np.minimum(1.0, 2 * np.minimum(lower, upper))


def uniformity_test(counts, n_draws: int, mc_sims: int = 0, seed: int = 0) -> dict:
    """Aderência das 60 dezenas à distribuição uniforme.

    Qui-quadrado (df=59) com correção de população finita (54/59) para sorteios sem reposição. Opcionalmente,
    p-valor Monte Carlo com a mesma estatística sob sorteios simulados (valida a aproximação).
    """
    counts = np.asarray(counts)
    res = chi2_gof(counts, np.full(N_NUMBERS, 1 / N_NUMBERS), variance_factor=FPC) or {}
    res["n_draws"] = n_draws
    if mc_sims > 0 and n_draws > 0:
        rng = np.random.default_rng(seed)
        exp = 6 * n_draws / N_NUMBERS
        stat_obs = ((counts - exp) ** 2 / exp).sum()
        ge = 0
        for _ in range(mc_sims):
            picks = rng.random((n_draws, N_NUMBERS)).argpartition(6, axis=1)[:, :6]
            sim = np.bincount(picks.ravel(), minlength=N_NUMBERS)
            ge += ((sim - exp) ** 2 / exp).sum() >= stat_obs
        res["monte_carlo"] = {"sims": mc_sims, "seed": seed, "p_value": (ge + 1) / (mc_sims + 1)}
    return res


def compare_windows(recent_counts, n_recent: int, prior_counts, n_prior: int, alpha: float = 0.05) -> dict | None:
    """Compara a distribuição das dezenas entre duas janelas disjuntas.

    Global: qui-quadrado de homogeneidade (2×60). Por dezena: z de duas proporções (ocorrências/concursos)
    com correção de Benjamini-Hochberg sobre as 60 comparações.
    """
    a, b = np.asarray(recent_counts, float), np.asarray(prior_counts, float)
    if n_recent < 1 or n_prior < 1:
        return None
    keep = (a + b) > 0
    chi2, _, df, _ = stats.chi2_contingency(np.vstack([a[keep], b[keep]]), correction=False)
    chi2 = chi2 / FPC  # contagens por dezena de sorteios sem reposição têm variância agregada reduzida
    p = stats.chi2.sf(chi2, df)
    p1, p2 = a / n_recent, b / n_prior
    pooled = (a + b) / (n_recent + n_prior)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n_recent + 1 / n_prior))
    z = np.divide(p1 - p2, se, out=np.zeros(N_NUMBERS), where=se > 0)
    pv = 2 * stats.norm.sf(np.abs(z))
    adj = benjamini_hochberg(pv)
    return {
        "n_recent": n_recent, "n_prior": n_prior,
        "global_chi2": float(chi2), "global_df": int(df), "global_p_value": float(p),
        "per_number_significant_after_bh": [int(i + 1) for i in np.where(adj < alpha)[0]],
        "min_adjusted_p_value": float(adj.min()),
        "per_number": [
            {"number": i + 1, "recent_rate": float(p1[i]), "prior_rate": float(p2[i]),
             "p_value": float(pv[i]), "p_adjusted_bh": float(adj[i])}
            for i in range(N_NUMBERS)
        ],
    }
