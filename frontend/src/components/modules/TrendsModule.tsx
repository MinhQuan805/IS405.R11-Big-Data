"use client";

import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, Evaluation, TrendSeries } from "@/lib/api";
import { Card, ErrorBox, inputClass, Loading, Note } from "@/components/ui";

const TYPES = [
  { value: "school", label: "Trường" },
  { value: "major", label: "Ngành" },
  { value: "major_group", label: "Nhóm ngành" },
];

export function TrendsModule() {
  const [type, setType] = useState("school");
  const [keywords, setKeywords] = useState<string[]>([]);
  const [keyword, setKeyword] = useState("");
  const [series, setSeries] = useState<TrendSeries | null>(null);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { api.evaluation().then(setEvaluation).catch(() => setEvaluation(null)); }, []);
  useEffect(() => {
    api.trendKeywords(type).then((k) => { setKeywords(k); setKeyword(k[0] ?? ""); }).catch((e) => setError(e.message));
  }, [type]);
  useEffect(() => {
    if (!keyword) return;
    api.trends(type, keyword).then(setSeries).catch((e) => setError(e.message));
  }, [type, keyword]);

  const firstStep = evaluation?.evaluation.feature_selection.steps.find((s) => s.candidates);
  const trendGroups = firstStep?.candidates
    ? Object.entries(firstStep.candidates).filter(([g]) => g.startsWith("trend_"))
    : [];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
      <div className="lg:col-span-3 space-y-5">
        <Card title="Google Trends theo cửa sổ nowcasting (mô tả, không dùng trong mô hình)"
          subtitle={`window_sum = tổng chỉ số quan tâm tháng ${series?.window_months?.[0] ?? 1}–${series?.window_months?.[1] ?? 6}; yoy = ln((window_sum năm nay + 1)/(window_sum năm trước + 1)). Kiểm nghiệm: không đặc trưng Trends nào cải thiện dự báo (đặc tả mục 5.4).`}>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <select className={inputClass} value={type} onChange={(e) => setType(e.target.value)}>
              {TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
            <select className={`${inputClass} sm:col-span-2`} value={keyword} onChange={(e) => setKeyword(e.target.value)}>
              {keywords.map((k) => <option key={k} value={k}>{k}</option>)}
            </select>
          </div>
          {error && <ErrorBox message={error} />}
          {!series && !error && <Loading />}
          {series && (
            <div className="h-64">
              <ResponsiveContainer>
                <ComposedChart data={series.years.filter((y) => y.year >= 2012)}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="year" fontSize={11} />
                  <YAxis yAxisId="sum" fontSize={11} width={36} />
                  <YAxis yAxisId="yoy" orientation="right" fontSize={11} width={36} />
                  <Tooltip />
                  <Bar yAxisId="sum" dataKey="window_sum" name="S(t)" fill="#ff9500" opacity={0.6} />
                  <Line yAxisId="yoy" dataKey="yoy" name="yoy" stroke="#0071e3" dot={false} connectNulls={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
      <div className="lg:col-span-2 space-y-5">
        <Card title="Vì sao chỉ dùng tăng trưởng trong cùng chuỗi">
          <p className="text-[13px] text-[#6e6e73] dark:text-[#a1a1a6] leading-relaxed">
            Dữ liệu được thu theo lô 5 truy vấn, không có truy vấn neo chung. Google chuẩn hóa mỗi lô về 0–100,
            nên mỗi chuỗi bị nhân với một hằng số chưa biết. Mức tuyệt đối giữa hai trường vì vậy không so sánh được;
            tỷ số S(t)/S(t−1) trong cùng chuỗi thì không phụ thuộc hằng số đó.
          </p>
        </Card>
        {trendGroups.length > 0 && (
          <Card title="Đóng góp vào dự báo (vòng chọn đặc trưng đầu tiên)"
            subtitle="Mức giảm RMSE ngoài mẫu khi thêm từng đặc trưng Trends vào mốc lag-1, trên các năm phát triển. Âm nghĩa là làm dự báo kém đi.">
            <div className="h-40">
              <ResponsiveContainer>
                <BarChart data={trendGroups.map(([g, v]) => ({ group: g, gain: v.gain, ci_low: v.ci_low }))} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis type="number" fontSize={11} />
                  <YAxis type="category" dataKey="group" fontSize={11} width={150} />
                  <Tooltip formatter={(v) => Number(v).toFixed(5)} />
                  <Bar dataKey="gain">
                    {trendGroups.map(([g, v]) => <Cell key={g} fill={v.gain > 0 ? "#34c759" : "#ff3b30"} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <Note>Kết quả này lấy trực tiếp từ reports/evaluation.json. Một đặc trưng chỉ được đưa vào mô hình khi cận dưới khoảng tin cậy 95% của mức giảm RMSE lớn hơn 0 (đặc tả D21).</Note>
          </Card>
        )}
      </div>
    </div>
  );
}
