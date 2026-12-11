"use client";

import React, { useEffect, useState } from "react";
import { Cpu, GraduationCap, TrendingUp, Users } from "lucide-react";
import { AppleNavbar } from "@/components/apple-navbar";
import { StudentModule } from "@/components/modules/StudentModule";
import { TeacherModule } from "@/components/modules/TeacherModule";
import { TrendsModule } from "@/components/modules/TrendsModule";
import { MLOpsModule } from "@/components/modules/MLOpsModule";
import { ErrorBox, Stat } from "@/components/ui";
import { api, Evaluation, ModelInfo } from "@/lib/api";

const MODULES = [
  { id: 1, title: "1. Thí sinh", desc: "Xác suất trúng tuyển, mô phỏng điểm, phổ điểm và danh sách nguyện vọng", icon: GraduationCap, color: "#0071e3" },
  { id: 2, title: "2. Giáo viên", desc: "Dự báo hàng loạt cho cả lớp vào một chương trình", icon: Users, color: "#5856d6" },
  { id: 3, title: "3. Google Trends", desc: "Tín hiệu tháng 1–6 và đóng góp thực nghiệm vào dự báo", icon: TrendingUp, color: "#ff9500" },
  { id: 4, title: "4. Kiểm định & MLOps", desc: "Kiểm định theo năm, so sánh với lag-1, độ tin cậy xác suất, lịch sử dự báo", icon: Cpu, color: "#af52de" },
];

export default function Home() {
  const [activeModule, setActiveModule] = useState(1);
  const [isDark, setIsDark] = useState(false);
  const [model, setModel] = useState<ModelInfo | null>(null);
  const [audit, setAudit] = useState<Evaluation["data_audit"]>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { document.documentElement.classList.toggle("dark", isDark); }, [isDark]);
  useEffect(() => {
    api.model().then(setModel).catch((e) => setError(e.message));
    api.evaluation().then((e) => setAudit(e.data_audit)).catch(() => undefined);
  }, []);

  const examPairs = audit ? Object.values(audit.exam_block_pairs_by_year).reduce((a, b) => a + b, 0) : null;

  return (
    <div className="min-h-screen bg-[#f5f5f7] dark:bg-black text-[#1d1d1f] dark:text-[#f5f5f7] flex flex-col">
      <AppleNavbar activeModule={activeModule} setActiveModule={setActiveModule} isDark={isDark} toggleDark={() => setIsDark(!isDark)} />
      <section className="pt-8 pb-6 px-4 sm:px-6 lg:px-8 border-b border-black/[0.06] dark:border-white/[0.08]">
        <div className="max-w-7xl mx-auto space-y-6">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <div className="space-y-1.5 max-w-2xl">
              <span className="text-[12px] font-bold uppercase tracking-wider text-[#0071e3] dark:text-[#0a84ff] block">
                Đồ án Dữ liệu lớn IS405 · Apache Spark
              </span>
              <h1 className="text-3xl sm:text-4xl font-bold tracking-tight leading-tight">Xác suất trúng tuyển dựa trên phân vị.</h1>
              <p className="text-[14px] text-[#6e6e73] dark:text-[#a1a1a6] leading-relaxed">
                Điểm thi được quy đổi thành phân vị trên phổ điểm toàn quốc; phân vị điểm chuẩn năm tới được dự báo kèm khoảng 80% đã
                hiệu chỉnh và kiểm chứng trên các năm mô hình chưa từng thấy.
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 lg:shrink-0">
              <Stat label="Cặp thí sinh–tổ hợp" value={examPairs ? `${(examPairs / 1e6).toFixed(1)}M` : "—"} hint="phổ điểm 2016–2025" />
              <Stat label="Chương trình-năm" value={audit ? audit.labelled_program_years.toLocaleString("vi-VN") : "—"} hint="có nhãn cutoff_rank" />
              <Stat label="Bộ dự báo" value={model?.predictor ?? "—"} hint={model ? `năm ${model.forecast_year}` : undefined} />
              <Stat label="RMSE holdout" value={model ? model.holdout_summary.lightgbm.rmse.toFixed(3) : "—"}
                hint={model ? `mốc lag-1 ${model.holdout_summary.baseline.rmse.toFixed(3)}` : undefined} />
            </div>
          </div>
          {error && <ErrorBox message={error} />}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {MODULES.map((card) => {
              const Icon = card.icon;
              const active = activeModule === card.id;
              return (
                <button key={card.id} onClick={() => setActiveModule(card.id)}
                  className={`text-left p-4 rounded-2xl transition-all relative ${active ? "apple-glass shadow-sm"
                    : "bg-white/60 dark:bg-[#1c1c1e]/50 border border-black/[0.05] dark:border-white/[0.06] hover:bg-white dark:hover:bg-[#1c1c1e]"}`}>
                  <div className="flex items-center space-x-2.5 mb-2">
                    <div className="w-7 h-7 rounded-lg flex items-center justify-center text-white" style={{ backgroundColor: card.color }}>
                      <Icon className="w-4 h-4" />
                    </div>
                    <h3 className="font-semibold text-[14px] tracking-tight">{card.title}</h3>
                  </div>
                  <p className="text-[12px] text-[#6e6e73] dark:text-[#a1a1a6] leading-normal">{card.desc}</p>
                  {active && <div className="absolute bottom-0 left-4 right-4 h-[2px] rounded-full" style={{ backgroundColor: card.color }} />}
                </button>
              );
            })}
          </div>
        </div>
      </section>
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeModule === 1 && <StudentModule />}
        {activeModule === 2 && <TeacherModule />}
        {activeModule === 3 && <TrendsModule />}
        {activeModule === 4 && <MLOpsModule />}
      </main>
      <footer className="border-t border-black/[0.06] dark:border-white/[0.08] py-6 px-4 text-[12px] text-[#86868b]">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <span>Đồ án Dữ liệu lớn (IS405.R11) · dữ liệu công khai, không dùng dữ liệu nội bộ nhà trường</span>
          <span>{model ? `Phát hành ${model.version}` : "Chưa kết nối API"} · PySpark 4.3.0 · LightGBM · Next.js 16</span>
        </div>
      </footer>
    </div>
  );
}
