"use client";

import React, { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, Block, pct, Prediction, Program, TIER_STYLE } from "@/lib/api";
import { Card, ErrorBox, inputClass, Loading, ProgramPicker } from "@/components/ui";

interface Row { name: string; score: number; result?: Prediction; error?: string }

function parse(text: string): { rows: Row[]; invalid: number } {
  const rows: Row[] = [];
  let invalid = 0;
  text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).forEach((line) => {
    const parts = line.split(/[,;\t]/).map((p) => p.trim());
    const score = Number((parts[1] ?? "").replace(",", "."));
    if (parts.length < 2 || !Number.isFinite(score) || score < 0 || score > 30) invalid += 1;
    else rows.push({ name: parts[0], score });
  });
  return { rows, invalid };
}

export function TeacherModule() {
  const [program, setProgram] = useState<Program | null>(null);
  const [block, setBlock] = useState<Block | "">("");
  const [text, setText] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [invalid, setInvalid] = useState(0);

  const run = async () => {
    if (!program || !block) return;
    const parsed = parse(text);
    setInvalid(parsed.invalid);
    if (!parsed.rows.length) { setError("Không có dòng hợp lệ. Định dạng: Họ tên, tổng điểm"); return; }
    setLoading(true);
    try {
      const response = await api.predictBatch(parsed.rows.map((r) => ({
        school_id: program.school_id, score_code: program.score_code, block, total_score: r.score })));
      setRows(parsed.rows.map((r, i) => {
        const item = response.results[i];
        return item.ok ? { ...r, result: item.result } : { ...r, error: item.error };
      }).sort((a, b) => (b.result?.probability ?? -1) - (a.result?.probability ?? -1)));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const histogram = Array.from({ length: 10 }, (_, i) => ({
    bucket: `${i * 10}–${i * 10 + 10}%`,
    count: rows.filter((r) => r.result && Math.min(Math.floor(r.result.probability * 10), 9) === i).length,
  }));

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
      <div className="lg:col-span-2 space-y-5">
        <Card title="Tư vấn theo lớp" subtitle="Một chương trình, nhiều thí sinh. Mỗi dòng: Họ tên, tổng điểm theo tổ hợp đã chọn.">
          <ProgramPicker value={program} onChange={(p) => { setProgram(p); setBlock(p?.blocks[0] ?? ""); setRows([]); }} />
          {program && (
            <select className={inputClass} value={block} onChange={(e) => setBlock(e.target.value as Block)}>
              {program.blocks.map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
          )}
          <textarea className={`${inputClass} h-48 font-mono text-[12px]`} value={text}
            placeholder={"Nguyễn Văn A, 25.5\nTrần Thị B, 22.75"} onChange={(e) => setText(e.target.value)} />
          <button className="apple-btn-primary w-full" disabled={!program || !block || loading} onClick={run}>
            Dự báo cho cả lớp
          </button>
          {invalid > 0 && <p className="text-[12px] text-amber-600">Bỏ qua {invalid} dòng sai định dạng.</p>}
          {error && <ErrorBox message={error} />}
          {loading && <Loading label="Đang gọi /predict/batch" />}
        </Card>
      </div>
      <div className="lg:col-span-3 space-y-5">
        {rows.length > 0 && (
          <>
            <Card title="Phân bố xác suất của lớp">
              <div className="h-48">
                <ResponsiveContainer>
                  <BarChart data={histogram}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="bucket" fontSize={10} />
                    <YAxis allowDecimals={false} fontSize={11} width={28} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#5856d6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card title={`Kết quả (${rows.length} thí sinh)`}>
              <div className="overflow-x-auto">
                <table className="w-full text-[13px] tnum">
                  <thead className="text-[11px] text-[#86868b] text-left">
                    <tr><th className="py-1">Thí sinh</th><th>Điểm</th><th>Phân vị</th><th>Xác suất</th><th>Tầng</th></tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i} className="border-t border-black/5 dark:border-white/5">
                        <td className="py-1.5">{r.name}</td>
                        <td>{r.score.toFixed(2)}</td>
                        <td>{r.result ? `Top ${pct(r.result.student_rank.rank_ge, 2)}` : "—"}</td>
                        <td>{r.result ? pct(r.result.probability) : <span className="text-rose-500">{r.error}</span>}</td>
                        <td>{r.result && <span className={`apple-pill-tag border ${TIER_STYLE[r.result.tier.code].badge}`}>{r.result.tier.label}</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
