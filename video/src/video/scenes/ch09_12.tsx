import React from 'react';
import { useCurrentFrame } from 'remotion';
import data from '../../../data/video-data.json';
import { Arrow, Body, Chip, Em, Eyebrow, Fade, ramp, Title, useScene } from '../kit';
import { C, F, vn } from '../theme';
import { Minh } from './common';

/* ---------------- Chương 9: đánh giá ---------------- */

export const C09Coverage: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const cov = data.coverage as Record<string, number | string>[];
  const H = 420;
  const y0 = 560;
  const sy = (v: number) => y0 - v * H;
  const pRaw = ramp(f, cue(1), cue(1) + 24);
  const pCqr = ramp(f, cue(2), cue(2) + 24);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={44}>Độ bao phủ của khoảng 80%</Title>
      </Fade>
      <svg width={1728} height={700} style={{ position: 'absolute', top: 60 }}>
        <line x1={60} y1={sy(0.8)} x2={1500} y2={sy(0.8)} stroke={C.accent} strokeWidth={2} strokeDasharray="8 6" opacity={ramp(f, cue(1), cue(1) + 12)} />
        <text x={1510} y={sy(0.8) + 7} fontFamily={F.mono} fontSize={22} fill={C.accent} opacity={ramp(f, cue(1), cue(1) + 12)}>
          lý tưởng 0,8
        </text>
        <line x1={60} y1={y0} x2={1500} y2={y0} stroke={C.ink} strokeWidth={1.5} />
        {cov.map((c, i) => {
          const year = c['năm'] as number;
          const raw = c['bao phủ thô'] as number;
          const q = c['bao phủ sau CQR'] as number;
          const x = 110 + i * 235;
          const shock = year === 2020 || year === 2025;
          const sh = shock ? ramp(f, cue(3), cue(3) + 14) : 0;
          return (
            <g key={year}>
              <rect x={x} y={y0 - raw * H * pRaw} width={70} height={raw * H * pRaw} fill={C.grey} />
              <rect x={x + 80} y={y0 - q * H * pCqr} width={70} height={q * H * pCqr} fill={shock && sh > 0 ? C.bad : C.ink} />
              <text x={x + 115} y={y0 - q * H * pCqr - 12} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={20} fill={shock && sh > 0 ? C.bad : C.ink} opacity={pCqr}>
                {vn(q, 2)}
              </text>
              <text x={x + 75} y={y0 + 34} textAnchor="middle" fontFamily={F.mono} fontSize={22} fill={(c['tập'] as string) === 'holdout' ? C.accent : C.ink}>
                {year}
              </text>
              {shock ? (
                <text x={x + 75} y={y0 + 64} textAnchor="middle" fontFamily={F.sans} fontSize={18} fill={C.bad} opacity={sh}>
                  {year === 2020 ? 'đề dễ' : 'chương trình mới'}
                </text>
              ) : null}
            </g>
          );
        })}
        <g fontFamily={F.sans} fontSize={20} opacity={pRaw}>
          <rect x={60} y={0} width={20} height={20} fill={C.grey} />
          <text x={90} y={17} fill={C.ink2}>
            trước hiệu chỉnh
          </text>
          <rect x={300} y={0} width={20} height={20} fill={C.ink} opacity={pCqr} />
          <text x={330} y={17} fill={C.ink2} opacity={pCqr}>
            sau CQR
          </text>
        </g>
      </svg>
      <Fade at={cue(4)} style={{ position: 'absolute', right: 0, top: 0, width: 460 }}>
        <Body size={22} color={C.ink2}>
          Năm có cú sốc thì giả định “năm nay giống năm trước” gãy.
        </Body>
      </Fade>
    </div>
  );
};

export const C09Holdout: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const hb = data.holdout_by as Record<string, number | string>[];
  const g = data.holdout_gain;
  const W = stageW - 640;
  const sx = (v: number) => (v / 0.19) * W;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Eyebrow style={{ opacity: ramp(f, cue(0), cue(0) + 12) }}>RMSE trên holdout 2024–2025 (càng thấp càng tốt)</Eyebrow>
      <div style={{ position: 'absolute', top: 60, left: 0 }}>
        {hb.map((r, i) => {
          const part = r['phần'] as string | number;
          const at = i === 0 ? cue(0) : cue(3) + (i - 1) * 14;
          const p = ramp(f, at, at + 22);
          const big = i === 0;
          return (
            <div key={String(part)} style={{ marginBottom: big ? 40 : 22, opacity: p > 0 ? 1 : 0 }}>
              <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: big ? 28 : 22 }}>{part === 'tổng' ? 'Cả hai năm' : `Năm ${part}`}</div>
              {[
                { k: 'RMSE LightGBM', c: C.accent, t: 'LightGBM' },
                { k: 'RMSE lag-1', c: C.ink, t: 'lag-1' },
              ].map((b) => (
                <div key={b.k} style={{ display: 'flex', alignItems: 'center', gap: 14, marginTop: 6 }}>
                  <div style={{ width: 130, fontFamily: F.mono, fontSize: 19, color: C.ink2, textAlign: 'right' }}>{b.t}</div>
                  <div style={{ width: sx(r[b.k] as number) * p, height: big ? 34 : 22, background: b.c, borderRadius: 3 }} />
                  <div style={{ fontFamily: F.mono, fontSize: big ? 26 : 20, fontWeight: 700, color: b.c }}>{vn(r[b.k] as number, 4)}</div>
                </div>
              ))}
            </div>
          );
        })}
      </div>
      <div style={{ position: 'absolute', right: 40, top: 70, width: 340, opacity: ramp(f, cue(2), cue(2) + 14) }}>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>mức giảm (gain)</div>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 64, color: C.good }}>{vn(g.gain, 4)}</div>
        <div style={{ fontFamily: F.mono, fontSize: 20, color: C.good }}>
          CI [{vn(g.ci_low, 4)}; {vn(g.ci_high, 4)}]
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 20, color: C.ink2, marginTop: 8 }}>không chứa 0</div>
      </div>
      <Fade at={cue(1)} style={{ position: 'absolute', left: 0, bottom: 0, width: stageW - 100 }}>
        <Body size={21} color={C.ink2}>
          RMSE 0,16 ≈ dự báo thường lệch cỡ 16 điểm phần trăm phân vị.
        </Body>
      </Fade>
    </div>
  );
};

export const C09Caveat: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const dev = data.development;
  const hb = (data.holdout_by as Record<string, number | string>[])[0];
  const Pair: React.FC<{ at: number; title: string; a: number; b: number; d: number }> = ({ at, title, a, b, d }) => (
    <Fade at={at} style={{ width: (stageW - 80) / 2 }}>
      <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 16, padding: 26 }}>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>{title}</div>
        <div style={{ display: 'flex', gap: 30, marginTop: 14 }}>
          <div>
            <div style={{ fontFamily: F.mono, fontSize: 18, color: C.ink2 }}>LightGBM</div>
            <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 50, color: C.bad }}>{vn(a, d)}</div>
          </div>
          <div>
            <div style={{ fontFamily: F.mono, fontSize: 18, color: C.ink2 }}>lag-1</div>
            <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 50 }}>{vn(b, d)}</div>
          </div>
        </div>
      </div>
    </Fade>
  );
  // sai số minh họa: mô hình giảm các lần sai lớn, sai nhỏ thì không tốt hơn
  const errM = [0.02, 0.05, 0.06, 0.08, 0.1, 0.12, 0.25];
  const errL = [0.01, 0.04, 0.05, 0.07, 0.09, 0.11, 0.36];
  const pe = ramp(f, cue(3), cue(3) + 20);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>
          Phần cần <Em>nói thật</Em>
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 110, display: 'flex', gap: 40 }}>
        <Pair at={cue(1)} title="RMSE trên năm phát triển" a={dev.model.rmse} b={dev.baseline.rmse} d={4} />
        <Pair at={cue(2)} title="MAE trên holdout" a={hb['MAE LightGBM'] as number} b={hb['MAE lag-1'] as number} d={4} />
      </div>
      <svg width={stageW} height={240} style={{ position: 'absolute', top: 400, opacity: pe }}>
        {[
          { t: 'LightGBM', e: errM, c: C.accent, y: 100 },
          { t: 'lag-1', e: errL, c: C.ink, y: 210 },
        ].map((row) => (
          <g key={row.t}>
            <text x={150} y={row.y + 8} textAnchor="end" fontFamily={F.mono} fontSize={19} fill={C.ink2}>
              {row.t}
            </text>
            {row.e.map((e, i) => (
              <rect key={i} x={170 + i * 90} y={row.y + 20 - (e / 0.36) * 80} width={70} height={(e / 0.36) * 80} fill={row.c} opacity={i === 6 ? 1 : 0.55} />
            ))}
          </g>
        ))}
        <text x={170 + 6 * 90 + 35} y={20} textAnchor="middle" fontFamily={F.sans} fontSize={18} fill={C.ink2}>
          lần sai lớn
        </text>
      </svg>
      <div style={{ position: 'absolute', top: 430, right: 40, width: 360, opacity: pe }}>
        <Body size={20} color={C.ink2}>
          RMSE bình phương sai số → nhạy với lần sai lớn. MAE coi mọi sai số như nhau.
        </Body>
        <div style={{ marginTop: 10 }}>
          <Minh />
        </div>
      </div>
      <Fade at={cue(4)} style={{ position: 'absolute', bottom: 0 }}>
        <Body size={26}>
          Kết luận “tốt hơn lag-1” <b style={{ color: C.bad }}>chưa chắc chắn</b>.
        </Body>
      </Fade>
    </div>
  );
};

export const C09Prob: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const hp = data.holdout_prob;
  const bp = data.baseline_prob;
  const rel = hp.reliability as { mean_predicted: number; observed_rate: number; count: number }[];
  const S = 470;
  const ox = stageW - S - 60;
  const oy = 230;
  const pR = ramp(f, cue(2), cue(2) + 40);
  const hotBand = ramp(f, cue(2) + 120, cue(2) + 140);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)} style={{ width: stageW - S - 120 }}>
        <Body size={22} color={C.ink2}>
          Thí sinh ảo ở mọi mức phân vị, đỗ hay trượt theo điểm chuẩn thật: {vn(hp.pairs)} cặp.
        </Body>
      </Fade>
      <div style={{ position: 'absolute', top: 150, left: 0 }}>
        <Eyebrow style={{ opacity: ramp(f, cue(1), cue(1) + 12) }}>log loss (càng thấp càng tốt)</Eyebrow>
        {[
          { t: 'LightGBM', v: hp.log_loss, c: C.accent },
          { t: 'lag-1', v: bp.log_loss, c: C.ink },
        ].map((b, i) => {
          const p = ramp(f, cue(1) + i * 12, cue(1) + i * 12 + 22);
          return (
            <div key={b.t} style={{ display: 'flex', alignItems: 'center', gap: 14, marginTop: 14 }}>
              <div style={{ width: 120, fontFamily: F.mono, fontSize: 20, color: C.ink2, textAlign: 'right' }}>{b.t}</div>
              <div style={{ width: (b.v / 0.45) * 380 * p, height: 36, background: b.c, borderRadius: 3 }} />
              <div style={{ fontFamily: F.mono, fontSize: 26, fontWeight: 700, color: b.c, opacity: p }}>{vn(b.v, 2)}</div>
            </div>
          );
        })}
      </div>
      <svg width={stageW} height={770} style={{ position: 'absolute', top: 0, left: 0 }}>
        <g opacity={pR > 0 ? 1 : 0}>
          <rect x={ox} y={oy} width={S} height={S} fill="none" stroke={C.line} />
          <rect x={ox + 0.2 * S} y={oy} width={0.2 * S} height={S} fill={C.accentSoft} opacity={hotBand} />
          <line x1={ox} y1={oy + S} x2={ox + S} y2={oy} stroke={C.ink3} strokeDasharray="6 6" />
          {rel.map((b, i) => {
            const p = ramp(f, cue(2) + i * 4, cue(2) + i * 4 + 12);
            return <circle key={i} cx={ox + b.mean_predicted * S} cy={oy + S - b.observed_rate * S} r={9} fill={C.accent} opacity={p} />;
          })}
          <path
            d={rel.map((b, i) => `${i ? 'L' : 'M'} ${(ox + b.mean_predicted * S).toFixed(1)} ${(oy + S - b.observed_rate * S).toFixed(1)}`).join(' ')}
            fill="none"
            stroke={C.accent}
            strokeWidth={2}
            pathLength={1}
            strokeDasharray="1 1"
            strokeDashoffset={1 - pR}
          />
          {[0, 0.5, 1].map((t) => (
            <g key={t}>
              <text x={ox + t * S} y={oy + S + 28} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={C.ink2}>
                {vn(t, 1)}
              </text>
              <text x={ox - 12} y={oy + S - t * S + 6} textAnchor="end" fontFamily={F.mono} fontSize={17} fill={C.ink2}>
                {vn(t, 1)}
              </text>
            </g>
          ))}
          <text x={ox + S / 2} y={oy + S + 58} textAnchor="middle" fontFamily={F.sans} fontSize={19} fill={C.ink2}>
            xác suất dự báo
          </text>
          <text x={ox + S / 2} y={oy - 16} textAnchor="middle" fontFamily={F.sans} fontSize={19} fill={C.ink2}>
            tỷ lệ đỗ thật · đường chéo = khớp hoàn hảo
          </text>
        </g>
      </svg>
      <Fade at={cue(3)} style={{ position: 'absolute', bottom: 0, left: 0, width: stageW - S - 120 }}>
        <Body size={22}>
          Không còn cổng chất lượng: luôn phát hành, kèm <b>lịch sử dự báo</b> của từng chương trình.
        </Body>
      </Fade>
    </div>
  );
};

export const C092026: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const fc = data.forecast_2026;
  const Stat: React.FC<{ t: string; a: string; b: string; at: number }> = ({ t, a, b, at }) => (
    <Fade at={at} style={{ width: 560 }}>
      <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>{t}</div>
      <div style={{ display: 'flex', gap: 40, marginTop: 8 }}>
        <div>
          <div style={{ fontFamily: F.mono, fontSize: 18, color: C.ink2 }}>mô hình</div>
          <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 60, color: C.bad }}>{a}</div>
        </div>
        <div>
          <div style={{ fontFamily: F.mono, fontSize: 18, color: C.ink2 }}>giữ điểm năm trước</div>
          <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 60 }}>{b}</div>
        </div>
      </div>
    </Fade>
  );
  const chain = ramp(f, cue(2), cue(2) + 20);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={44}>
          Phép thử 2026: {vn(fc.programs)} chương trình có điểm chuẩn thật
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 120, display: 'flex', gap: 80 }}>
        <Stat t="sai lệch trung bình (điểm)" a={vn(fc.mae_model, 2)} b={vn(fc.mae_lag1_raw, 2)} at={cue(1)} />
        <Stat t="lệch không quá 1 điểm" a={`${vn(fc.within_1_model * 100, 1)}%`} b={`${vn(fc.within_1_lag1_raw * 100, 1)}%`} at={cue(1) + 30} />
      </div>
      <svg width={1728} height={260} style={{ position: 'absolute', top: 420, opacity: chain }}>
        {[
          { x: 0, t: 'phân vị dự báo', s: 'sai số mô hình', c: C.ink },
          { x: 580, t: 'phổ điểm 2025', s: 'đề 2026 khác → lệch', c: C.bad },
          { x: 1160, t: 'điểm quy đổi', s: 'cộng dồn cả hai', c: C.ink },
        ].map((b, i) => (
          <g key={b.t}>
            <rect x={b.x} y={40} width={420} height={110} rx={14} fill={i === 1 ? C.badSoft : C.card} stroke={b.c} strokeWidth={1.6} />
            <text x={b.x + 210} y={90} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={26} fill={b.c}>
              {b.t}
            </text>
            <text x={b.x + 210} y={124} textAnchor="middle" fontFamily={F.sans} fontSize={19} fill={C.ink2}>
              {b.s}
            </text>
          </g>
        ))}
        <Arrow x1={430} y1={95} x2={570} y2={95} at={cue(2) + 10} />
        <Arrow x1={1010} y1={95} x2={1150} y2={95} at={cue(2) + 20} />
        <text x={0} y={200} fontFamily={F.sans} fontSize={20} fill={C.ink2}>
          Chưa có phổ điểm 2026 nên phân vị phải đổi ra điểm bằng phổ điểm 2025.
        </text>
      </svg>
    </div>
  );
};

/* ---------------- Chương 10: sản phẩm ---------------- */

export const C10Flow: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const steps = [
    { t: 'Tổng điểm', s: 'người dùng nhập', at: cue(2) },
    { t: 'Phân vị', s: 'tra phổ điểm', at: cue(2) + 30 },
    { t: 'μ, σ', s: 'từ bản phát hành', at: cue(3) },
    { t: 'Φ(·)', s: 'công thức xác suất', at: cue(3) + 30 },
    { t: 'Hiển thị', s: 'frontend', at: cue(4) },
  ];
  const ui = ramp(f, cue(4) + 10, cue(4) + 30);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={44}>Một lần dự báo, năm bước</Title>
      </Fade>
      <svg width={1728} height={200} style={{ position: 'absolute', top: 100 }}>
        {steps.map((s, i) => {
          const x = i * 345;
          return (
            <g key={s.t} opacity={ramp(f, s.at, s.at + 14)}>
              <rect x={x} y={30} width={280} height={120} rx={16} fill={i === 3 ? C.card : C.paper} stroke={i === 3 ? C.accent : C.ink} strokeWidth={i === 3 ? 2.5 : 1.5} />
              <text x={x + 140} y={86} textAnchor="middle" fontFamily={F.serif} fontWeight={600} fontSize={34}>
                {s.t}
              </text>
              <text x={x + 140} y={120} textAnchor="middle" fontFamily={F.sans} fontSize={19} fill={C.ink2}>
                {s.s}
              </text>
              {i < 4 ? <Arrow x1={x + 284} y1={90} x2={x + 340} y2={90} at={s.at + 10} /> : null}
            </g>
          );
        })}
      </svg>
      <div style={{ position: 'absolute', top: 330, left: 240, width: 1240, opacity: ui, transform: `translateY(${(1 - ui) * 20}px)` }}>
        <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 20, padding: 30, display: 'flex', gap: 40 }}>
          <div style={{ width: 340 }}>
            <div style={{ fontFamily: F.sans, fontSize: 20, color: C.ink2 }}>Kế toán · Trường A · A00</div>
            <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 90, color: C.good, lineHeight: 1.1 }}>84%</div>
            <Chip size={20} border={C.good} color={C.good} style={{ display: 'inline-block' }}>
              an toàn
            </Chip>
            <div style={{ fontFamily: F.sans, fontSize: 19, color: C.ink2, marginTop: 18 }}>điểm chuẩn dự đoán ≈ 23,4</div>
          </div>
          <svg width={780} height={250}>
            <text x={0} y={20} fontFamily={F.sans} fontSize={18} fill={C.ink2}>
              lịch sử điểm chuẩn và các lần mô hình đã dự báo
            </text>
            {[22.5, 23.1, 22.8, 23.6, 23.2, 23.9].map((v, i, a) => (
              <g key={i}>
                {i ? <line x1={40 + (i - 1) * 140} y1={230 - (a[i - 1] - 21) * 60} x2={40 + i * 140} y2={230 - (v - 21) * 60} stroke={C.ink} strokeWidth={2} /> : null}
                <circle cx={40 + i * 140} cy={230 - (v - 21) * 60} r={6} fill={C.ink} />
                {i > 1 ? <circle cx={40 + i * 140} cy={230 - (v - 21 + (i % 2 ? 0.4 : -0.3)) * 60} r={6} fill="none" stroke={C.accent} strokeWidth={2.5} /> : null}
              </g>
            ))}
          </svg>
        </div>
        <div style={{ marginTop: 10 }}>
          <Minh>giao diện minh họa, số liệu giả</Minh>
        </div>
      </div>
    </div>
  );
};

/* ---------------- Chương 11: hạn chế ---------------- */

export const C11Missing: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const ms = data.model_scope_by_year as Record<string, { in_scope: number; no_latest_cutoff: number; short_history: number }>;
  const rows = ['2024', '2025'].map((y) => {
    const v = ms[y];
    const out = v.no_latest_cutoff + v.short_history;
    return { y, out, tot: out + v.in_scope };
  });
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={44}>Những gì mô hình không thấy</Title>
      </Fade>
      <div style={{ position: 'absolute', top: 120, display: 'flex', gap: 30 }}>
        {['chỉ tiêu tuyển sinh', 'số hồ sơ đăng ký', 'dữ liệu lọc ảo'].map((t, i) => (
          <div
            key={t}
            style={{
              width: 360,
              height: 150,
              border: `2px dashed ${C.ink3}`,
              borderRadius: 16,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontFamily: F.sans,
              fontSize: 28,
              color: C.ink2,
              opacity: ramp(f, cue(1) + i * 10, cue(1) + i * 10 + 14),
            }}
          >
            {t}
          </div>
        ))}
        <div style={{ alignSelf: 'center', fontFamily: F.sans, fontSize: 26, opacity: ramp(f, cue(1) + 40, cue(1) + 54) }}>
          → mọi biến động dồn vào <b style={{ color: C.accent }}>σ</b>
        </div>
      </div>
      <div style={{ position: 'absolute', top: 360, left: 0 }}>
        {rows.map((r, i) => {
          const p = ramp(f, cue(2) + i * 14, cue(2) + i * 14 + 24);
          const W = 1100;
          return (
            <div key={r.y} style={{ display: 'flex', alignItems: 'center', gap: 20, marginBottom: 26, opacity: p > 0 ? 1 : 0 }}>
              <div style={{ width: 90, fontFamily: F.mono, fontSize: 26 }}>{r.y}</div>
              <div style={{ width: W, height: 44, background: C.ink, borderRadius: 4, position: 'relative', overflow: 'hidden' }}>
                <div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: (r.out / r.tot) * W * p, background: C.grey }} />
              </div>
              <div style={{ fontFamily: F.mono, fontSize: 22 }}>
                {vn(r.out)} / {vn(r.tot)} không dự báo
              </div>
            </div>
          );
        })}
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, opacity: ramp(f, cue(2) + 30, cue(2) + 44) }}>
          phần xám: thiếu lịch sử. Chương trình mới hoàn toàn chưa có phương án.
        </div>
      </div>
    </div>
  );
};

export const C11Issues: React.FC = () => {
  const { cue } = useScene();
  const items = [
    { t: 'Ngưỡng 0,8 / 0,5 chưa có căn cứ', p: 'chọn theo tỷ lệ đỗ thực tế mục tiêu của từng tầng' },
    { t: 'MAE và RMSE nói ngược nhau', p: 'báo cáo cả hai, hiển thị trung vị' },
    { t: 'Chỉ số xác suất phụ thuộc lưới thí sinh ảo', p: 'lưới đều làm chính + lưới quanh vùng quyết định' },
    { t: 'school_major_city mã hóa 0/1/2', p: 'tách thành hai cờ Hà Nội, TP.HCM' },
    { t: 'Google Trends gộp 5 truy vấn', p: 'thu lại, mỗi yêu cầu một truy vấn; sửa 3 lỗi Fetcher' },
    { t: 'Mô hình nền vẫn kém lag-1', p: 'đã học phần thay đổi; còn: thêm thành phần tuyến tính, hoặc dev từ 2020' },
  ];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={42}>Sáu vấn đề đang mở</Title>
      </Fade>
      <div style={{ position: 'absolute', top: 90, display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 20, width: 1728 }}>
        {items.map((it, i) => (
          <Fade key={it.t} at={cue(i + 1)}>
            <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 16, padding: 24, height: 290 }}>
              <div style={{ fontFamily: F.mono, fontSize: 22, color: C.accent }}>0{i + 1}</div>
              <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 25, marginTop: 8, lineHeight: 1.3 }}>{it.t}</div>
              <div style={{ fontFamily: F.sans, fontSize: 21, color: C.ink2, marginTop: 14, lineHeight: 1.4 }}>
                <span style={{ color: C.good }}>Đề xuất:</span> {it.p}
              </div>
            </div>
          </Fade>
        ))}
      </div>
    </div>
  );
};

export const C11Honest: React.FC = () => {
  const { cue } = useScene();
  return (
    <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center' }}>
      <Fade at={cue(0)} style={{ width: 1300, borderLeft: `5px solid ${C.accent}`, paddingLeft: 40 }}>
        <Eyebrow>Lưu ý về tính độc lập</Eyebrow>
        <Title size={50} style={{ marginTop: 16 }}>
          Holdout đã được xem qua các phiên bản trước, nên kết quả hiện tại <Em>không còn</Em> là bài thi độc lập hoàn toàn.
        </Title>
      </Fade>
    </div>
  );
};

/* ---------------- Chương 12: tổng kết ---------------- */

export const C12Recap: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const items = [
    { n: '1', t: 'Thang phân vị', s: 'điểm thô đổi theo độ khó đề' },
    { n: '2', t: 'Ngoài mẫu theo thời gian', s: 'luôn so với lag-1' },
    { n: '3', t: 'Phân phối → xác suất', s: 'kèm lịch sử để tự đánh giá' },
  ];
  const end = ramp(f, cue(4), cue(4) + 24);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: 1 - end }}>
        <Fade at={cue(0)}>
          <Eyebrow>Ba ý mang về</Eyebrow>
        </Fade>
        <div style={{ display: 'flex', gap: 30, marginTop: 170 }}>
          {items.map((it, i) => (
            <Fade key={it.n} at={cue(i + 1)} style={{ width: 540 }}>
              <div style={{ borderTop: `3px solid ${C.ink}`, paddingTop: 20 }}>
                <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 90, color: C.accent, lineHeight: 1 }}>{it.n}</div>
                <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 40, marginTop: 16 }}>{it.t}</div>
                <div style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2, marginTop: 10 }}>{it.s}</div>
              </div>
            </Fade>
          ))}
        </div>
      </div>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: end }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 84, letterSpacing: -1.5 }}>
            Từ 9 triệu bài thi,
            <br />
            đến <Em>một xác suất</Em>.
          </div>
        </div>
      </div>
    </div>
  );
};
