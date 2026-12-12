import React from 'react';
import { useCurrentFrame } from 'remotion';
import { normCdf, normPdf, ramp } from '../kit';
import { C, F, vn } from '../theme';

/** Nghịch đảo Φ bằng chia đôi (đủ chính xác cho hình vẽ) */
export const invNorm = (p: number) => {
  let lo = -8;
  let hi = 8;
  for (let i = 0; i < 60; i++) {
    const m = (lo + hi) / 2;
    if (normCdf(m) < p) lo = m;
    else hi = m;
  }
  return (lo + hi) / 2;
};

export const SD_TOTAL = 3.6;
/** Trung bình mô phỏng sao cho tỷ lệ đạt từ 24 điểm khớp số thật */
export const meanForShare = (shareGe24: number) => 24 - SD_TOTAL * invNorm(1 - shareGe24);

/** Thước điểm 0–30 kèm đường phân phối mô phỏng; phần ≥ 24 tô đất nung */
export const DistRuler: React.FC<{
  x: number;
  y: number;
  w: number;
  h: number;
  mean: number;
  drawAt: number;
  shadeAt: number;
  label: string;
  share: number;
}> = ({ x, y, w, h, mean, drawAt, shadeAt, label, share }) => {
  const frame = useCurrentFrame();
  const sx = (v: number) => x + (v / 30) * w;
  const peak = normPdf(mean, mean, SD_TOTAL);
  const sy = (d: number) => y - (d / peak) * h;
  const pts: string[] = [];
  const shade: string[] = [`M ${sx(24)} ${y}`];
  for (let v = 0; v <= 30.001; v += 0.1) {
    const d = normPdf(v, mean, SD_TOTAL);
    pts.push(`${pts.length ? 'L' : 'M'} ${sx(v).toFixed(1)} ${sy(d).toFixed(1)}`);
    if (v >= 24) shade.push(`L ${sx(v).toFixed(1)} ${sy(d).toFixed(1)}`);
  }
  shade.push(`L ${sx(30)} ${y} Z`);
  const pDraw = ramp(frame, drawAt, drawAt + 30);
  const pShade = ramp(frame, shadeAt, shadeAt + 18);
  return (
    <g>
      <line x1={x} y1={y} x2={x + w} y2={y} stroke={C.ink} strokeWidth={2} opacity={pDraw > 0 ? 1 : 0} />
      {[0, 5, 10, 15, 20, 24, 25, 30].map((t) => (
        <g key={t} opacity={pDraw}>
          <line x1={sx(t)} y1={y} x2={sx(t)} y2={y + 10} stroke={t === 24 ? C.accent : C.ink} strokeWidth={t === 24 ? 2.5 : 1.5} />
          {t !== 24 ? (
            <text x={sx(t)} y={y + 36} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.ink2}>
              {t}
            </text>
          ) : null}
        </g>
      ))}
      <path d={pts.join(' ')} fill="none" stroke={C.ink} strokeWidth={2} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - pDraw} opacity={pDraw > 0 ? 1 : 0} />
      <path d={shade.join(' ')} fill={C.accent} opacity={0.85 * pShade} />
      <text x={x - 28} y={y - 8} textAnchor="end" fontFamily={F.serif} fontWeight={600} fontSize={40} fill={C.ink} opacity={pDraw}>
        {label}
      </text>
      <text x={x + w + 30} y={y - 8} fontFamily={F.mono} fontSize={40} fontWeight={700} fill={C.accent} opacity={pShade}>
        {vn(share * pShade, 1)}%
      </text>
    </g>
  );
};

/** Hộp module có nhãn, dùng cho sơ đồ kiến trúc */
export const Node: React.FC<{ x: number; y: number; w: number; h: number; title: string; sub?: string; on: number; hot?: boolean }> = ({
  x,
  y,
  w,
  h,
  title,
  sub,
  on,
  hot,
}) => (
  <g opacity={on}>
    <rect x={x} y={y} width={w} height={h} rx={16} fill={hot ? C.card : C.paper} stroke={hot ? C.accent : C.ink} strokeWidth={hot ? 2.5 : 1.6} />
    <text x={x + w / 2} y={y + (sub ? h / 2 - 4 : h / 2 + 10)} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={28} fill={C.ink}>
      {title}
    </text>
    {sub ? (
      <text x={x + w / 2} y={y + h / 2 + 28} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
        {sub}
      </text>
    ) : null}
  </g>
);

/** Ống trụ lưu trữ */
export const Store: React.FC<{ x: number; y: number; w: number; label: string; on: number }> = ({ x, y, w, label, on }) => {
  const h = 54;
  const e = 9;
  return (
    <g opacity={on}>
      <path d={`M ${x} ${y + e} L ${x} ${y + h} A ${w / 2} ${e} 0 0 0 ${x + w} ${y + h} L ${x + w} ${y + e}`} fill={C.parchment} stroke={C.ink} strokeWidth={1.4} />
      <ellipse cx={x + w / 2} cy={y + e} rx={w / 2} ry={e} fill={C.card} stroke={C.ink} strokeWidth={1.4} />
      <text x={x + w / 2} y={y + h + 34} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
        {label}
      </text>
    </g>
  );
};

/** Vạch tích / dấu X vẽ tay */
export const Tick: React.FC<{ x: number; y: number; s?: number; p: number; color?: string }> = ({ x, y, s = 26, p, color = C.good }) => (
  <path
    d={`M ${x - s / 2} ${y} L ${x - s / 8} ${y + s / 2.6} L ${x + s / 2} ${y - s / 2.4}`}
    stroke={color}
    strokeWidth={4}
    fill="none"
    strokeLinecap="round"
    strokeLinejoin="round"
    pathLength={1}
    strokeDasharray="1 1"
    strokeDashoffset={1 - p}
    opacity={p > 0 ? 1 : 0}
  />
);
export const Cross: React.FC<{ x: number; y: number; s?: number; p: number; color?: string }> = ({ x, y, s = 24, p, color = C.bad }) => (
  <g opacity={p > 0 ? 1 : 0} stroke={color} strokeWidth={4} strokeLinecap="round">
    <line x1={x - s / 2} y1={y - s / 2} x2={x - s / 2 + s * Math.min(1, p * 2)} y2={y - s / 2 + s * Math.min(1, p * 2)} />
    {p > 0.5 ? <line x1={x + s / 2} y1={y - s / 2} x2={x + s / 2 - s * (p - 0.5) * 2} y2={y - s / 2 + s * (p - 0.5) * 2} /> : null}
  </g>
);

/** Bộ sinh số giả ngẫu nhiên có seed, để hình mô phỏng ổn định giữa các frame */
export const rng = (seed: number) => {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
};
export const gauss = (r: () => number) => {
  const u = Math.max(1e-9, r());
  const v = r();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
};

export const Minh: React.FC<{ children?: React.ReactNode; style?: React.CSSProperties }> = ({ children = 'minh họa', style }) => (
  <span style={{ fontFamily: F.mono, fontSize: 17, color: C.ink3, border: `1px dashed ${C.hair}`, borderRadius: 6, padding: '2px 8px', ...style }}>{children}</span>
);
