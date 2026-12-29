// Contratos da API (espelham os schemas Pydantic do backend).
export interface PrizeTier {
  tier: number;
  winners: number;
  prize_amount: string;
}

export interface Contest {
  contest_number: number;
  draw_date: string;
  numbers: number[];
  accumulated: boolean;
  prize_tiers: PrizeTier[];
}

export interface ContestPage {
  total: number;
  limit: number;
  offset: number;
  items: Contest[];
}

export interface SyncRun {
  id: number;
  status: "running" | "success" | "partial" | "failed";
  started_at: string;
  finished_at: string | null;
  remote_latest: number | null;
  attempted: number;
  inserted: number;
  rejected: number;
  message: string | null;
}

export interface SyncHealth {
  last_run: SyncRun | null;
  total_contests: number;
  latest_contest: number | null;
  remote_latest: number | null;
  behind_remote: boolean;
  open_errors: number;
  open_warnings: number;
}

export interface StatsMeta {
  n_contests: number;
  first_contest: number;
  last_contest: number;
  first_date: string;
  last_date: string;
}

export interface Chi2Test {
  chi2: number;
  df: number;
  p_value: number;
  categories_after_pooling: number;
}

export interface FrequencyRow {
  number: number;
  occurrences: number;
  relative_frequency: number;
  percent_of_contests: number;
  expected_occurrences: number;
  z_score: number;
  ci_low: number;
  ci_high: number;
  ci_excludes_expected: boolean;
  last_occurrence_contest: number | null;
  last_occurrence_date: string | null;
  current_delay: number;
  never_seen: boolean;
  prob_absent_this_long_if_uniform: number;
}

export interface FrequencyResponse {
  meta: StatsMeta;
  ci_level: number;
  uniformity_test: Partial<Chi2Test> & { n_draws: number };
  items: FrequencyRow[];
  notes: string[];
}

export interface DelayRow {
  number: number;
  current_delay: number;
  last_occurrence_contest: number | null;
  last_occurrence_date: string | null;
  never_seen: boolean;
  prob_absent_this_long_if_uniform: number;
}

export interface DelayResponse {
  meta: StatsMeta;
  items: DelayRow[];
  notes: string[];
}

export interface ParityCategory {
  evens: number;
  odds: number;
  count: number;
  share: number | null;
  expected_share: number;
}

export interface RangeBand {
  band: string;
  occurrences: number;
  share_of_numbers: number | null;
  expected_share: number;
}

export interface SumDistribution {
  n: number;
  min?: number;
  max?: number;
  mean?: number;
  median?: number;
  std?: number | null;
  theoretical_uniform: { mean: number; std: number };
  histogram?: { from: number; to: number; count: number }[];
}

export interface RepetitionCategory {
  repeated: number;
  count: number;
  share: number;
  expected_share: number;
}

export interface Repetitions {
  pairs_of_consecutive_contests: number;
  mean_repeated?: number;
  expected_mean_repeated?: number;
  share_with_at_least_one_repeat?: number;
  expected_share_with_at_least_one_repeat?: number;
  categories?: RepetitionCategory[];
  chi2_test?: Chi2Test | null;
}

export interface DistributionResponse {
  meta: StatsMeta;
  parity: { categories: ParityCategory[]; chi2_test: Chi2Test | null };
  ranges: { bands: RangeBand[]; chi2_test: Chi2Test | null };
  sum: SumDistribution;
  repetitions: Repetitions;
  notes: string[];
}

export interface CoocRow {
  numbers: number[];
  occurrences: number;
  relative_frequency: number | null;
  expected_occurrences: number;
  observed_over_expected: number | null;
  p_value: number;
  p_adjusted_bh: number;
  p_adjusted_bonferroni: number;
}

export interface MultipleTesting {
  n_tests: number;
  alpha: number;
  significant_raw: number;
  max_expected_false_positives_raw: number;
  significant_bh: number;
  significant_bonferroni: number;
  note: string;
}

export interface CoocResponse {
  meta: StatsMeta;
  total_combinations: number;
  returned: number;
  multiple_testing: MultipleTesting;
  items: CoocRow[];
  temporal: {
    numbers: number[];
    total_occurrences: number;
    last_occurrence_contest: number | null;
    by_year: { year: number; contests: number; occurrences: number }[];
  } | null;
  notes: string[];
}

export interface WindowComparison {
  n_recent: number;
  n_prior: number;
  global_chi2: number;
  global_df: number;
  global_p_value: number;
  per_number_significant_after_bh: number[];
  min_adjusted_p_value: number;
}

export interface SummaryResponse {
  meta: StatsMeta;
  notes: string[];
  uniformity_test: Partial<Chi2Test> & { n_draws: number };
  ci_excludes_expected_count: number;
  ci_excludes_expected_expected_by_chance: number;
  windows: Record<string, { n_contests: number; uniformity_test: Partial<Chi2Test> }>;
  window_comparisons: Record<string, WindowComparison>;
  pairs_multiple_testing: MultipleTesting;
  triples_multiple_testing: MultipleTesting;
}

export interface EvolutionResponse {
  meta: StatsMeta;
  number: number | null;
  cumulative_frequency:
    | { contest: number; n_contests: number; relative_frequency: number; ci_low: number; ci_high: number; expected: number }[]
    | null;
  rolling_sum: {
    window: number;
    theoretical_mean: number;
    standard_error: number | null;
    points: { contest: number; mean_sum: number }[];
  };
  notes: string[];
}

// ---- Bolões (Fase 4) ----
export type StrategyKey = "random" | "balanced" | "diversified" | "coverage" | "hybrid";

export interface PoolStrategy {
  strategy: StrategyKey;
  n_games: number;
  seed: number;
  algorithm: "random" | "greedy" | "greedy_local";
  profiles: { evens: number; weight: number }[];
  weights: { max_overlap: number; mean_overlap: number; coverage: number; balance: number; pair_coverage: number; sq_overlap: number };
  min_bands: number;
  local_iterations: number;
}

export interface StrategyInfo {
  key: StrategyKey;
  label: string;
  objective: string;
  algorithm: string;
  profiles: { evens: number; weight: number }[];
  weights: PoolStrategy["weights"];
  min_bands: number;
}

export interface Pool {
  id: number;
  name: string;
  status: "draft" | "generated";
  total_budget: string;
  ticket_price: string;
  participant_count: number;
  participants: { name: string; contribution: string; share_percentage: string }[];
  planned_games: number;
  games_count: number;
  total_cost: string;
  balance: string;
  strategy: PoolStrategy;
  created_at: string;
}

export interface PoolGame {
  game_number: number;
  numbers: number[];
  evens: number;
  odds: number;
  sum: number;
  cost: string;
}

export interface PoolReport {
  n_games: number;
  usage: number[];
  coverage: number;
  mean_overlap: number;
  max_overlap: number;
  min_hamming: number;
  mean_hamming: number;
  overlap_histogram: Record<string, number>;
  top_overlaps: { game_a: number; game_b: number; shared: number }[];
  band_usage: number[];
  bands_per_game: Record<string, number>;
  pairs_covered: number;
  pairs_total: number;
  pairs_max_possible: number;
  trios_covered: number;
  trios_total: number;
  trios_max_possible: number;
  sixes_covered: number;
  sixes_total: number;
  parity_profiles: Record<string, number>;
  usage_min: number;
  usage_max: number;
  usage_cv: number;
}

export interface PoolGames {
  pool: Pool;
  games: PoolGame[];
  report: PoolReport | null;
  notes: string[];
}

// ---- Backtesting (Fase 5) ----
export type BacktestStrategyKey = StrategyKey | "frequent" | "delayed";

export interface BacktestStrategyInfo {
  key: BacktestStrategyKey;
  label: string;
  objective: string;
  uses_history: boolean;
}

export interface Backtest {
  id: number;
  name: string;
  status: "running" | "done" | "failed";
  progress: number;
  message: string | null;
  parameters: {
    strategies: BacktestStrategyKey[];
    n_games: number;
    ticket_price: string;
    seeds: number;
    reference_sims: number;
    base_seed: number;
    start_contest: number;
    end_contest: number;
  };
  created_at: string;
}

export interface Comparison {
  strategy: number;
  reference: number;
  diff: number;
  ci_low: number;
  ci_high: number;
  p_value: number | null;
  p_adjusted_bh?: number;
  p_adjusted_bonferroni?: number;
  /** Menor diferença detectável com poder de 80%. */
  mde: number;
}

export interface Spread {
  mean: number;
  sd: number;
  min: number;
  max: number;
}

export interface EvolutionPoint {
  contest: number;
  n_contests: number;
  diff: number;
  band: number;
}

export interface BacktestStrategyResult {
  key: BacktestStrategyKey;
  label: string;
  uses_history: boolean;
  deviation_detected: boolean;
  comparisons: { mean_hits: Comparison; quadra_rate: Comparison; best_hit: Comparison };
  across_seeds: Record<
    "mean_hits" | "quadra_rate" | "best_hit" | "sd_total_hits" | "quadras" | "quinas" | "senas" | "contests_with_prize" | "prize_cents" | "unpriced_hits",
    Spread
  >;
  hit_distribution: { hits: number; games: number; share: number; expected_share: number }[];
  evolution: EvolutionPoint[];
}

export interface BacktestResult {
  data: { n_contests: number; first_contest: number; last_contest: number; first_date: string; last_date: string; sha256: string };
  theory: { mean_hits: number; quadra_rate: number };
  reference: {
    sims: number;
    across_sims: Record<"mean_hits" | "quadra_rate" | "best_hit" | "sd_total_hits" | "prize_cents", Spread>;
  };
  strategies: BacktestStrategyResult[];
  n_tests: number;
  quadra_testable: boolean;
  games_sha256: string;
  costs: { per_contest: string; total: string };
}

export interface BacktestReport extends Backtest {
  result: BacktestResult | null;
  conclusion: string | null;
  notes: string[];
}
