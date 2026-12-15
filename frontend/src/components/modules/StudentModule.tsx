"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Plus, Trash2 } from "lucide-react";
import { api, Block, CdfCurve, pct, Prediction, Program, SCENARIO_TEXT, TIER_STYLE } from "@/lib/api";
import { Card, ErrorBox, inputClass, Loading, Note, ProgramPicker, Stat } from "@/components/ui";

function useDebounced<T>(value: T, delay = 250) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

export function StudentModule() {
  const [program, setProgram] = useState<Program | null>(null);
  const [block, setBlock] = useState<Block | "">("");
  const [score, setScore] = useState(24);
  const [result, setResult] = useState<Prediction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resultKey, setResultKey] = useState<string | null>(null);
  const [curve, setCurve] = useState<CdfCurve | null>(null);
  const [wishlist, setWishlist] = useState<Prediction[]>([]);
  const debouncedScore = useDebounced(score);

  const selectProgram = (p: Program | null) => { setProgram(p); setBlock(p?.blocks[0] ?? ""); setResult(null); };
  const requestKey = program && block ? `${program.school_id}|${program.score_code}|${block}|${debouncedScore}` : null;
  const loading = requestKey !== null && requestKey !== resultKey;

  useEffect(() => {
    if (!program || !block || !requestKey) return;
    api.predict({ school_id: program.school_id, score_code: program.score_code, block, total_score: debouncedScore })
      .then((r) => { setResult(r); setError(null); })
      .catch((e) => { setResult(null); setError(e.message); })
      .finally(() => setResultKey(requestKey));
  }, [program, block, debouncedScore, requestKey]);

  const cdfYear = result?.student_rank.cdf_year;
  useEffect(() => {
    if (!block || !cdfYear) return;
    api.cdf(cdfYear, block).then(setCurve).catch(() => setCurve(null));
  }, [block, cdfYear]);

  const tierCounts = useMemo(() => {
    const counts = { safe: 0, competitive: 0, risky: 0 };
    wishlist.forEach((w) => { counts[w.tier.code] += 1; });
    return counts;
  }, [wishlist]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
      <div className="lg:col-span-3 space-y-5">
        <Card title="Ước lượng xác suất trúng tuyển"
          subtitle="Điểm được quy đổi thành phân vị r trên phổ điểm; Modeler dự báo phân phối của phân vị điểm chuẩn cutoff_rank; xác suất P = P(cutoff_rank ≥ r).">
          <ProgramPicker value={program} onChange={selectProgram} />
          {program && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="space-y-1">
                <span className="text-[12px] text-[#86868b]">Tổ hợp xét tuyển của chương trình</span>
                <select className={inputClass} value={block} onChange={(e) => setBlock(e.target.value as Block)}>
                  {program.blocks.map((b) => <option key={b} value={b}>{b}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[12px] text-[#86868b]">Tổng điểm 3 môn: <b className="tnum">{score.toFixed(2)}</b></span>
                <input type="range" min={0} max={30} step={0.05} value={score} className="w-full apple-range"
                  onChange={(e) => setScore(Number(e.target.value))} />
              </label>
            </div>
          )}
          {error && <ErrorBox message={error} />}
          {loading && !result && !error && <Loading />}
          {result && <PredictionView result={result} onAdd={() => setWishlist((items) =>
            items.some((i) => i.school_id === result.school_id && i.score_code === result.score_code && i.block === result.block)
              ? items : [...items, result])} />}
        </Card>
        {curve && result && (
          <Card title={`Phổ điểm ${curve.block} năm ${curve.year}`}
            subtitle={`rank_ge(s) = tỷ lệ trong ${curve.total_candidates.toLocaleString("vi-VN")} thí sinh đạt ít nhất s điểm`}>
            <div className="h-56">
              <ResponsiveContainer>
                <AreaChart data={curve.points} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="score" type="number" domain={[0, 30]} tickCount={7} fontSize={11} />
                  <YAxis tickFormatter={(v) => pct(v, 0)} fontSize={11} width={44} />
                  <Tooltip formatter={(v) => pct(Number(v), 2)} labelFormatter={(s) => `${s} điểm`} />
                  <Area dataKey="rank_ge" stroke="#0071e3" fill="#0071e3" fillOpacity={0.12} />
                  <ReferenceLine x={score} stroke="#ff3b30" label={{ value: "Bạn", fontSize: 11, fill: "#ff3b30" }} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>
        )}
      </div>

      <div className="lg:col-span-2 space-y-5">
        <Card title="Danh sách nguyện vọng" subtitle="Phân tầng chỉ dựa trên P: An toàn ≥ 91%, Cạnh tranh 31–91%, Rủi ro < 31% (ngưỡng theo tỷ lệ đỗ thực tế các năm trước).">
          {!wishlist.length && <p className="text-[13px] text-[#86868b]">Chưa có nguyện vọng. Thêm từ kết quả dự báo.</p>}
          {wishlist.map((w, index) => (
            <div key={`${w.school_id}-${w.score_code}-${w.block}`} className="apple-list-row flex items-center justify-between gap-3">
              <div className="min-w-0">
                <p className="text-[13px] font-medium truncate">{index + 1}. {w.program_name}</p>
                <p className="text-[11px] text-[#86868b] truncate">{w.school_name} · {w.block}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className={`apple-pill-tag border ${TIER_STYLE[w.tier.code].badge}`}>{pct(w.probability)}</span>
                <button aria-label="Xóa" onClick={() => setWishlist((items) => items.filter((_, i) => i !== index))}>
                  <Trash2 className="w-4 h-4 text-[#86868b]" />
                </button>
              </div>
            </div>
          ))}
          {wishlist.length > 0 && (
            <div className="grid grid-cols-3 gap-2">
              <Stat label="An toàn" value={String(tierCounts.safe)} tone={TIER_STYLE.safe.color} />
              <Stat label="Cạnh tranh" value={String(tierCounts.competitive)} tone={TIER_STYLE.competitive.color} />
              <Stat label="Rủi ro" value={String(tierCounts.risky)} tone={TIER_STYLE.risky.color} />
            </div>
          )}
          {wishlist.length > 0 && tierCounts.safe === 0 && (
            <Note>Chưa có nguyện vọng nào ở tầng An toàn. Nếu mọi nguyện vọng đều trượt, thí sinh không trúng tuyển nguyện vọng nào.</Note>
          )}
          {wishlist.length > 1 && (
            <p className="text-[12px] text-[#86868b]">
              Nếu coi các nguyện vọng độc lập, xác suất trượt tất cả ≈{" "}
              <b className="tnum">{pct(wishlist.reduce((acc, w) => acc * (1 - w.probability), 1), 2)}</b>.
              Trên thực tế các nguyện vọng tương quan dương nên con số thật thường cao hơn.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}

function PredictionView({ result, onAdd }: { result: Prediction; onAdd: () => void }) {
  const style = TIER_STYLE[result.tier.code];
  const [lo, hi] = result.cutoff_percentile_forecast.interval_80;
  const points = result.cutoff_score_forecast;
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <Stat label="Xác suất" value={pct(result.probability)} tone={style.color} hint={result.tier.label} />
        <Stat label="Phân vị của bạn" value={`Top ${pct(result.student_rank.rank_ge, 2)}`}
          hint={result.student_rank.cdf_year ? `Phổ điểm ${result.student_rank.cdf_year}` : "Do bạn nhập"} />
        <Stat label="Trung vị cutoff_rank dự báo" value={`Top ${pct(result.cutoff_percentile_forecast.median, 2)}`}
          hint={`dự báo điểm μ = ${pct(result.cutoff_percentile_forecast.mu, 2)}`} />
        <Stat label="Khoảng 80%" value={`${pct(lo, 1)}–${pct(hi, 1)}`} hint="đã hiệu chỉnh conformal" />
      </div>
      <CutoffForecastView result={result} />
      <p className="text-[13px] text-[#6e6e73] dark:text-[#a1a1a6]">{SCENARIO_TEXT[result.scenario]}</p>
      {result.flags.rank_from_proxy_cdf && (
        <Note>Năm {result.year} chưa có phổ điểm trong dữ liệu. Phân vị của bạn được tính trên phổ điểm {result.student_rank.cdf_year};
          giả định này chỉ hợp lý khi độ khó và quần thể thí sinh không đổi.</Note>
      )}
      {points.from_proxy_cdf && (
        <Note>Điểm chuẩn dự báo được quy từ phân vị ra điểm trên phổ điểm {points.cdf_year} của tổ hợp {result.block}. Nếu đề năm {result.year} dễ hơn,
          điểm chuẩn thật sẽ cao hơn con số này (và ngược lại).</Note>
      )}
      <div className="flex items-center justify-between text-[11px] text-[#86868b]">
        <span>Bộ dự báo: {result.predictor} · phân phối {result.cutoff_percentile_forecast.distribution.space === "logit" ? "logit-normal" : "chuẩn"} · {result.model_version}</span>
        <button className="apple-btn-secondary flex items-center gap-1" onClick={onAdd}><Plus className="w-3.5 h-3.5" /> Thêm nguyện vọng</button>
      </div>
    </div>
  );
}

export function CutoffForecastView({ result }: { result: Prediction }) {
  const points = result.cutoff_score_forecast;
  const [low, high] = points.interval_80;
  const predicted = new Map(result.prediction_history.map((p) => [p.year, p]));
  const hits = result.prediction_history.filter((p) => p.inside_interval).length;
  return (
    <div className="space-y-2">
      <p className="text-[12px] text-[#86868b]">
        Điểm chuẩn dự báo năm {result.year} ({result.block}): trung vị <b className="tnum">{points.median.toFixed(2)}</b> điểm,
        khoảng 80% <b className="tnum">{low.toFixed(2)}–{high.toFixed(2)}</b> điểm (quy trên phổ điểm {points.cdf_year}).
      </p>
      <table className="w-full text-[12px] tnum">
        <thead>
          <tr className="text-left text-[#86868b]">
            <th className="font-normal">Năm</th><th className="font-normal">Điểm chuẩn (TB các dòng)</th>
            <th className="font-normal">Phân vị cutoff_rank</th>
            <th className="font-normal">Mô hình đã dự báo ({result.block})</th><th className="font-normal">Tổ hợp</th>
          </tr>
        </thead>
        <tbody>
          {result.cutoff_history.map((h) => {
            const p = predicted.get(h.year);
            return (
              <tr key={h.year}>
                <td>{h.year}</td><td>{h.cutoff_mean.toFixed(2)}{h.cutoff_rows > 1 ? ` (${h.cutoff_rows} dòng)` : ""}</td>
                <td>Top {pct(h.cutoff_rank, 2)}</td>
                <td>{p ? <>{p.predicted_score !== null ? `${p.predicted_score.toFixed(2)} · ` : ""}Top {pct(p.predicted_rank, 2)}
                  {" "}<span className={p.inside_interval ? "text-emerald-600" : "text-rose-500"}>{p.inside_interval ? "✓ trong khoảng 80%" : "✗ ngoài khoảng 80%"}</span>
                  {p.holdout ? "" : " (năm phát triển)"}</> : <span className="text-[#86868b]">—</span>}</td>
                <td>{h.blocks.join(", ")}</td>
              </tr>
            );
          })}
          <tr className="font-medium">
            <td>{result.year}</td><td>{points.median.toFixed(2)} (dự báo)</td>
            <td>Top {pct(result.cutoff_percentile_forecast.median, 2)} (dự báo)</td><td></td><td>{result.block}</td>
          </tr>
        </tbody>
      </table>
      {result.prediction_history.length > 0 && (
        <p className="text-[11px] text-[#86868b]">
          Cột "Mô hình đã dự báo": dự báo của mô hình cho từng năm trước, khi mô hình chỉ học từ các năm trước năm đó (điểm quy trên
          phổ điểm cùng năm). Điểm chuẩn thật rơi vào khoảng 80% ở {hits}/{result.prediction_history.length} năm.
        </p>
      )}
    </div>
  );
}
