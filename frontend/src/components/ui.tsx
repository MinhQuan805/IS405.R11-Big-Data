"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, Loader2 } from "lucide-react";
import { api, Program, School } from "@/lib/api";

export function Card({ title, subtitle, children, className = "" }: {
  title?: string; subtitle?: string; children: React.ReactNode; className?: string;
}) {
  return (
    <section className={`apple-inset-group p-5 space-y-4 ${className}`}>
      {title && (
        <header className="space-y-0.5">
          <h2 className="text-[15px] font-semibold tracking-tight">{title}</h2>
          {subtitle && <p className="text-[12px] text-[#6e6e73] dark:text-[#a1a1a6]">{subtitle}</p>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: string }) {
  return (
    <div className="p-3.5 rounded-2xl apple-glass">
      <span className="text-[10px] text-[#86868b] block font-semibold uppercase tracking-wider">{label}</span>
      <span className="text-xl font-bold tnum block" style={tone ? { color: tone } : undefined}>{value}</span>
      {hint && <span className="text-[11px] text-[#86868b] block mt-0.5">{hint}</span>}
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 p-3 rounded-xl border border-rose-500/30 bg-rose-500/5 text-[13px] text-rose-600 dark:text-rose-400">
      <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function Note({ children }: { children: React.ReactNode }) {
  return (
    <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/5 text-[12px] text-amber-700 dark:text-amber-300">
      {children}
    </div>
  );
}

export function Loading({ label = "Đang tải" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 text-[13px] text-[#86868b]">
      <Loader2 className="w-4 h-4 animate-spin" /> {label}
    </div>
  );
}

export const inputClass =
  "w-full rounded-xl border border-black/10 dark:border-white/10 bg-white dark:bg-[#1c1c1e] px-3 py-2 text-[14px] outline-none focus:border-[#0071e3]";

/** Chọn trường và chương trình từ danh mục năm dự báo (hoặc năm backtest). */
export function ProgramPicker({ value, onChange, mode = "forecast", year }: {
  value: Program | null; onChange: (program: Program | null) => void; mode?: "forecast" | "backtest"; year?: number;
}) {
  const [schools, setSchools] = useState<School[]>([]);
  const [schoolId, setSchoolId] = useState(value?.school_id ?? "");
  const [programs, setPrograms] = useState<Program[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.schools().then(setSchools).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!schoolId) return;
    api.programs({ school_id: schoolId, mode, year, limit: 1000 })
      .then((rows) => setPrograms(rows.sort((a, b) => a.program_name.localeCompare(b.program_name, "vi"))))
      .catch((e) => setError(e.message));
  }, [schoolId, mode, year]);

  const visible = schoolId ? programs : [];
  if (error) return <ErrorBox message={error} />;
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <label className="space-y-1">
        <span className="text-[12px] text-[#86868b]">Trường</span>
        <select className={inputClass} value={schoolId} onChange={(e) => { setSchoolId(e.target.value); onChange(null); }}>
          <option value="">Chọn trường ({schools.length})</option>
          {schools.map((s) => <option key={s.school_id} value={s.school_id}>{s.school_name}</option>)}
        </select>
      </label>
      <label className="space-y-1">
        <span className="text-[12px] text-[#86868b]">Chương trình</span>
        <select className={inputClass} value={value?.score_code ?? ""} disabled={!visible.length}
          onChange={(e) => onChange(visible.find((p) => p.score_code === e.target.value) ?? null)}>
          <option value="">Chọn chương trình ({visible.length})</option>
          {visible.map((p) => (
            <option key={p.score_code} value={p.score_code}>{p.program_name} · {p.score_code}</option>
          ))}
        </select>
      </label>
    </div>
  );
}
