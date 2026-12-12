import React from 'react';
import { useCurrentFrame } from 'remotion';
import data from '../../../data/video-data.json';
import { Body, Chip, Code, Em, Eyebrow, Fade, Formula, normCdf, normPdf, ramp, Title, useScene } from '../kit';
import { C, F, vn } from '../theme';
import { gauss, Minh, rng } from './common';

type Feat = { name: string; group: string; verdict: string; add: number[]; drop: number[] };
const FEATS = data.features as Feat[];

/* ---------------- Chương 7: kiểm nghiệm đặc trưng ---------------- */

export const C07Oot: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const years = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025];
  const targets = [2019, 2020, 2021, 2022, 2023, 2024, 2025];
  const cw = Math.min(104, (stageW - 220) / years.length);
  const ch = 52;
  const x0 = 200;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={44}>Chấm điểm đúng cách: chỉ học từ quá khứ</Title>
      </Fade>
      <svg width={stageW} height={640} style={{ position: 'absolute', top: 100 }}>
        {years.map((y, j) => (
          <text key={y} x={x0 + j * cw + cw / 2} y={30} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={ramp(f, cue(1), cue(1) + 12)}>
            {y}
          </text>
        ))}
        {targets.map((t, i) => {
          const at = cue(1) + 10 + i * 8;
          const hold = t >= 2024;
          const p = ramp(f, at, at + 14);
          const hl = hold ? ramp(f, cue(4), cue(4) + 14) : ramp(f, cue(3), cue(3) + 14);
          const y = 50 + i * (ch + 14);
          return (
            <g key={t} opacity={p}>
              <text x={x0 - 20} y={y + ch / 2 + 7} textAnchor="end" fontFamily={F.mono} fontSize={20} fill={hold ? C.accent : C.ink}>
                dự báo {t}
              </text>
              {years.map((yy, j) => {
                const train = yy < t && yy >= 2018;
                const test = yy === t;
                return (
                  <rect
                    key={yy}
                    x={x0 + j * cw + 3}
                    y={y}
                    width={cw - 6}
                    height={ch}
                    rx={6}
                    fill={test ? (hold ? C.accent : C.blue) : train ? C.ink : 'transparent'}
                    opacity={test ? 1 : train ? 0.78 : 1}
                    stroke={test || train ? 'none' : C.line}
                  />
                );
              })}
              <rect x={x0 - 190} y={y - 4} width={190 + years.length * cw} height={ch + 8} rx={10} fill="none" stroke={hold ? C.accent : C.blue} strokeWidth={2} opacity={hl} />
            </g>
          );
        })}
        <g opacity={ramp(f, cue(1) + 60, cue(1) + 76)} fontFamily={F.sans} fontSize={19}>
          <rect x={x0} y={540} width={22} height={22} fill={C.ink} opacity={0.78} />
          <text x={x0 + 32} y={558} fill={C.ink2}>
            năm huấn luyện
          </text>
          <rect x={x0 + 220} y={540} width={22} height={22} fill={C.blue} />
          <text x={x0 + 252} y={558} fill={C.ink2}>
            năm phát triển
          </text>
          <rect x={x0 + 440} y={540} width={22} height={22} fill={C.accent} />
          <text x={x0 + 472} y={558} fill={C.ink2}>
            holdout, mở một lần
          </text>
        </g>
      </svg>
    </div>
  );
};

/** Đám điểm mô phỏng có tương quan hạng xấp xỉ rho */
const scatter = (rho: number, seed: number, n = 180) => {
  const r = rng(seed);
  return Array.from({ length: n }, () => {
    const a = gauss(r);
    const b = rho * a + Math.sqrt(1 - rho * rho) * gauss(r);
    return [normCdf(a), normCdf(b)];
  });
};

export const C07Spearman: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const left = scatter(0.77, 3);
  const right = scatter(-0.07, 11);
  const S = 400;
  const Plot: React.FC<{ pts: number[][]; x: number; at: number; title: string; rho: string; hot?: boolean }> = ({ pts, x, at, title, rho, hot }) => {
    const p = ramp(f, at, at + 30);
    return (
      <g transform={`translate(${x},60)`} opacity={p > 0 ? 1 : 0}>
        <rect x={0} y={0} width={S} height={S} fill="none" stroke={C.line} />
        {pts.slice(0, Math.round(pts.length * p)).map(([a, b], i) => (
          <circle key={i} cx={a * S} cy={S - b * S} r={4} fill={hot ? C.accent : C.ink} opacity={0.65} />
        ))}
        <text x={S / 2} y={S + 36} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
          school_mean_lag1
        </text>
        <text x={-14} y={S / 2} textAnchor="middle" fontFamily={F.sans} fontSize={20} fill={C.ink2} transform={`rotate(-90 ${-14} ${S / 2})`}>
          {title}
        </text>
        <text x={S / 2} y={-18} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={30} fill={hot ? C.accent : C.ink}>
          ρ = {rho}
        </text>
      </g>
    );
  };
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Spearman: tương quan theo thứ hạng, từ −1 đến 1</Eyebrow>
      </Fade>
      <Fade at={cue(2)} style={{ marginTop: 14 }}>
        <Formula size={32} tex={String.raw`\text{phần dư} = \text{nhãn năm nay} - \text{nhãn năm ngoái}`} />
      </Fade>
      <svg width={stageW} height={560} style={{ position: 'absolute', top: 120 }}>
        <Plot pts={left} x={60} at={cue(3)} title="nhãn" rho="0,752" />
        <Plot pts={right} x={60 + S + 140} at={cue(3) + 40} title="phần dư" rho="−0,067" hot />
      </svg>
      <Fade at={cue(4)} style={{ position: 'absolute', bottom: 0, width: stageW - 40 }}>
        <Body size={24} color={C.ink2}>
          Trường tốt thì khó vào, nhưng điều đó <b style={{ color: C.ink }}>đã có</b> trong phân vị năm ngoái.
        </Body>
      </Fade>
      <div style={{ position: 'absolute', right: 40, top: 130 }}>
        <Minh>đám điểm mô phỏng theo ρ thật</Minh>
      </div>
    </div>
  );
};

export const C07Bootstrap: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const part2 = ramp(f, cue(4), cue(4) + 16);
  const cf = FEATS.find((x) => x.name === 'cutoff_floor_lag1')!;
  const step2 = (data.selection_steps as { gain?: number; ci_low?: number; ci_high?: number }[])[2];
  const W = stageW - 120;
  const lo = -0.003;
  const hi = 0.009;
  const sx = (v: number) => 60 + ((v - lo) / (hi - lo)) * W;
  const dist = (mean: number, l: number, h: number, seed: number) => {
    const r = rng(seed);
    const sd = (h - l) / 3.92;
    return Array.from({ length: 500 }, () => mean + sd * gauss(r));
  };
  const rows = [
    { name: 'cutoff_floor_lag1', d: dist(cf.add[0], cf.add[1], cf.add[2], 5), ci: [cf.add[1], cf.add[2]], g: cf.add[0], y: 230, good: true },
    { name: 'school_major_city (vòng 2)', d: dist(step2.gain!, step2.ci_low!, step2.ci_high!, 9), ci: [step2.ci_low!, step2.ci_high!], g: step2.gain!, y: 470, good: false },
  ];
  const nShown = Math.round(500 * ramp(f, cue(5), cue(5) + 90));
  const ciOn = ramp(f, cue(7), cue(7) + 16);
  const bin = (hi - lo) / 90;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: 1 - part2, position: 'absolute', inset: 0 }}>
        <Fade at={cue(0)}>
          <Title size={44}>Nhìn đặc trưng từ hai phía</Title>
        </Fade>
        {[
          { at: cue(1), t: 'Thêm một', a: 'lag-1', b: 'lag-1 + X' },
          { at: cue(2), t: 'Bỏ một', a: 'mọi đặc trưng − X', b: 'mọi đặc trưng' },
        ].map((r, i) => (
          <Fade key={r.t} at={r.at} style={{ position: 'absolute', top: 130 + i * 170, left: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
              <div style={{ width: 190, fontFamily: F.serif, fontWeight: 600, fontSize: 36 }}>{r.t}</div>
              <Chip size={24}>{r.a}</Chip>
              <span style={{ fontFamily: F.sans, fontSize: 26, color: C.ink2 }}>so với</span>
              <Chip size={24} border={C.accent} color={C.accent}>
                {r.b}
              </Chip>
            </div>
          </Fade>
        ))}
        <Fade at={cue(3)} style={{ position: 'absolute', top: 500, left: 0 }}>
          <Formula size={38} tex={String.raw`\text{gain} = \mathrm{RMSE}_{\text{không có }X} - \mathrm{RMSE}_{\text{có }X} \quad (>0:\ \text{có ích})`} />
        </Fade>
      </div>
      <div style={{ opacity: part2, position: 'absolute', inset: 0 }}>
        <Eyebrow>Bootstrap theo cụm trường · 500 lần bốc lại</Eyebrow>
        <svg width={stageW} height={700} style={{ position: 'absolute', top: 30 }}>
          <line x1={sx(0)} y1={70} x2={sx(0)} y2={640} stroke={C.ink} strokeDasharray="5 6" />
          <text x={sx(0)} y={60} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.ink}>
            0
          </text>
          {rows.map((r) => {
            const counts: Record<number, number> = {};
            return (
              <g key={r.name}>
                <text x={60} y={r.y - 130} fontFamily={F.mono} fontSize={22} fill={C.ink}>
                  {r.name}
                </text>
                <line x1={60} y1={r.y} x2={60 + W} y2={r.y} stroke={C.ink} strokeWidth={1.5} />
                {r.d.slice(0, nShown).map((v, i) => {
                  const b = Math.round((v - lo) / bin);
                  counts[b] = (counts[b] ?? 0) + 1;
                  return <circle key={i} cx={sx(lo + b * bin)} cy={r.y - 5 - (counts[b] - 1) * 2.4} r={2.2} fill={r.good ? C.ink : C.grey} />;
                })}
                <g opacity={ciOn}>
                  <rect x={sx(r.ci[0])} y={r.y + 14} width={sx(r.ci[1]) - sx(r.ci[0])} height={12} rx={6} fill={r.good ? C.good : C.bad} />
                  <text x={60} y={r.y + 50} fontFamily={F.mono} fontSize={21} fill={r.good ? C.good : C.bad}>
                    {vn(r.g, 4)} [{vn(r.ci[0], 4)}; {vn(r.ci[1], 4)}] {r.good ? '→ chắc chắn > 0' : '→ chứa 0, chưa biết'}
                  </text>
                </g>
              </g>
            );
          })}
        </svg>
        <Fade at={cue(6)} style={{ position: 'absolute', right: 40, top: 0 }}>
          <Chip size={20}>bốc trường, không bốc từng chương trình</Chip>
        </Fade>
      </div>
    </div>
  );
};

export const C07Seeds: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const sc = data.seed_check as Record<string, number | string>[];
  const lo = 0.166;
  const hi = 0.186;
  const W = 1150;
  const sx = (v: number) => 260 + ((v - lo) / (hi - lo)) * W;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>
          Cái bẫy: ngẫu nhiên của <Em>chính LightGBM</Em>
        </Title>
      </Fade>
      <svg width={1728} height={420} style={{ position: 'absolute', top: 140 }}>
        <line x1={260} y1={340} x2={260 + W} y2={340} stroke={C.ink} strokeWidth={1.5} opacity={ramp(f, cue(1), cue(1) + 12)} />
        {[0.168, 0.172, 0.176, 0.18, 0.184].map((t) => (
          <text key={t} x={sx(t)} y={374} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={ramp(f, cue(1), cue(1) + 12)}>
            {vn(t, 3)}
          </text>
        ))}
        {sc.map((s, i) => {
          const y = 90 + i * 140;
          const mn = s['RMSE từng seed: min'] as number;
          const mx = s['RMSE từng seed: max'] as number;
          const p = ramp(f, cue(1) + i * 20, cue(1) + i * 20 + 30);
          return (
            <g key={i} opacity={p > 0 ? 1 : 0}>
              <text x={240} y={y + 8} textAnchor="end" fontFamily={F.sans} fontSize={24}>
                mô hình {s['mô hình'] as string}
              </text>
              <line x1={sx(mn)} y1={y} x2={sx(mn) + (sx(mx) - sx(mn)) * p} y2={y} stroke={C.accent} strokeWidth={12} strokeLinecap="round" />
              <text x={sx(mx) + 24} y={y + 8} fontFamily={F.mono} fontSize={20} fill={C.accent} opacity={p}>
                {vn(mn, 4)} → {vn(mx, 4)}
              </text>
            </g>
          );
        })}
      </svg>
      <Fade at={cue(2)} style={{ position: 'absolute', top: 560, left: 0 }}>
        <Body size={26}>Lệch do seed ≈ tác dụng của nhiều đặc trưng.</Body>
      </Fade>
      <Fade at={cue(3)} style={{ position: 'absolute', top: 630, left: 0, display: 'flex', gap: 12, alignItems: 'center' }}>
        {[1, 2, 3, 4, 5].map((k) => (
          <Chip key={k} size={22}>
            seed {k}
          </Chip>
        ))}
        <span style={{ fontFamily: F.sans, fontSize: 26, marginLeft: 10 }}>
          → lấy <b>trung bình</b> 5 mô hình
        </span>
      </Fade>
    </div>
  );
};

const VCOL: Record<string, string> = {
  'đóng góp riêng': '#4F7A4A',
  'có tín hiệu, trùng lặp': '#2F5D7C',
  'gây hại': '#A23B2A',
  'không đo được tác dụng': '#B9B2A6',
};

export const C07Verdicts: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const order = ['đóng góp riêng', 'có tín hiệu, trùng lặp', 'gây hại', 'không đo được tác dụng'];
  const rules = [
    { t: 'đóng góp riêng', r: 'cận dưới CI bỏ-một > 0' },
    { t: 'gây hại', r: 'cận trên CI bỏ-một hoặc thêm-một < 0' },
    { t: 'có tín hiệu, trùng lặp', r: 'cận dưới CI thêm-một > 0' },
    { t: 'không đo được tác dụng', r: 'còn lại' },
  ];
  const sort = ramp(f, cue(5), cue(5) + 40);
  const note = ramp(f, cue(6), cue(6) + 16);
  const cols = order.map((v) => FEATS.filter((x) => x.verdict === v));
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: 1 - sort * 0.0 }}>
        {rules.map((r, i) => (
          <div key={r.t} style={{ display: 'flex', alignItems: 'center', gap: 18, marginBottom: 10, opacity: ramp(f, cue(i + 1), cue(i + 1) + 12) }}>
            <span style={{ fontFamily: F.mono, fontSize: 20, color: C.ink3, width: 26 }}>{i + 1}</span>
            <span style={{ width: 16, height: 16, borderRadius: 8, background: VCOL[r.t] }} />
            <span style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 24, width: 330 }}>{r.t}</span>
            <span style={{ fontFamily: F.mono, fontSize: 21, color: C.ink2 }}>{r.r}</span>
          </div>
        ))}
      </div>
      <div style={{ position: 'absolute', top: 230, left: 0, display: 'flex', gap: 22, opacity: ramp(f, cue(5), cue(5) + 12) }}>
        {cols.map((col, ci) => (
          <div key={ci} style={{ width: ci === 2 ? 620 : 330 }}>
            <div style={{ fontFamily: F.sans, fontSize: 22, fontWeight: 700, color: VCOL[order[ci]], borderBottom: `2px solid ${VCOL[order[ci]]}`, paddingBottom: 6 }}>
              {order[ci]} · {col.length}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
              {col.map((x, k) => {
                const hot = x.name === 'score_prior_delta' && note > 0;
                return (
                  <div
                    key={x.name}
                    style={{
                      fontFamily: F.mono,
                      fontSize: 15,
                      padding: '4px 8px',
                      borderRadius: 6,
                      background: hot ? C.accent : C.card,
                      color: hot ? C.paper : C.ink,
                      border: `1px solid ${hot ? C.accent : C.line}`,
                      opacity: ramp(f, cue(5) + k * 2, cue(5) + k * 2 + 10),
                    }}
                  >
                    {x.name}
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      <div style={{ position: 'absolute', bottom: 0, left: 0, width: 1728, display: 'flex', gap: 40, opacity: note }}>
        <div style={{ background: C.card, border: `1.5px solid ${C.accent}`, borderRadius: 14, padding: '16px 22px' }}>
          <div style={{ fontFamily: F.mono, fontSize: 20, color: C.accent }}>score_prior_delta</div>
          <div style={{ fontFamily: F.sans, fontSize: 22, marginTop: 6 }}>
            bỏ đi: tệ hơn <b>{vn(FEATS.find((x) => x.name === 'score_prior_delta')!.drop[0], 4)}</b> · thêm riêng: <b style={{ color: C.bad }}>{vn(FEATS.find((x) => x.name === 'score_prior_delta')!.add[0], 4)}</b>
          </div>
        </div>
        <Fade at={cue(7)} style={{ width: 900 }}>
          <Body size={22} color={C.ink2}>
            Gần như một giá trị mỗi năm → cây chỉ thấy vài mức. Năm mới ra mức chưa gặp, cây xếp vào nhóm gần nhất: <Em>ngoại suy sai</Em>.
          </Body>
        </Fade>
      </div>
    </div>
  );
};

/* ---------------- Chương 8: mô hình và xác suất ---------------- */

export const C08Kfold: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const bars = [
    { t: 'K fold ngẫu nhiên', v: 0.1145, c: C.bad },
    { t: 'cửa sổ theo năm', v: 0.1679, c: C.ink },
  ];
  const leak = ramp(f, cue(3), cue(3) + 20);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>Thí nghiệm xác nhận cách kiểm định</Title>
      </Fade>
      <div style={{ position: 'absolute', top: 140, left: 0 }}>
        {bars.map((b, i) => {
          const p = ramp(f, cue(2) + i * 20, cue(2) + i * 20 + 24);
          return (
            <div key={b.t} style={{ display: 'flex', alignItems: 'center', gap: 20, marginBottom: 26 }}>
              <div style={{ width: 280, textAlign: 'right', fontFamily: F.sans, fontSize: 26, opacity: p }}>{b.t}</div>
              <div style={{ width: (b.v / 0.18) * 700 * p, height: 50, background: b.c, borderRadius: 4 }} />
              <div style={{ fontFamily: F.mono, fontSize: 30, fontWeight: 700, color: b.c, opacity: p }}>{vn(b.v, 4)}</div>
            </div>
          );
        })}
        <div style={{ marginLeft: 300, fontFamily: F.sans, fontSize: 24, color: C.bad, opacity: ramp(f, cue(3), cue(3) + 12) }}>RMSE thấp hơn 32%: lạc quan giả</div>
      </div>
      <svg width={1728} height={300} style={{ position: 'absolute', top: 430, opacity: leak }}>
        {[2019, 2020, 2021, 2022, 2023].map((y, i) => {
          const isTest = y === 2021;
          const isLeak = y === 2022;
          return (
            <g key={y}>
              <rect x={300 + i * 200} y={60} width={170} height={80} rx={12} fill={isTest ? C.blue : isLeak ? C.badSoft : C.card} stroke={isLeak ? C.bad : C.ink} strokeWidth={isLeak ? 2.5 : 1.3} />
              <text x={385 + i * 200} y={96} textAnchor="middle" fontFamily={F.mono} fontSize={22} fill={isTest ? C.paper : C.ink}>
                X · {y}
              </text>
              <text x={385 + i * 200} y={124} textAnchor="middle" fontFamily={F.sans} fontSize={17} fill={isTest ? C.paper : C.ink2}>
                {isTest ? 'đang chấm' : 'đã học'}
              </text>
            </g>
          );
        })}
        <path d="M 1085 60 C 1040 0, 760 0, 715 56" fill="none" stroke={C.bad} strokeWidth={2.5} />
        <text x={900} y={22} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.bad}>
          thấy tương lai
        </text>
      </svg>
    </div>
  );
};

export const C08Select: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const steps = data.selection_steps as { best?: string; gain?: number; ci_low?: number; ci_high?: number; candidates?: Record<string, number> }[];
  const r1 = steps[1];
  const r2 = steps[2];
  const tune = data.tuning_trials as { num_leaves: number; min_child_samples: number; n_estimators: number; rmse: number }[];
  const showTune = ramp(f, cue(6), cue(6) + 16);
  const Round: React.FC<{ s: typeof r1; at: number; x: number; ok: boolean; title: string }> = ({ s, at, x, ok, title }) => {
    const cands = Object.entries(s.candidates!).sort((a, b) => b[1] - a[1]);
    const sc = (v: number) => Math.max(-1, Math.min(1, v / 0.008));
    return (
      <div style={{ position: 'absolute', left: x, top: 170, width: 700, opacity: ramp(f, at, at + 14) }}>
        <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 26 }}>{title}</div>
        {cands.map(([n, g]) => {
          const best = n === s.best;
          const w = sc(g) * 180;
          return (
            <div key={n} style={{ display: 'flex', alignItems: 'center', height: 40 }}>
              <div style={{ width: 260, fontFamily: F.mono, fontSize: 17, textAlign: 'right', paddingRight: 14, color: best ? (ok ? C.good : C.ink) : C.ink2, fontWeight: best ? 700 : 400 }}>{n}</div>
              <div style={{ width: 360, position: 'relative', height: 22 }}>
                <div style={{ position: 'absolute', left: 180, top: -6, bottom: -6, width: 1.5, background: C.ink }} />
                <div style={{ position: 'absolute', top: 0, height: 22, left: w >= 0 ? 180 : 180 + w, width: Math.abs(w), background: g >= 0 ? (best && ok ? C.good : C.ink) : C.grey, borderRadius: 3 }} />
              </div>
              <div style={{ fontFamily: F.mono, fontSize: 16, color: C.ink2 }}>{g < -0.008 ? `${vn(g, 3)} ◂` : vn(g, 4)}</div>
            </div>
          );
        })}
        <div style={{ marginTop: 14, fontFamily: F.mono, fontSize: 19, color: ok ? C.good : C.bad }}>
          CI [{vn(s.ci_low!, 4)}; {vn(s.ci_high!, 4)}] {ok ? '> 0 → nhận' : 'chứa 0 → dừng'}
        </div>
      </div>
    );
  };
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: 1 - showTune, position: 'absolute', inset: 0 }}>
        <Fade at={cue(0)}>
          <Title size={44}>Chọn đặc trưng tiến dần</Title>
        </Fade>
        <Fade at={cue(1)} style={{ marginTop: 14 }}>
          <Body size={24} color={C.ink2}>
            Nền: <Code>prog_prior</Code>. Mỗi vòng thử từng ứng viên, chỉ nhận khi cả khoảng tin cậy của gain nằm trên 0.
          </Body>
        </Fade>
        <Round s={r1} at={cue(3)} x={0} ok title="Vòng 1" />
        <Round s={r2} at={cue(4)} x={880} ok={false} title="Vòng 2" />
        <Fade at={cue(5)} style={{ position: 'absolute', bottom: 0, left: 0, display: 'flex', gap: 14, alignItems: 'center' }}>
          <span style={{ fontFamily: F.sans, fontSize: 26 }}>Mô hình phát hành:</span>
          <Chip size={24} border={C.accent} color={C.accent}>
            prog_prior
          </Chip>
          <Chip size={24} border={C.accent} color={C.accent}>
            cutoff_floor_lag1
          </Chip>
        </Fade>
      </div>
      <div style={{ opacity: showTune, position: 'absolute', inset: 0 }}>
        <Title size={42}>Lưới siêu tham số: 18 cấu hình</Title>
        <div style={{ position: 'absolute', top: 110, left: 0 }}>
          <div style={{ display: 'flex', marginLeft: 330, gap: 8 }}>
            {[200, 400, 800].map((n) => (
              <div key={n} style={{ width: 200, textAlign: 'center', fontFamily: F.mono, fontSize: 20, color: C.ink2 }}>
                {n} cây
              </div>
            ))}
          </div>
          {[7, 15, 31].flatMap((l) =>
            [20, 80].map((m) => (
              <div key={`${l}-${m}`} style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 8 }}>
                <div style={{ width: 322, fontFamily: F.mono, fontSize: 20, textAlign: 'right', paddingRight: 10 }}>
                  {l} lá · ≥{m} mẫu/lá
                </div>
                {[200, 400, 800].map((n) => {
                  const t = tune.find((x) => x.num_leaves === l && x.min_child_samples === m && x.n_estimators === n)!;
                  const best = l === 7 && m === 80 && n === 200;
                  const k = (t.rmse - 0.173) / (0.195 - 0.173);
                  return (
                    <div
                      key={n}
                      style={{
                        width: 200,
                        height: 70,
                        borderRadius: 8,
                        background: `rgba(26,24,22,${0.08 + 0.55 * k})`,
                        outline: best ? `3px solid ${C.accent}` : 'none',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontFamily: F.mono,
                        fontSize: 21,
                        color: k > 0.6 ? C.paper : C.ink,
                        fontWeight: best ? 700 : 400,
                      }}
                    >
                      {vn(t.rmse, 4)}
                    </div>
                  );
                })}
              </div>
            )),
          )}
        </div>
        <div style={{ position: 'absolute', right: 0, top: 200, width: 420 }}>
          <Body size={24} color={C.ink2}>
            RMSE trên năm phát triển, càng nhạt càng tốt. Đòi <b style={{ color: C.ink }}>≥ 80 mẫu mỗi lá</b> quan trọng hơn số lá hay số cây.
          </Body>
        </div>
      </div>
    </div>
  );
};

export const C08Delta: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const on = f >= cue(3) ? ['f'] : f >= cue(2) ? ['lag', 'f'] : f >= cue(1) ? ['f'] : [];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Phiên bản 5.2</Eyebrow>
        <Title size={50} style={{ marginTop: 8 }}>
          Học <Em>phần thay đổi</Em>, không học thẳng mức
        </Title>
      </Fade>
      <Fade at={cue(1)} style={{ position: 'absolute', top: 230, left: 0 }}>
        <Formula
          size={66}
          on={on}
          colors={{ lag: C.blue, f: C.accent }}
          tex={String.raw`\hat r_{t} \;=\; \g{lag}{r_{t-1}} \;+\; \g{f}{\hat f(x)}`}
        />
      </Fade>
      <div style={{ position: 'absolute', top: 400, left: 0, display: 'flex', gap: 40 }}>
        <Fade at={cue(1)}>
          <Chip size={24} border={C.accent} color={C.accent}>
            f̂(x): năm nay lệch bao nhiêu so với năm ngoái
          </Chip>
        </Fade>
        <Fade at={cue(2)}>
          <Chip size={24} border={C.blue} color={C.blue}>
            r(t−1): phân vị năm ngoái
          </Chip>
        </Fade>
      </div>
      <Fade at={cue(3)} style={{ position: 'absolute', top: 540, left: 0 }}>
        <Formula size={44} tex={String.raw`\hat f \equiv 0 \;\Rightarrow\; \hat r_t = r_{t-1} \;=\; \text{lag-1}`} />
      </Fade>
    </div>
  );
};

const logit = (p: number) => Math.log(p / (1 - p));

export const C08Logit: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const W = stageW - 140;
  const x0 = 70;
  // trục p từ −0,06 đến 0,14
  const pl = -0.06;
  const ph = 0.14;
  const sx = (p: number) => x0 + ((p - pl) / (ph - pl)) * W;
  const mu = 0.02;
  const sd = 0.025;
  const bell1: string[] = [];
  const spill: string[] = [`M ${sx(pl)} 300`];
  for (let p = pl; p <= ph + 1e-9; p += 0.001) {
    const y = 300 - (normPdf(p, mu, sd) / normPdf(mu, mu, sd)) * 200;
    bell1.push(`${bell1.length ? 'L' : 'M'} ${sx(p).toFixed(1)} ${y.toFixed(1)}`);
    if (p <= 0) spill.push(`L ${sx(p).toFixed(1)} ${y.toFixed(1)}`);
  }
  spill.push(`L ${sx(0)} 300 Z`);
  // logit-chuẩn: m = logit(0,02), s = 0,6
  const m = logit(0.02);
  const s = 0.6;
  const dens = (p: number) => (p <= 0 || p >= 1 ? 0 : normPdf(logit(p), m, s) / (p * (1 - p)));
  let mx = 0;
  for (let p = 0.0005; p < ph; p += 0.0005) mx = Math.max(mx, dens(p));
  const bell2: string[] = [`M ${sx(0)} 620`];
  for (let p = 0.0005; p <= ph; p += 0.0005) bell2.push(`L ${sx(p).toFixed(1)} ${(620 - (dens(p) / mx) * 200).toFixed(1)}`);
  const p1 = ramp(f, cue(1), cue(1) + 30);
  const p2 = ramp(f, cue(3), cue(3) + 36);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(2)} style={{ position: 'absolute', right: 40, top: 0 }}>
        <Formula size={40} tex={String.raw`\operatorname{logit}(r) = \ln\frac{r}{1-r}`} />
      </Fade>
      <Fade at={cue(0)}>
        <Eyebrow>Phân vị nằm trong [0; 1], phân phối chuẩn thì không</Eyebrow>
      </Fade>
      <svg width={stageW} height={720} style={{ position: 'absolute', top: 40 }}>
        <rect x={sx(pl)} y={80} width={sx(0) - sx(pl)} height={560} fill={C.badSoft} opacity={0.6 * p1} />
        <text x={sx(pl) + 12} y={110} fontFamily={F.sans} fontSize={20} fill={C.bad} opacity={p1}>
          phân vị âm: vô nghĩa
        </text>
        <path d={bell1.join(' ')} fill="none" stroke={C.ink} strokeWidth={2.5} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - p1} opacity={p1 > 0 ? 1 : 0} />
        <path d={spill.join(' ')} fill={C.bad} opacity={0.7 * ramp(f, cue(1) + 30, cue(1) + 46)} />
        <line x1={x0} y1={300} x2={x0 + W} y2={300} stroke={C.ink} strokeWidth={1.5} />
        <text x={x0 + W} y={290} textAnchor="end" fontFamily={F.sans} fontSize={18} fill={C.ink2}>
          chuẩn trên thang thường
        </text>
        <g opacity={p2 > 0 ? 1 : 0}>
          <path d={bell2.join(' ')} fill="none" stroke={C.accent} strokeWidth={3} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - p2} />
          <line x1={x0} y1={620} x2={x0 + W} y2={620} stroke={C.ink} strokeWidth={1.5} />
          <text x={x0 + W} y={610} textAnchor="end" fontFamily={F.sans} fontSize={18} fill={C.accent}>
            chuẩn trên thang logit, đổi ngược lại
          </text>
        </g>
        {[-0.04, 0, 0.04, 0.08, 0.12].map((t) => (
          <g key={t}>
            <text x={sx(t)} y={330} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={C.ink2}>
              {vn(t, 2)}
            </text>
            <text x={sx(t)} y={650} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={C.ink2} opacity={p2}>
              {vn(t, 2)}
            </text>
          </g>
        ))}
      </svg>
      <Fade at={cue(4)} style={{ position: 'absolute', bottom: 0, left: 0 }}>
        <Chip size={20}>chọn trên năm phát triển: thang logit + σ chung từ sai số năm trước</Chip>
      </Fade>
    </div>
  );
};

export const C08Cqr: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const r = rng(21);
  const n = 20;
  const items = Array.from({ length: n }, (_, i) => {
    const c = 0.25 + 0.5 * r();
    const half = 0.05 + 0.04 * r();
    const err = gauss(r) * 0.09;
    return { i, lo: c - half, hi: c + half, y: c + err };
  });
  const score = items.map((it) => Math.max(it.lo - it.y, it.y - it.hi));
  const q = [...score].sort((a, b) => a - b)[Math.ceil(0.8 * n) - 1];
  const widen = ramp(f, cue(3) + 10, cue(3) + 60) * q;
  const W = stageW - 100;
  const colW = W / n;
  const sy = (v: number) => 620 - v * 560;
  const showDist = ramp(f, cue(2), cue(2) + 16);
  const inside = items.filter((it) => it.y >= it.lo - widen && it.y <= it.hi + widen).length;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Khoảng 80%: phân vị 10 → phân vị 90 · hồi quy phân vị</Eyebrow>
      </Fade>
      <svg width={stageW} height={700} style={{ position: 'absolute', top: 40 }}>
        {items.map((it, k) => {
          const x = 50 + k * colW + colW / 2;
          const p = ramp(f, cue(0) + k * 2, cue(0) + k * 2 + 14);
          const out = it.y < it.lo - widen || it.y > it.hi + widen;
          return (
            <g key={k} opacity={p}>
              <line x1={x} y1={sy(it.lo - widen)} x2={x} y2={sy(it.hi + widen)} stroke={C.ink} strokeWidth={10} strokeLinecap="round" opacity={0.25} />
              <line x1={x} y1={sy(it.lo)} x2={x} y2={sy(it.hi)} stroke={C.ink} strokeWidth={10} strokeLinecap="round" />
              {out && showDist > 0 ? (
                <line x1={x + 12} y1={sy(it.y)} x2={x + 12} y2={sy(it.y > it.hi ? it.hi + widen : it.lo - widen)} stroke={C.bad} strokeWidth={2.5} opacity={showDist} />
              ) : null}
              <circle cx={x} cy={sy(it.y)} r={8} fill={out ? C.bad : C.good} opacity={ramp(f, cue(1), cue(1) + 14)} />
            </g>
          );
        })}
      </svg>
      <div style={{ position: 'absolute', right: 0, top: 0, textAlign: 'right', opacity: ramp(f, cue(1), cue(1) + 14) }}>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>năm trước: nằm trong khoảng</div>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 64, color: inside >= 16 ? C.good : C.bad }}>
          {inside} / {n}
        </div>
      </div>
      <Fade at={cue(4)} style={{ position: 'absolute', bottom: 0, left: 0 }}>
        <Body size={22} color={C.ink2}>
          Mức nới này áp cho năm nay. Đúng khi năm nay sai số giống năm trước. <Minh>20 chương trình mô phỏng</Minh>
        </Body>
      </Fade>
    </div>
  );
};

export const C08Prob: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const mu = 0.12;
  const sd = 0.04;
  const W = stageW - 140;
  const x0 = 70;
  const sx = (p: number) => x0 + (p / 0.26) * W;
  const y0 = 560;
  const yh = (p: number) => y0 - (normPdf(p, mu, sd) / normPdf(mu, mu, sd)) * 230;
  const students = [
    { at: cue(3), r: 0.08 },
    { at: cue(4), r: 0.12 },
    { at: cue(5), r: 0.16 },
  ];
  const cur = f >= cue(5) ? students[2] : f >= cue(4) ? students[1] : students[0];
  const shown = f >= cue(3);
  const prob = normCdf((mu - cur.r) / sd);
  const tier = prob >= 0.8 ? { t: 'an toàn', c: C.good } : prob >= 0.5 ? { t: 'cạnh tranh', c: C.blue } : { t: 'rủi ro cao', c: C.bad };
  const path: string[] = [];
  const area: string[] = [`M ${sx(cur.r)} ${y0}`];
  for (let p = 0; p <= 0.26; p += 0.002) {
    path.push(`${path.length ? 'L' : 'M'} ${sx(p).toFixed(1)} ${yh(p).toFixed(1)}`);
    if (p >= cur.r) area.push(`L ${sx(p).toFixed(1)} ${yh(p).toFixed(1)}`);
  }
  area.push(`L ${sx(0.26)} ${y0} Z`);
  const pb = ramp(f, cue(2), cue(2) + 30);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Formula size={44} tex={String.raw`P(\text{đỗ}) = \Phi\!\left(\frac{\mu - \operatorname{logit}(r_{\text{thí sinh}})}{\sigma}\right)`} />
      </Fade>
      <svg width={stageW} height={700} style={{ position: 'absolute', top: 40 }}>
        <path d={path.join(' ')} fill="none" stroke={C.ink} strokeWidth={2.5} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - pb} opacity={pb > 0 ? 1 : 0} />
        {shown ? <path d={area.join(' ')} fill={C.accent} opacity={0.22} /> : null}
        <line x1={x0} y1={y0} x2={x0 + W} y2={y0} stroke={C.ink} strokeWidth={1.5} opacity={pb > 0 ? 1 : 0} />
        {[0, 0.04, 0.08, 0.12, 0.16, 0.2, 0.24].map((t) => (
          <text key={t} x={sx(t)} y={y0 + 30} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={pb}>
            {vn(t, 2)}
          </text>
        ))}
        <text x={sx(mu)} y={yh(mu) - 14} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.ink} opacity={pb}>
          μ = 0,12 · σ = 0,04
        </text>
        <text x={x0 + W} y={y0 + 62} textAnchor="end" fontFamily={F.sans} fontSize={17} fill={C.ink2} opacity={pb}>
          phân vị điểm chuẩn năm nay (thang thường cho dễ nhìn)
        </text>
        {shown ? (
          <g>
            <line x1={sx(cur.r)} y1={y0 + 6} x2={sx(cur.r)} y2={260} stroke={C.accent} strokeWidth={3} />
            <text x={sx(cur.r)} y={248} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={22} fill={C.accent}>
              thí sinh top {vn(cur.r * 100)}%
            </text>
          </g>
        ) : null}
      </svg>
      <div style={{ position: 'absolute', right: 40, top: 170, textAlign: 'right', opacity: shown ? 1 : 0 }}>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 84, color: tier.c }}>{vn(prob, 2)}</div>
        <Chip size={24} border={tier.c} color={tier.c} style={{ display: 'inline-block' }}>
          {tier.t}
        </Chip>
      </div>
      <Fade at={cue(6)} style={{ position: 'absolute', bottom: 0, left: 0, display: 'flex', gap: 14 }}>
        <Chip size={20} border={C.good} color={C.good}>
          ≥ 0,8 an toàn
        </Chip>
        <Chip size={20} border={C.blue} color={C.blue}>
          ≥ 0,5 cạnh tranh
        </Chip>
        <Chip size={20} border={C.bad} color={C.bad}>
          &lt; 0,5 rủi ro
        </Chip>
        <span style={{ fontFamily: F.sans, fontSize: 20, color: C.ink2, alignSelf: 'center' }}>nhiều tổ hợp → lấy xác suất lớn nhất</span>
      </Fade>
    </div>
  );
};
