import React from 'react';
import { useCurrentFrame } from 'remotion';
import data from '../../../data/video-data.json';
import { Arrow, Body, Chip, Code, Em, Eyebrow, Fade, Formula, ramp, Title, useScene } from '../kit';
import { C, F, vn } from '../theme';
import { Cross, DistRuler, meanForShare, Minh, Node, SD_TOTAL, Store, Tick, invNorm } from './common';

const share = data.a00_ge24 as Record<string, number>;

/* ---------------- Chương 0 ---------------- */

export const C00Rulers: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const years = ['2018', '2019', '2020'];
  const ln = ramp(frame, cue(0), cue(0) + 20);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Tỷ lệ thí sinh khối A00 đạt từ 24 điểm</Eyebrow>
        <Title size={58} style={{ marginTop: 10 }}>
          Cùng <Em>24 điểm</Em>, ba năm, ba ý nghĩa
        </Title>
      </Fade>
      <svg width={1728} height={640} style={{ position: 'absolute', top: 150, left: 0 }}>
        {years.map((y, i) => (
          <DistRuler
            key={y}
            x={260}
            y={170 + i * 190}
            w={1140}
            h={120}
            mean={meanForShare(share[y] / 100)}
            drawAt={cue(0) + 8 + i * 6}
            shadeAt={cue(1 + i)}
            label={y}
            share={share[y]}
          />
        ))}
        <line x1={260 + (24 / 30) * 1140} y1={20} x2={260 + (24 / 30) * 1140} y2={560} stroke={C.accent} strokeWidth={2.5} strokeDasharray="6 6" opacity={ln} />
        <text x={260 + (24 / 30) * 1140} y={12} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={24} fill={C.accent} opacity={ln}>
          24 điểm
        </text>
      </svg>
      <div style={{ position: 'absolute', left: 0, bottom: 6, display: 'flex', gap: 14, alignItems: 'center', opacity: ramp(frame, cue(0) + 20, cue(0) + 40) }}>
        <Minh>hình dạng phổ điểm là mô phỏng</Minh>
        <span style={{ fontFamily: F.sans, fontSize: 20, color: C.ink2 }}>tỷ lệ ≥ 24 điểm là số thật từ dữ liệu</span>
      </div>
    </div>
  );
};

export const C00Title: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const chapters = ['Bài toán', 'Kiến trúc', 'Làm sạch', 'Phạm vi', 'Phổ điểm và nhãn', 'Đặc trưng', 'Kiểm nghiệm', 'Mô hình và xác suất', 'Đánh giá', 'Sản phẩm', 'Hạn chế', 'Tổng kết'];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)} y={24}>
        <Title size={104} style={{ maxWidth: 1400, letterSpacing: -2 }}>
          Từ phổ điểm đến <Em>xác suất trúng tuyển</Em>
        </Title>
      </Fade>
      <Fade at={cue(1)} style={{ marginTop: 40, maxWidth: 1250 }}>
        <div style={{ borderLeft: `4px solid ${C.accent}`, paddingLeft: 26 }}>
          <Body size={40} style={{ fontFamily: F.serifItalic, fontStyle: 'italic' }}>
            “Với số điểm này, tôi đỗ chương trình X với xác suất bao nhiêu?”
          </Body>
        </div>
      </Fade>
      <div style={{ position: 'absolute', top: 470, left: 0, display: 'flex', flexWrap: 'wrap', gap: 10, width: 1180 }}>
        {chapters.map((c, i) => (
          <div key={c} style={{ opacity: ramp(frame, cue(2) + i * 3, cue(2) + i * 3 + 12), fontFamily: F.mono, fontSize: 21, color: C.ink2, border: `1px solid ${C.line}`, borderRadius: 8, padding: '6px 12px', background: C.card }}>
            <span style={{ color: C.accent }}>{String(i + 1).padStart(2, '0')}</span> {c}
          </div>
        ))}
      </div>
      <div style={{ position: 'absolute', top: 440, right: 0, width: 420, opacity: ramp(frame, cue(3), cue(3) + 14), transform: `translateX(${(1 - ramp(frame, cue(3), cue(3) + 14)) * 30}px)` }}>
        <div style={{ background: C.card, border: `1.5px solid ${C.accent}`, borderLeft: `5px solid ${C.accent}`, borderRadius: 14, padding: '18px 22px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 27 }}>Thẻ thuật ngữ</span>
            <span style={{ fontFamily: F.mono, fontSize: 16, color: C.ink3 }}>glossary</span>
          </div>
          <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, marginTop: 8, lineHeight: 1.4 }}>Hiện ở lề phải khi một thuật ngữ toán xuất hiện lần đầu.</div>
        </div>
      </div>
    </div>
  );
};

/* ---------------- Chương 1 ---------------- */

export const C01Timeline: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const x0 = 120;
  const mw = 370;
  const mx = (m: number) => x0 + (m - 6) * mw;
  const band = ramp(frame, cue(4), cue(4) + 20);
  const bell = ramp(frame, cue(6), cue(6) + 30);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Formula
          tex={'\\text{đỗ}\\iff \\g{s}{\\text{score}_{\\text{student}}}\\;\\ge\\;\\g{c}{\\text{cutoff}_{\\text{program}}}'}
          size={50}
          colors={{ s: C.blue, c: C.accent }}
          style={{ textAlign: 'left' }}
        />
      </Fade>
      <svg width={1728} height={560} style={{ position: 'absolute', top: 150 }}>
        <rect x={mx(7)} y={70} width={mw} height={150} fill={C.accentSoft} opacity={band} />
        <text x={mx(7) + mw / 2} y={110} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={26} fill={C.accent} opacity={band}>
          thời điểm dự báo
        </text>
        <line x1={mx(6)} y1={220} x2={mx(10)} y2={220} stroke={C.ink} strokeWidth={2} opacity={ramp(frame, cue(1), cue(1) + 10)} />
        {[6, 7, 8, 9].map((m) => (
          <g key={m} opacity={ramp(frame, cue(1), cue(1) + 14)}>
            <line x1={mx(m)} y1={212} x2={mx(m)} y2={228} stroke={C.ink} strokeWidth={2} />
            <text x={mx(m) + mw / 2} y={262} textAnchor="middle" fontFamily={F.mono} fontSize={24} fill={C.ink2}>
              Tháng {m}
            </text>
          </g>
        ))}
        <g opacity={ramp(frame, cue(2), cue(2) + 14)}>
          <circle cx={mx(7)} cy={220} r={10} fill={C.blue} />
          <text x={mx(7)} y={318} textAnchor="middle" fontFamily={F.sans} fontWeight={600} fontSize={25} fill={C.blue}>
            công bố điểm thi
          </text>
          <text x={mx(7)} y={350} textAnchor="middle" fontFamily={F.sans} fontSize={21} fill={C.ink2}>
            score đã biết
          </text>
        </g>
        <g opacity={ramp(frame, cue(3), cue(3) + 14)}>
          <circle cx={mx(8)} cy={220} r={10} fill={C.accent} />
          <text x={mx(8)} y={318} textAnchor="middle" fontFamily={F.sans} fontWeight={600} fontSize={25} fill={C.accent}>
            công bố điểm chuẩn
          </text>
          <text x={mx(8)} y={350} textAnchor="middle" fontFamily={F.sans} fontSize={21} fill={C.ink2}>
            cutoff chưa biết
          </text>
        </g>
        {/* phân phối dự báo cho điểm chuẩn */}
        <g opacity={bell} transform={`translate(${mx(8) + 380}, 230)`}>
          <path
            d={Array.from({ length: 81 }, (_, i) => {
              const t = (i - 40) / 13;
              return `${i ? 'L' : 'M'} ${i * 5 - 200} ${-Math.exp(-0.5 * t * t) * 150 * bell}`;
            }).join(' ')}
            fill={C.accentSoft}
            stroke={C.accent}
            strokeWidth={2.5}
          />
          <line x1={0} y1={0} x2={0} y2={-150 * bell} stroke={C.accent} strokeDasharray="4 5" strokeWidth={2} />
          <text x={0} y={36} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.ink}>
            giá trị khả dĩ nhất
          </text>
          <text x={0} y={64} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.ink2}>
            ± mức dao động
          </text>
        </g>
      </svg>
      <Fade at={cue(5)} style={{ position: 'absolute', left: 0, bottom: 20 }}>
        <Body size={30} color={C.ink2}>
          Sự không chắc chắn nằm hết ở <span style={{ color: C.accent, fontWeight: 700 }}>điểm chuẩn</span>.
        </Body>
      </Fade>
    </div>
  );
};

export const C01Percentile: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  // chương trình mẫu luôn lấy top 12%; điểm thô quy đổi trên phổ điểm mô phỏng từng năm
  const years = ['2018', '2019', '2020'];
  const raw = years.map((y) => meanForShare(share[y] / 100) + SD_TOTAL * invNorm(0.88));
  const t0 = cue(2);
  const step = 40;
  const k = Math.max(0, Math.min(2, Math.floor((frame - t0) / step)));
  const prog = ramp(frame, t0 + k * step, t0 + k * step + 18);
  const val = k === 0 ? raw[0] : raw[k - 1] + (raw[k] - raw[k - 1]) * prog;
  const H = 520;
  const top = 80;
  const yRaw = (v: number) => top + H - ((v - 10) / 20) * H;
  const yPct = (p: number) => top + p * H; // top 0% ở trên
  const on = ramp(frame, cue(1), cue(1) + 16);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <svg width={1300} height={700}>
        {/* thước điểm thô */}
        <g opacity={on}>
          <text x={240} y={40} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={28}>
            Thang điểm thô
          </text>
          <line x1={240} y1={top} x2={240} y2={top + H} stroke={C.ink} strokeWidth={2} />
          {[10, 15, 20, 25, 30].map((v) => (
            <g key={v}>
              <line x1={232} y1={yRaw(v)} x2={248} y2={yRaw(v)} stroke={C.ink} strokeWidth={1.5} />
              <text x={218} y={yRaw(v) + 7} textAnchor="end" fontFamily={F.mono} fontSize={20} fill={C.ink2}>
                {v}
              </text>
            </g>
          ))}
          <circle cx={240} cy={yRaw(val)} r={13} fill={C.blue} />
          <text x={266} y={yRaw(val) + 9} fontFamily={F.mono} fontWeight={700} fontSize={28} fill={C.blue}>
            {vn(val, 1)} điểm
          </text>
        </g>
        {/* thước phân vị */}
        <g opacity={on}>
          <text x={820} y={40} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={28}>
            Thang phân vị
          </text>
          <line x1={820} y1={top} x2={820} y2={top + H} stroke={C.ink} strokeWidth={2} />
          {[0, 0.25, 0.5, 0.75, 1].map((p) => (
            <g key={p}>
              <line x1={812} y1={yPct(p)} x2={828} y2={yPct(p)} stroke={C.ink} strokeWidth={1.5} />
              <text x={798} y={yPct(p) + 7} textAnchor="end" fontFamily={F.mono} fontSize={20} fill={C.ink2}>
                top {Math.round(p * 100)}%
              </text>
            </g>
          ))}
          <circle cx={820} cy={yPct(0.12)} r={13} fill={C.accent} />
          <text x={846} y={yPct(0.12) + 9} fontFamily={F.mono} fontWeight={700} fontSize={28} fill={C.accent}>
            top 12%
          </text>
        </g>
        <g opacity={ramp(frame, t0, t0 + 10)}>
          <text x={530} y={680} textAnchor="middle" fontFamily={F.serif} fontWeight={600} fontSize={46} fill={C.ink}>
            {years[k]}
          </text>
        </g>
      </svg>
      <div style={{ position: 'absolute', left: 0, bottom: 4, display: 'flex', gap: 16, alignItems: 'center', opacity: ramp(frame, cue(4), cue(4) + 14) }}>
        <span style={{ fontFamily: F.sans, fontSize: 28 }}>Biến mục tiêu:</span>
        <Chip color={C.accent} border={C.accent} size={28}>
          cutoff_rank
        </Chip>
        <Minh>chương trình mẫu</Minh>
      </div>
    </div>
  );
};

const MonthStrip: React.FC<{ from: number; to: number; color: string; prevYears?: boolean }> = ({ from, to, color, prevYears }) => (
  <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
    {prevYears ? <div style={{ width: 70, height: 16, borderRadius: 3, background: color, opacity: 0.45, marginRight: 8 }} /> : null}
    {Array.from({ length: 12 }, (_, i) => (
      <div key={i} style={{ width: 22, height: 16, borderRadius: 3, background: i + 1 >= from && i + 1 <= to ? color : C.line }} />
    ))}
  </div>
);

export const C01Leakage: React.FC = () => {
  const { cue, stageW } = useScene();
  const frame = useCurrentFrame();
  const rows = [
    { at: cue(2), name: 'Điểm chuẩn', note: 'mọi năm ≤ năm trước', strip: <MonthStrip from={0} to={0} color={C.ink} prevYears /> },
    { at: cue(3), name: 'Phổ điểm', note: 'năm nay, công bố tháng 7', strip: <MonthStrip from={7} to={7} color={C.blue} prevYears /> },
    { at: cue(4), name: 'Google Trends', note: 'tháng 1–6 năm nay', strip: <MonthStrip from={1} to={6} color={C.good} prevYears /> },
  ];
  const kick = ramp(frame, cue(5) + 40, cue(5) + 64);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50} style={{ maxWidth: stageW }}>
          Chỉ dùng thứ thí sinh có trong tay <Em>vào tháng 7</Em>
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 130, left: 0, width: stageW, display: 'flex', flexDirection: 'column', gap: 18 }}>
        {rows.map((r) => (
          <Fade key={r.name} at={r.at} x={-30} y={0}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 30, background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 16, padding: '20px 28px' }}>
              <div style={{ width: 280 }}>
                <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 30 }}>{r.name}</div>
                <div style={{ fontFamily: F.sans, fontSize: 21, color: C.ink2, marginTop: 4 }}>{r.note}</div>
              </div>
              {r.strip}
            </div>
          </Fade>
        ))}
        <div
          style={{
            opacity: ramp(frame, cue(5), cue(5) + 14) * (1 - kick * 0.6),
            transform: `translateX(${kick * 260}px) rotate(${kick * 3}deg)`,
            display: 'flex',
            alignItems: 'center',
            gap: 30,
            background: C.badSoft,
            border: `1.5px dashed ${C.bad}`,
            borderRadius: 16,
            padding: '20px 28px',
            position: 'relative',
          }}
        >
          <div style={{ width: 280 }}>
            <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.bad, textDecoration: kick > 0 ? 'line-through' : 'none' }}>Đề án năm nay</div>
            <div style={{ fontFamily: F.sans, fontSize: 21, color: C.ink2, marginTop: 4 }}>tổng hợp sau mùa tuyển sinh</div>
          </div>
          <div style={{ fontFamily: F.sans, fontSize: 24, color: C.bad }}>chỉ tiêu, tổ hợp, môn hệ số của năm nay</div>
        </div>
      </div>
    </div>
  );
};

export const C01Scope: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const conds = ['Phương thức: điểm thi THPT', 'Loại trường: đại học', 'Điểm chuẩn thang 30, không môn hệ số'];
  const blocks = ['A00', 'A01', 'A02', 'B00', 'C00', 'C01', 'D01', 'D07'];
  const yrs = Array.from({ length: 10 }, (_, i) => 2016 + i);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>Phạm vi hẹp, có chủ ý</Title>
      </Fade>
      <div style={{ position: 'absolute', top: 110, left: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
        {conds.map((c, i) => (
          <div key={c} style={{ opacity: ramp(frame, cue(1) + i * 8, cue(1) + i * 8 + 14), width: 900 - i * 60, background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 12, padding: '14px 22px', fontFamily: F.sans, fontSize: 27 }}>
            {c}
          </div>
        ))}
      </div>
      <div style={{ position: 'absolute', top: 360, left: 0, display: 'flex', gap: 12 }}>
        {blocks.map((b, i) => (
          <Chip key={b} size={28} style={{ opacity: ramp(frame, cue(2) + i * 4, cue(2) + i * 4 + 12) }} border={C.ink}>
            {b}
          </Chip>
        ))}
      </div>
      <div style={{ position: 'absolute', top: 470, left: 0, display: 'flex', gap: 6 }}>
        {yrs.map((y, i) => {
          const p = ramp(frame, cue(3) + i * 3, cue(3) + i * 3 + 12);
          const lagOnly = y < 2018;
          return (
            <div key={y} style={{ opacity: p, width: 128, textAlign: 'center' }}>
              <div style={{ height: 22, borderRadius: 4, background: lagOnly ? 'transparent' : C.ink, border: lagOnly ? `1.5px dashed ${C.ink2}` : 'none' }} />
              <div style={{ fontFamily: F.mono, fontSize: 20, color: C.ink2, marginTop: 8 }}>{y}</div>
            </div>
          );
        })}
      </div>
      <div style={{ position: 'absolute', top: 545, left: 0, opacity: ramp(frame, cue(3) + 30, cue(3) + 44), fontFamily: F.sans, fontSize: 21, color: C.ink2 }}>
        <span style={{ border: `1.5px dashed ${C.ink2}`, display: 'inline-block', width: 26, height: 12, marginRight: 8 }} />
        2016–2017 chỉ làm nguồn cho đặc trưng trễ; năm huấn luyện bắt đầu từ 2018
      </div>
      <Fade at={cue(4)} style={{ position: 'absolute', top: 620, left: 0 }}>
        <Body size={30}>
          Chỉ dự báo chương trình có <b>điểm chuẩn năm trước</b> và <b>≥ 2 năm lịch sử</b>.
        </Body>
      </Fade>
    </div>
  );
};

/* ---------------- Chương 2 ---------------- */

export const C02Modules: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const mods = [
    { t: 'Fetcher', s: 'Python', line: 1, does: 'thu thập dữ liệu thô', not: 'không sửa, không lọc' },
    { t: 'Cleaner', s: 'Spark', line: 2, does: 'sửa lỗi, đánh dấu dòng hỏng', not: 'không áp phạm vi bài toán' },
    { t: 'Modeler', s: 'Spark + LightGBM', line: 3, does: 'phạm vi, nhãn, đặc trưng, huấn luyện', not: 'không phục vụ người dùng' },
    { t: 'Backend', s: 'API /api/v1', line: 4, does: 'tra phân vị, tính xác suất', not: 'không huấn luyện' },
    { t: 'Frontend', s: 'Next.js', line: 4, does: 'giao diện thí sinh', not: 'không huấn luyện' },
  ];
  const stores = ['data-raw/', 'silver/', 'gold/', 'releases/'];
  const nodeW = 250;
  const gap = 104;
  const x = (i: number) => i * (nodeW + gap);
  let active = 0;
  mods.forEach((m, i) => {
    if (frame >= cue(m.line) && i < 4) active = i;
  });
  return (
    <svg width={1728} height={760}>
      {mods.map((m, i) => (
        <Node key={m.t} x={x(i)} y={150} w={nodeW} h={110} title={m.t} sub={m.s} on={ramp(frame, cue(0) + i * 5, cue(0) + i * 5 + 14)} hot={i === active || (frame >= cue(4) && i >= 3)} />
      ))}
      {stores.map((s, i) => (
        <g key={s}>
          <Arrow x1={x(i) + nodeW + 8} y1={205} x2={x(i + 1) - 8} y2={205} at={cue(0) + 12 + i * 5} color={C.ink2} />
          <Store x={x(i) + nodeW + gap / 2 - 32} y={290} w={64} label={s} on={ramp(frame, cue(0) + 16 + i * 5, cue(0) + 30 + i * 5)} />
        </g>
      ))}
      {/* gói dữ liệu chạy dọc ống */}
      {Array.from({ length: 6 }, (_, k) => {
        const t = ((frame - cue(0) - 20 + k * 37) % 220) / 220;
        if (frame < cue(0) + 20) return null;
        return <circle key={k} cx={t * (x(4) + nodeW)} cy={205} r={5} fill={C.accent} opacity={0.9} />;
      })}
      {mods.map((m, i) => {
        const on = ramp(frame, cue(m.line), cue(m.line) + 14);
        const show = i === active || (frame >= cue(4) && i >= 3);
        return (
          <g key={m.t + 'd'} opacity={show ? on : 0.0}>
            <text x={x(i) + nodeW / 2} y={430} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.good} fontWeight={600}>
              làm
            </text>
            <foreignObject x={x(i) - 20} y={440} width={nodeW + 40} height={80}>
              <div style={{ fontFamily: F.sans, fontSize: 22, textAlign: 'center', color: C.ink, lineHeight: 1.3 }}>{m.does}</div>
            </foreignObject>
            <text x={x(i) + nodeW / 2} y={560} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.bad} fontWeight={600}>
              không làm
            </text>
            <foreignObject x={x(i) - 20} y={570} width={nodeW + 40} height={80}>
              <div style={{ fontFamily: F.sans, fontSize: 22, textAlign: 'center', color: C.ink2, lineHeight: 1.3 }}>{m.not}</div>
            </foreignObject>
          </g>
        );
      })}
      <g opacity={ramp(frame, cue(5), cue(5) + 14)}>
        <rect x={x(3) - 10} y={130} width={x(4) + nodeW - x(3) + 20} height={150} rx={22} fill="none" stroke={C.accent} strokeDasharray="8 8" strokeWidth={2} />
        <text x={(x(3) + x(4) + nodeW) / 2} y={112} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.accent}>
          chỉ đọc bản phát hành
        </text>
      </g>
    </svg>
  );
};

export const C02Layers: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const cols = [
    { name: 'Thô', dir: 'data-raw/', at: cue(1), rows: [<span key="a">Đi<span style={{ color: C.bad }}>���</span>m thi THPT</span>, 'Kế toán ', 'A 00; COO'] },
    { name: 'Silver', dir: 'lakehouse/silver/', at: cue(2), rows: ['Điểm thi THPT', 'Kế toán', 'A00, C00'] },
    { name: 'Gold', dir: 'lakehouse/gold/', at: cue(3), rows: ['chương trình X · 2023', 'cutoff_rank 0,12', 'prog_prior 0,13 …'] },
  ];
  const colW = 440;
  const back = ramp(frame, cue(4), cue(4) + 30);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>Ba tầng dữ liệu, mỗi tầng sạch hơn</Title>
      </Fade>
      {cols.map((c, i) => (
        <Fade key={c.name} at={c.at} style={{ position: 'absolute', top: 140, left: i * (colW + 150), width: colW }}>
          <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 44 }}>{c.name}</div>
          <div style={{ fontFamily: F.mono, fontSize: 19, color: C.ink2, marginBottom: 16 }}>{c.dir}</div>
          <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 16, overflow: 'hidden' }}>
            {c.rows.map((r, j) => (
              <div key={j} style={{ fontFamily: F.mono, fontSize: 24, padding: '16px 20px', borderTop: j ? `1px solid ${C.line}` : 'none', whiteSpace: 'pre' }}>
                {r}
                {i === 1 && j === 0 ? <span style={{ color: C.ink3, fontSize: 18 }}>  clean_issue: null</span> : null}
              </div>
            ))}
          </div>
        </Fade>
      ))}
      <svg width={1728} height={700} style={{ position: 'absolute', top: 0, left: 0, pointerEvents: 'none' }}>
        <Arrow x1={colW + 20} y1={330} x2={colW + 130} y2={330} at={cue(2)} />
        <Arrow x1={2 * colW + 170} y1={330} x2={2 * colW + 280} y2={330} at={cue(3)} />
        <g opacity={back}>
          <path d={`M ${2 * colW + 300 + colW / 2} 520 C ${2 * colW + 300 + colW / 2} 640, ${colW / 2} 640, ${colW / 2} 520`} fill="none" stroke={C.accent} strokeWidth={2.5} strokeDasharray="8 8" pathLength={1} />
          <text x={(2 * colW + 300 + colW) / 2} y={660} textAnchor="middle" fontFamily={F.sans} fontSize={24} fill={C.accent}>
            lần ngược khi một con số có vấn đề
          </text>
        </g>
      </svg>
    </div>
  );
};

export const C02Boundary: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const g1 = 520;
  const g2 = 1080;
  const move1 = ramp(frame, cue(3), cue(3) + 30);
  const move2 = ramp(frame, cue(3) + 45, cue(3) + 75);
  const rowX = 40 + move1 * (g1 + 60 - 40) + move2 * (g2 - 230 - (g1 + 60));
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>Hai câu hỏi khác nhau</Title>
      </Fade>
      <svg width={1728} height={640} style={{ position: 'absolute', top: 100 }}>
        {[
          { x: g1, q: 'Dòng này có hợp lệ không?', who: 'Cleaner', at: cue(1) },
          { x: g2, q: 'Dòng này có thuộc bài toán không?', who: 'Modeler', at: cue(2) },
        ].map((g) => (
          <g key={g.who} opacity={ramp(frame, g.at, g.at + 14)}>
            <line x1={g.x} y1={140} x2={g.x} y2={440} stroke={C.ink} strokeWidth={3} />
            <rect x={g.x - 8} y={130} width={16} height={20} fill={C.ink} />
            <text x={g.x} y={100} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={30}>
              {g.who}
            </text>
            <text x={g.x} y={490} textAnchor="middle" fontFamily={F.sans} fontSize={25} fill={C.ink2}>
              {g.q}
            </text>
          </g>
        ))}
        <g opacity={ramp(frame, cue(3), cue(3) + 10)} transform={`translate(${rowX}, 250)`}>
          <rect x={0} y={0} width={200} height={84} rx={12} fill={C.card} stroke={C.ink} strokeWidth={1.6} />
          <text x={100} y={36} textAnchor="middle" fontFamily={F.mono} fontSize={21}>
            Học bạ · 2023
          </text>
          <text x={100} y={64} textAnchor="middle" fontFamily={F.mono} fontSize={21} fill={C.ink2}>
            27,5 điểm
          </text>
        </g>
        <Tick x={g1} y={220} p={ramp(frame, cue(3) + 30, cue(3) + 42)} s={34} />
        <Cross x={g2} y={220} p={ramp(frame, cue(3) + 75, cue(3) + 88)} s={30} />
        <text x={g2 + 30} y={300} fontFamily={F.sans} fontWeight={600} fontSize={24} fill={C.bad} opacity={ramp(frame, cue(3) + 80, cue(3) + 92)}>
          ngoài phạm vi
        </text>
        <text x={g1 + 30} y={300} fontFamily={F.sans} fontWeight={600} fontSize={24} fill={C.good} opacity={ramp(frame, cue(3) + 30, cue(3) + 42)}>
          hợp lệ, giữ lại
        </text>
      </svg>
      <Fade at={cue(3) + 90} style={{ position: 'absolute', bottom: 10, left: 0 }}>
        <Body size={26} color={C.ink2}>
          Ví dụ dùng <Code>clean_issue</Code> ở Cleaner và <Code>scope_reason</Code> ở Modeler.
        </Body>
      </Fade>
    </div>
  );
};
