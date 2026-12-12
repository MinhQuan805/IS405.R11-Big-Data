import katex from 'katex';
import 'katex/dist/katex.min.css';
import React, { createContext, useContext, useId, useMemo } from 'react';
import { interpolate, useCurrentFrame } from 'remotion';
import { C, EASE_OUT, F, FPS, shadow, vn } from './theme';

/* ---------- Thời gian theo câu thoại ---------- */

export type SceneTiming = {
  /** frame cục bộ (trong cảnh) khi câu thứ i bắt đầu */
  cue: (i: number) => number;
  /** frame cục bộ khi câu thứ i kết thúc */
  end: (i: number) => number;
  dur: number;
  /** chiều rộng sân khấu chính (nhỏ hơn khi có cột thẻ thuật ngữ) */
  stageW: number;
};

export const SceneCtx = createContext<SceneTiming>({ cue: () => 0, end: () => 0, dur: 1, stageW: 1728 });
export const useScene = () => useContext(SceneCtx);

/** 0 → 1 với easing power3.out, bắt đầu tại `at`, kéo dài `len` frame */
export const useAppear = (at: number, len = 16) => {
  const f = useCurrentFrame();
  return interpolate(f, [at, at + len], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: EASE_OUT });
};

export const ramp = (f: number, a: number, b: number, from = 0, to = 1) =>
  interpolate(f, [a, b], [from, to], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: EASE_OUT });

export const sec = (s: number) => Math.round(s * FPS);

/* ---------- Khối chuyển động cơ bản ---------- */

export const Fade: React.FC<{ at: number; y?: number; x?: number; len?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({
  at,
  y = 16,
  x = 0,
  len = 16,
  style,
  children,
}) => {
  const p = useAppear(at, len);
  return (
    <div style={{ opacity: p, transform: `translate(${(1 - p) * x}px, ${(1 - p) * y}px)`, ...style }}>{children}</div>
  );
};

/** Đường SVG tự vẽ ra */
export const Draw: React.FC<{ d: string; at: number; len?: number; stroke?: string; width?: number; dash?: string; fill?: string; opacity?: number }> = ({
  d,
  at,
  len = 24,
  stroke = C.ink,
  width = 2,
  dash,
  fill = 'none',
  opacity = 1,
}) => {
  const f = useCurrentFrame();
  const p = ramp(f, at, at + len);
  if (dash) {
    return <path d={d} stroke={stroke} strokeWidth={width} fill={fill} strokeDasharray={dash} opacity={opacity * (p > 0 ? Math.min(1, p * 3) : 0)} />;
  }
  return (
    <path
      d={d}
      stroke={stroke}
      strokeWidth={width}
      fill={fill}
      pathLength={1}
      strokeDasharray="1 1"
      strokeDashoffset={1 - p}
      strokeLinecap="round"
      strokeLinejoin="round"
      opacity={p > 0 ? opacity : 0}
    />
  );
};

export const CountUp: React.FC<{ to: number; at: number; len?: number; digits?: number; suffix?: string; prefix?: string; from?: number }> = ({
  to,
  at,
  len = 30,
  digits = 0,
  suffix = '',
  prefix = '',
  from = 0,
}) => {
  const f = useCurrentFrame();
  const v = ramp(f, at, at + len, from, to);
  return (
    <span style={{ fontVariantNumeric: 'tabular-nums' }}>
      {prefix}
      {vn(v, digits)}
      {suffix}
    </span>
  );
};

/* ---------- Chữ ---------- */

export const Eyebrow: React.FC<{ children: React.ReactNode; color?: string; style?: React.CSSProperties }> = ({ children, color = C.ink2, style }) => (
  <div style={{ fontFamily: F.mono, fontSize: 22, letterSpacing: 0.4, color, ...style }}>{children}</div>
);

export const Title: React.FC<{ children: React.ReactNode; size?: number; style?: React.CSSProperties }> = ({ children, size = 64, style }) => (
  <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: size, lineHeight: 1.08, letterSpacing: -0.8, color: C.ink, ...style }}>{children}</div>
);

export const Body: React.FC<{ children: React.ReactNode; size?: number; color?: string; style?: React.CSSProperties }> = ({
  children,
  size = 32,
  color = C.ink,
  style,
}) => <div style={{ fontFamily: F.sans, fontWeight: 500, fontSize: size, lineHeight: 1.35, color, ...style }}>{children}</div>;

export const Em: React.FC<{ children: React.ReactNode; color?: string }> = ({ children, color = C.accent }) => (
  <span style={{ fontFamily: F.serifItalic, fontStyle: 'italic', fontWeight: 600, color }}>{children}</span>
);

export const Code: React.FC<{ children: React.ReactNode; color?: string; bg?: string; size?: number }> = ({ children, color = C.ink, bg = C.parchment, size }) => (
  <span style={{ fontFamily: F.mono, fontWeight: 500, fontSize: size ?? '0.82em', color, background: bg, padding: '0.08em 0.38em', borderRadius: 6 }}>{children}</span>
);

export const Chip: React.FC<{ children: React.ReactNode; color?: string; bg?: string; border?: string; size?: number; style?: React.CSSProperties }> = ({
  children,
  color = C.ink,
  bg = C.card,
  border = C.hair,
  size = 24,
  style,
}) => (
  <div
    style={{
      fontFamily: F.mono,
      fontWeight: 500,
      fontSize: size,
      color,
      background: bg,
      border: `1.5px solid ${border}`,
      borderRadius: 10,
      padding: '8px 14px',
      whiteSpace: 'nowrap',
      ...style,
    }}
  >
    {children}
  </div>
);

export const Card: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({ children, style }) => (
  <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 20, boxShadow: shadow, ...style }}>{children}</div>
);

export const Tag: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <span style={{ fontFamily: F.mono, fontSize: 18, color: C.ink2, border: `1px dashed ${C.hair}`, borderRadius: 6, padding: '2px 8px' }}>{children}</span>
);

/* ---------- Công thức (KaTeX) ---------- */

/**
 * Viết nhóm cần tô bằng \g{tên}{...}. `on` là danh sách nhóm đang sáng; khi có nhóm sáng, phần còn lại mờ xuống.
 */
export const Formula: React.FC<{ tex: string; size?: number; on?: string[]; colors?: Record<string, string>; display?: boolean; style?: React.CSSProperties }> = ({
  tex,
  size = 40,
  on = [],
  colors = {},
  display = true,
  style,
}) => {
  const html = useMemo(() => {
    const src = tex.replace(/\\g\{([a-z0-9]+)\}/g, '\\htmlClass{g-$1}');
    return katex.renderToString(src, { displayMode: display, throwOnError: false, trust: true, strict: false, output: 'html' });
  }, [tex, display]);
  const fx = 'fx' + useId().replace(/[^a-zA-Z0-9]/g, '');
  const dim = on.length > 0;
  const css = [
    dim ? `.${fx} .katex-html{color:${C.ink3};}` : '',
    ...on.map((g) => `.${fx} .g-${g}{color:${colors[g] ?? C.accent};}`),
    ...Object.entries(colors)
      .filter(([g]) => !on.includes(g) && !dim)
      .map(([g, c]) => `.${fx} .g-${g}{color:${c};}`),
    `.${fx} .katex{font-size:1em;} .${fx} .katex-display{margin:0;}`,
  ].join('\n');
  return (
    <div className={fx} style={{ fontSize: size, color: C.ink, ...style }}>
      <style>{css}</style>
      <div dangerouslySetInnerHTML={{ __html: html }} />
    </div>
  );
};

/* ---------- Biểu đồ ---------- */

export type Bar = { label: string; value: number; color?: string; note?: string };

/** Cột ngang, thang tuyến tính từ 0 đến max */
export const HBars: React.FC<{
  bars: Bar[];
  at: number;
  stagger?: number;
  width: number;
  max?: number;
  rowH?: number;
  labelW?: number;
  fmt?: (v: number) => string;
  mono?: boolean;
}> = ({ bars, at, stagger = 6, width, max, rowH = 58, labelW = 320, fmt = (v) => vn(v), mono = false }) => {
  const f = useCurrentFrame();
  const m = max ?? Math.max(...bars.map((b) => b.value));
  const barW = width - labelW - 170;
  return (
    <div style={{ width }}>
      {bars.map((b, i) => {
        const p = ramp(f, at + i * stagger, at + i * stagger + 22);
        return (
          <div key={b.label} style={{ display: 'flex', alignItems: 'center', height: rowH, opacity: Math.min(1, p * 2) }}>
            <div style={{ width: labelW, fontFamily: mono ? F.mono : F.sans, fontSize: mono ? 22 : 25, color: C.ink, fontWeight: 500, paddingRight: 18, textAlign: 'right' }}>
              {b.label}
            </div>
            <div style={{ width: barW, height: rowH * 0.56, position: 'relative' }}>
              <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: Math.max(2, (b.value / m) * barW * p), background: b.color ?? C.ink, borderRadius: 4 }} />
            </div>
            <div style={{ width: 170, paddingLeft: 14, fontFamily: F.mono, fontSize: 23, color: b.color ?? C.ink, fontVariantNumeric: 'tabular-nums' }}>
              {fmt(b.value * Math.min(1, p * 1.05))}
              {b.note ? <span style={{ color: C.ink3, fontSize: 18 }}> {b.note}</span> : null}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** Mũi tên đơn giản */
export const Arrow: React.FC<{ x1: number; y1: number; x2: number; y2: number; at: number; color?: string; width?: number; len?: number }> = ({
  x1,
  y1,
  x2,
  y2,
  at,
  color = C.ink,
  width = 2,
  len = 16,
}) => {
  const f = useCurrentFrame();
  const p = ramp(f, at, at + len);
  const a = Math.atan2(y2 - y1, x2 - x1);
  const ex = x1 + (x2 - x1) * p;
  const ey = y1 + (y2 - y1) * p;
  const h = 12;
  return (
    <g opacity={p > 0 ? 1 : 0}>
      <line x1={x1} y1={y1} x2={ex} y2={ey} stroke={color} strokeWidth={width} strokeLinecap="round" />
      {p > 0.95 ? (
        <path
          d={`M ${x2 - h * Math.cos(a - 0.45)} ${y2 - h * Math.sin(a - 0.45)} L ${x2} ${y2} L ${x2 - h * Math.cos(a + 0.45)} ${y2 - h * Math.sin(a + 0.45)}`}
          stroke={color}
          strokeWidth={width}
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      ) : null}
    </g>
  );
};

/** Hàm phân phối chuẩn */
export const normPdf = (x: number, mu: number, s: number) => Math.exp(-0.5 * ((x - mu) / s) ** 2) / (s * Math.sqrt(2 * Math.PI));
export const normCdf = (z: number) => {
  // Abramowitz–Stegun 7.1.26
  const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t) * Math.exp(-(z * z) / 2);
  return z >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y);
};
console.assert(Math.abs(normCdf(1) - 0.8413) < 1e-3 && Math.abs(normCdf(-1) - 0.1587) < 1e-3, 'normCdf');
