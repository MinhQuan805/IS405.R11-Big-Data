// Client cho API admission_core (/api/v1). Không có dữ liệu dự phòng: lỗi API được hiển thị nguyên trạng.

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(`Không kết nối được API tại ${API_BASE}. Hãy chạy: python -m admission_core serve`, 0);
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(body.error ?? `HTTP ${response.status}`, response.status);
  return body as T;
}

export type Block = "A00" | "A01" | "A02" | "B00" | "C00" | "C01" | "D01" | "D07";
export const BLOCKS: Block[] = ["A00", "A01", "A02", "B00", "C00", "C01", "D01", "D07"];

export interface School { school_id: string; school_name: string; programs: number }

export interface Program {
  school_id: string; school_name: string; score_code: string; program_name: string; score_year: number;
  major_name: string | null; major_group_name: string | null; blocks: Block[];
  mu: number; lo: number; hi: number;
  cutoff_rank?: number; cutoff_mean?: number | null;
}

export interface PredictRequest {
  school_id: string; score_code: string; block: Block;
  total_score?: number; rank?: number; mode?: "forecast" | "backtest"; year?: number; cdf_year?: number;
}

export interface Prediction {
  mode: "forecast" | "backtest"; year: number; school_id: string; school_name: string; score_code: string;
  program_name: string; block: Block;
  student_rank: { rank_ge: number; cdf_year: number | null; basis: string };
  cutoff_percentile_forecast: { mu: number; median: number; interval_80: [number, number];
    distribution: { space: "raw" | "logit"; mu: number; sigma: number } };
  cutoff_score_forecast: { cdf_year: number; from_proxy_cdf: boolean; median: number; interval_80: [number, number] };
  cutoff_history: CutoffHistory[];
  prediction_history: PredictionHistory[];
  probability: number; tier: { code: "safe" | "competitive" | "risky"; label: string };
  scenario: "passes_even_competitive" | "within_interval" | "fails_even_relaxed";
  flags: { offering_carried_forward: boolean; rank_from_proxy_cdf: boolean };
  predictor: string; model_version: string; latency_ms: number;
  actual?: { cutoff_rank: number; cutoff_mean: number | null; admitted_proxy: boolean };
}

export interface CutoffHistory { year: number; cutoff_mean: number; cutoff_rank: number; cutoff_rows: number; blocks: Block[] }

/** Dự báo ngoài mẫu của mô hình cho một năm trước (mô hình chỉ học từ các năm trước năm đó), kèm kết quả thật. */
export interface PredictionHistory {
  year: number; holdout: boolean; predicted_rank: number; interval_80: [number, number];
  predicted_score: number | null; interval_80_score: [number, number] | null;
  actual_rank: number; actual_cutoff_mean: number | null; inside_interval: boolean;
}

export interface CdfCurve { year: number; block: Block; total_candidates: number; points: { score: number; rank_ge: number }[] }

export interface TrendSeries {
  keyword_type: string; keyword: string; window_months: [number, number];
  years: { year: number; window_sum: number; previous_sum: number | null; yoy: number | null }[];
}

export interface PointMetrics { n: number; rmse: number; mae: number; r2: number; spearman: number }
export interface Block_ { model: PointMetrics; baseline: PointMetrics; rmse_gain: number; interval?: Record<string, number> }
export interface Evaluation {
  evaluation: {
    created_at: string;
    protocol: { development_years: number[]; holdout_years: number[]; backtest_years?: number[]; interval_level: number; bootstrap: string };
    predictor: string;
    features: string[];
    feature_selection: { groups: string[][]; steps: { added: string | null; rmse?: number; best?: string;
      ci_low?: number;
      candidates?: Record<string, { gain: number; ci_low: number; ci_high: number }> }[] };
    distribution: { chosen: string; space: string; sigma_method: string;
      development: Record<string, { brier: number; log_loss: number; ece: number }> };
    development: Block_ & { by_year: Record<string, Block_>; interval_by_year: Record<string, Record<string, number>> };
    holdout: {
      lightgbm: Block_ & { by_year: Record<string, Block_>; interval_by_year: Record<string, Record<string, number>> };
      baseline_interval: { coverage_calibrated: number; width_calibrated: number };
      rmse_gain_bootstrap: { gain: number; ci_low: number; ci_high: number; reps: number; clusters: number; years: number };
      probability: Record<string, { brier: number; log_loss: number; ece: number;
        reliability: { mean_predicted: number; observed_rate: number; count: number }[] }>;
    };
    release?: { version: string };
  };
  data_audit: {
    cutoff_rows_valid: number; scope_reason: Record<string, number>;
    labelled_program_years: number; program_years_major_unknown: number; score_distribution_knots: number;
    exam_block_pairs_by_year: Record<string, number>; gold_by_year: Record<string, { rows: number; labelled: number }>;
  } | null;
}

export interface ModelInfo {
  version: string; predictor: string; forecast_year: number; features: string[]; cdf_years: number[];
  conformal_q: number; interval_level: number; distribution: { space: string; sigma_method: string }; trends_window_months: [number, number];
  holdout_summary: { years: number[]; backtest_years?: number[]; lightgbm: PointMetrics; baseline: PointMetrics;
    rmse_gain_bootstrap: { gain: number; ci_low: number; ci_high: number } };
}

export const api = {
  health: () => request<{ ready: boolean; error: string | null }>("/health"),
  model: () => request<ModelInfo>("/model"),
  evaluation: () => request<Evaluation>("/evaluation"),
  schools: () => request<School[]>("/schools"),
  programs: (params: { school_id?: string; q?: string; mode?: string; year?: number; limit?: number }) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && query.set(k, String(v)));
    return request<Program[]>(`/programs?${query}`);
  },
  cdf: (year: number, block: Block) => request<CdfCurve>(`/cdf?year=${year}&block=${block}`),
  trendKeywords: (type: string) => request<string[]>(`/trends/keywords?type=${type}`),
  trends: (type: string, keyword: string) =>
    request<TrendSeries>(`/trends?type=${type}&keyword=${encodeURIComponent(keyword)}`),
  predict: (body: PredictRequest) => request<Prediction>("/predict", { method: "POST", body: JSON.stringify(body) }),
  predictBatch: (items: PredictRequest[]) =>
    request<{ results: ({ ok: true; result: Prediction } | { ok: false; error: string })[] }>(
      "/predict/batch", { method: "POST", body: JSON.stringify({ items }) }),
};

export const pct = (value: number, digits = 1) => `${(value * 100).toFixed(digits)}%`;

export const TIER_STYLE: Record<string, { color: string; badge: string }> = {
  safe: { color: "#34c759", badge: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20" },
  competitive: { color: "#ff9500", badge: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20" },
  risky: { color: "#ff3b30", badge: "bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20" },
};

export const SCENARIO_TEXT: Record<Prediction["scenario"], string> = {
  passes_even_competitive: "Phân vị của bạn tốt hơn cả kịch bản cạnh tranh nhất (cận dưới khoảng 80%).",
  within_interval: "Phân vị của bạn nằm trong khoảng 80% của phân vị điểm chuẩn dự báo.",
  fails_even_relaxed: "Phân vị của bạn kém hơn cả kịch bản hạ nhiệt (cận trên khoảng 80%).",
};
