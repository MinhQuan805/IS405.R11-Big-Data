"use client";

import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { api, Block, Evaluation, pct, Prediction, Program } from "@/lib/api";
import { Card, ErrorBox, inputClass, Loading, Note, ProgramPicker, Stat } from "@/components/ui";
import { CutoffForecastView } from "@/components/modules/StudentModule";

const f4 = (v: number) => v.toFixed(4);

export function MLOpsModule() {
  const [data, setData] = useState<Evaluation | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.evaluation().then(setData).catch((e) => setError(e.message)); }, []);
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;
  const ev = data.evaluation;
  const hold = ev.holdout.lightgbm;
  // Bộ dự báo là kết quả của chuỗi quyết định (D21, D23): LightGBM, hoặc mốc lag-1 khi không đặc trưng nào được nhận.
  const model = ev.predictor === "lag1" ? "mốc lag-1" : "LightGBM";
  const gain = ev.holdout.rmse_gain_bootstrap;
  const yearRows = [...Object.entries(ev.development.by_year), ...Object.entries(hold.by_year)].map(([year, v]) => ({
    year, lightgbm: v.model.rmse, baseline: v.baseline.rmse,
    coverage: (ev.development.interval_by_year[year] ?? hold.interval_by_year[year])?.coverage_calibrated,
    holdout: ev.protocol.holdout_years.includes(Number(year)),
  }));
  const reliability = ev.holdout.probability.lightgbm?.reliability ?? [];

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label={`RMSE holdout (${model})`} value={f4(hold.model.rmse)} hint={`R² ${hold.model.r2.toFixed(3)} · ρ ${hold.model.spearman.toFixed(3)}`} />
        <Stat label="RMSE holdout (mốc lag-1)" value={f4(hold.baseline.rmse)} hint={`R² ${hold.baseline.r2.toFixed(3)}`} />
        <Stat label="Chênh lệch RMSE (CI 95%)" value={`${gain.gain >= 0 ? "+" : ""}${f4(gain.gain)}`}
          hint={`[${f4(gain.ci_low)}, ${f4(gain.ci_high)}] · ${gain.clusters} trường × ${gain.years} năm`}
          tone={gain.ci_low > 0 ? "#34c759" : "#ff9500"} />
        <Stat label="Bộ dự báo đang phục vụ" value={ev.release ? model : "không có"} hint={ev.release?.version ?? "chưa phát hành"} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Đánh giá holdout" subtitle={`Đánh giá một lần trên holdout ${ev.protocol.holdout_years.join(", ")}; chọn đặc trưng và siêu tham số chỉ trên ${ev.protocol.development_years.join(", ")}.`}>
          <Note>Bản phát hành là kết quả của chuỗi quyết định trên năm phát triển, không xem holdout. Các số ở đây chỉ để báo cáo; mỗi dự báo đi kèm lịch sử
            điểm chuẩn và lịch sử dự báo ngoài mẫu để người dùng tự đánh giá.</Note>
          <p className="text-[12px] text-[#86868b]">Log loss xác suất: {Object.entries(ev.holdout.probability).map(([k, v]) => `${k} ${v.log_loss.toFixed(4)}`).join(" · ")}.</p>
          <p className="text-[12px] text-[#86868b]">Phân phối của cutoff_rank chọn trên năm phát triển theo log loss: <b>{ev.distribution.chosen}</b>
            {" "}({Object.entries(ev.distribution.development).map(([k, v]) => `${k} ${v.log_loss.toFixed(4)}`).join(" · ")}).</p>
          <p className="text-[12px] text-[#86868b]">Độ bao phủ holdout: {model} {pct(hold.interval?.coverage_calibrated ?? NaN)} ·
            mốc lag-1 {pct(ev.holdout.baseline_interval.coverage_calibrated)} (mục tiêu {pct(ev.protocol.interval_level, 0)}).</p>
        </Card>
        <Card title="RMSE ngoài mẫu theo năm" subtitle="Mỗi năm được dự báo bằng mô hình chỉ học từ các năm trước.">
          <div className="h-56">
            <ResponsiveContainer>
              <LineChart data={yearRows}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="year" fontSize={11} />
                <YAxis domain={["auto", "auto"]} fontSize={11} width={44} />
                <Tooltip formatter={(v) => Number(v).toFixed(4)} />
                <Legend />
                <Line dataKey="lightgbm" stroke="#af52de" name={model} />
                <Line dataKey="baseline" stroke="#86868b" strokeDasharray="4 4" name="Mốc lag-1" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Bước 1: chọn đặc trưng tiến dần từ mốc lag-1" subtitle="Nhận ứng viên khi cận dưới CI 95% (bootstrap theo trường) của mức giảm RMSE so với trạng thái hiện tại > 0 (đặc tả D21).">
          <ol className="space-y-1.5 text-[13px]">
            {ev.feature_selection.steps.map((s, i) => (
              <li key={i}>{s.added ? <>+ <b>{s.added}</b> → RMSE {s.rmse?.toFixed(4)}</> : <span className="text-[#86868b]">Dừng: ứng viên tốt nhất {s.best} có cận dưới CI {s.ci_low?.toFixed(4)}, không được nhận</span>}</li>
            ))}
          </ol>
          <p className="text-[12px] text-[#86868b]">Đặc trưng cuối: {ev.features.join(", ")}</p>
        </Card>
        <Card title="Độ tin cậy xác suất (holdout)" subtitle="Nhãn thay thế Y = 1{r ≤ cutoff_rank thực tế} trên lưới r = 0.01…0.99. Đường chéo là hiệu chỉnh hoàn hảo.">
          <div className="h-56">
            <ResponsiveContainer>
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis type="number" dataKey="mean_predicted" domain={[0, 1]} name="P dự báo" fontSize={11} />
                <YAxis type="number" dataKey="observed_rate" domain={[0, 1]} name="Tỷ lệ thực" fontSize={11} width={36} />
                <ZAxis dataKey="count" range={[30, 200]} />
                <Tooltip formatter={(v) => Number(v).toFixed(3)} />
                <Scatter data={reliability} fill="#0071e3" />
                <Scatter data={[{ mean_predicted: 0, observed_rate: 0, count: 1 }, { mean_predicted: 1, observed_rate: 1, count: 1 }]}
                  line={{ stroke: "#86868b", strokeDasharray: "4 4" }} fill="transparent" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[12px] text-[#86868b]">
            {Object.entries(ev.holdout.probability).map(([k, v]) => `${k}: Brier ${v.brier.toFixed(4)}, ECE ${v.ece.toFixed(4)}`).join(" · ")}
          </p>
        </Card>
      </div>

      {data.data_audit && (
        <Card title="Phạm vi bài toán (Modeler, Spark)" subtitle={`${data.data_audit.cutoff_rows_valid.toLocaleString("vi-VN")} dòng điểm chuẩn hợp lệ → ${data.data_audit.scope_reason.in_scope.toLocaleString("vi-VN")} trong phạm vi → ${data.data_audit.labelled_program_years.toLocaleString("vi-VN")} chương trình-năm có nhãn.`}>
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={Object.entries(data.data_audit.scope_reason).filter(([reason]) => reason !== "in_scope").map(([reason, count]) => ({ reason, count }))} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis type="number" fontSize={11} />
                <YAxis type="category" dataKey="reason" width={190} fontSize={11} />
                <Tooltip />
                <Bar dataKey="count" fill="#ff9500" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}
      <BacktestExplorer years={ev.protocol.backtest_years ?? ev.protocol.holdout_years} />
    </div>
  );
}

function BacktestExplorer({ years }: { years: number[] }) {
  const [year, setYear] = useState(years[years.length - 1]);
  const [program, setProgram] = useState<Program | null>(null);
  const [block, setBlock] = useState<Block | "">("");
  const [score, setScore] = useState(22);
  const [result, setResult] = useState<Prediction | null>(null);
  const [error, setError] = useState<string | null>(null);

  const selectProgram = (p: Program | null) => { setProgram(p); setBlock(p?.blocks[0] ?? ""); setResult(null); };
  const run = () => {
    if (!program || !block) return;
    api.predict({ school_id: program.school_id, score_code: program.score_code, block, total_score: score, mode: "backtest", year })
      .then((r) => { setResult(r); setError(null); }).catch((e) => setError(e.message));
  };

  return (
    <Card title="Kiểm chứng ngoài mẫu (backtest)" subtitle="Dự báo của mô hình chưa từng thấy năm này, đặt cạnh cutoff_rank và điểm chuẩn thực tế. Năm phát triển đã được dùng để chọn đặc trưng và siêu tham số; chỉ năm holdout là kiểm chứng sạch.">
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <select className={inputClass} value={year} onChange={(e) => { setYear(Number(e.target.value)); selectProgram(null); }}>
          {years.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
        <div className="sm:col-span-3"><ProgramPicker key={year} value={program} onChange={selectProgram} mode="backtest" year={year} /></div>
      </div>
      {program && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
          <select className={inputClass} value={block} onChange={(e) => setBlock(e.target.value as Block)}>
            {program.blocks.map((b) => <option key={b} value={b}>{b}</option>)}
          </select>
          <input className={inputClass} type="number" min={0} max={30} step={0.05} value={score}
            onChange={(e) => setScore(Number(e.target.value))} />
          <button className="apple-btn-primary" onClick={run}>Kiểm chứng</button>
        </div>
      )}
      {error && <ErrorBox message={error} />}
      {result?.actual && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <Stat label="P dự báo" value={pct(result.probability)} hint={result.tier.label} />
          <Stat label="Khoảng 80% của cutoff_rank" value={`${pct(result.cutoff_percentile_forecast.interval_80[0])}–${pct(result.cutoff_percentile_forecast.interval_80[1])}`} />
          <Stat label="cutoff_rank thực tế" value={pct(result.actual.cutoff_rank, 2)} hint={result.actual.cutoff_mean ? `điểm chuẩn ${result.actual.cutoff_mean}` : undefined} />
          <Stat label="Kết quả (nhãn thay thế)" value={result.actual.admitted_proxy ? "Đỗ" : "Trượt"}
            tone={result.actual.admitted_proxy ? "#34c759" : "#ff3b30"} hint={`phân vị bạn: ${pct(result.student_rank.rank_ge, 2)}`} />
        </div>
      )}
      {result?.actual && <CutoffForecastView result={result} />}
    </Card>
  );
}
