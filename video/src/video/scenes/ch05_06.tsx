import React from 'react';
import { useCurrentFrame } from 'remotion';
import data from '../../../data/video-data.json';
import { Body, Chip, Code, Em, Eyebrow, Fade, Formula, HBars, normPdf, ramp, Title, useScene } from '../kit';
import { C, F, vn } from '../theme';
import { Cross, DistRuler, meanForShare, Minh, rng, SD_TOTAL } from './common';

/* ---------------- Chương 5: phổ điểm và nhãn ---------------- */

const SubjectCard: React.FC<{ name: string; mark?: string; at: number; missing?: boolean }> = ({ name, mark, at, missing }) => {
  const f = useCurrentFrame();
  return (
    <div
      style={{
        width: 220,
        height: 200,
        borderRadius: 18,
        background: missing ? 'transparent' : C.card,
        border: missing ? `2px dashed ${C.ink3}` : `1.5px solid ${C.hair}`,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        opacity: ramp(f, at, at + 14),
      }}
    >
      <div style={{ fontFamily: F.sans, fontSize: 28, color: C.ink2 }}>{name}</div>
      <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 74, color: missing ? C.ink3 : C.ink }}>{missing ? '—' : mark}</div>
    </div>
  );
};

export const C05Sum: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const op = (s: string, at: number) => <div style={{ fontFamily: F.serif, fontSize: 64, color: C.ink3, opacity: ramp(f, at, at + 10) }}>{s}</div>;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Bước 1 / 4</Eyebrow>
        <Title size={52} style={{ marginTop: 8 }}>
          Tổng điểm tổ hợp <Em>A00</Em>
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 150, display: 'flex', alignItems: 'center', gap: 26 }}>
        <SubjectCard name="Toán" mark="8,25" at={cue(1)} />
        {op('+', cue(1) + 8)}
        <SubjectCard name="Vật lí" mark="8,00" at={cue(1) + 10} />
        {op('+', cue(1) + 18)}
        <SubjectCard name="Hóa học" mark="8,00" at={cue(1) + 20} />
        {op('=', cue(1) + 28)}
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 110, color: C.accent, opacity: ramp(f, cue(1) + 32, cue(1) + 46) }}>24,25</div>
      </div>
      <div style={{ position: 'absolute', top: 430, display: 'flex', alignItems: 'center', gap: 26, opacity: ramp(f, cue(2), cue(2) + 16) }}>
        <SubjectCard name="Toán" mark="9,00" at={cue(2)} />
        {op('+', cue(2))}
        <SubjectCard name="Vật lí" mark="8,50" at={cue(2)} />
        {op('+', cue(2))}
        <SubjectCard name="Hóa học" at={cue(2)} missing />
        <div style={{ marginLeft: 40, display: 'flex', alignItems: 'center', gap: 22 }}>
          <svg width={60} height={60}>
            <Cross x={30} y={30} s={40} p={ramp(f, cue(2) + 20, cue(2) + 36)} />
          </svg>
          <Body size={28} style={{ width: 460 }}>
            Không thi Hóa → <b>không thuộc</b> phổ điểm A00
          </Body>
        </div>
      </div>
    </div>
  );
};

/** Phổ điểm mô phỏng theo bước 0,25 điểm (dạng đếm, dùng chung cho CDF và rank) */
const simHist = (mean: number) => {
  const xs: number[] = [];
  const ps: number[] = [];
  for (let v = 0; v <= 30; v += 0.25) {
    xs.push(v);
    ps.push(normPdf(v, mean, SD_TOTAL));
  }
  const s = ps.reduce((a, b) => a + b, 0);
  return { xs, ps: ps.map((p) => p / s) };
};

export const C05Cdf: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const on = f >= cue(3) ? ['ind'] : f >= cue(2) ? ['cnt', 'n'] : [];
  const { xs, ps } = simHist(18.5);
  const W = stageW - 120;
  const x0 = 60;
  const yb = 690;
  const hH = 170;
  const sx = (v: number) => x0 + (v / 30) * W;
  const maxP = Math.max(...ps);
  const pHist = ramp(f, cue(1), cue(1) + 30);
  const pCdf = ramp(f, cue(4), cue(4) + 70);
  let cum = 0;
  const step: string[] = [];
  xs.forEach((v, i) => {
    cum += ps[i];
    const y = yb - hH - 30 - cum * 230;
    step.push(`${i ? 'L' : 'M'} ${sx(v).toFixed(1)} ${(i ? y : yb - hH - 30).toFixed(1)}`);
    step.push(`L ${(sx(v) + (W / 120)).toFixed(1)} ${y.toFixed(1)}`);
  });
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Bước 2 / 4 · hàm phân phối tích lũy thực nghiệm</Eyebrow>
      </Fade>
      <Fade at={cue(1)} style={{ marginTop: 20 }}>
        <Formula
          size={52}
          on={on}
          tex={String.raw`F(x) \;=\; \frac{1}{\g{n}{N}}\;\g{cnt}{\sum_{i=1}^{N}}\;\g{ind}{\mathbf{1}[\,s_i \le x\,]}`}
        />
      </Fade>
      <div style={{ position: 'absolute', top: 210, left: 0, display: 'flex', gap: 30, opacity: ramp(f, cue(3), cue(3) + 14) }}>
        <Chip size={24}>
          s<sub>i</sub> = 22 ≤ 24 → <b style={{ color: C.good }}>1</b>
        </Chip>
        <Chip size={24}>
          s<sub>i</sub> = 26 ≤ 24 → <b style={{ color: C.bad }}>0</b>
        </Chip>
      </div>
      <svg width={stageW} height={770} style={{ position: 'absolute', left: 0, top: 0 }}>
        {/* trục CDF 0..1 */}
        <g opacity={ramp(f, cue(4), cue(4) + 12)}>
          <line x1={x0} y1={yb - hH - 30} x2={x0 + W} y2={yb - hH - 30} stroke={C.line} />
          <line x1={x0} y1={yb - hH - 260} x2={x0 + W} y2={yb - hH - 260} stroke={C.line} strokeDasharray="4 6" />
          <text x={x0 - 12} y={yb - hH - 24} textAnchor="end" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
            0
          </text>
          <text x={x0 - 12} y={yb - hH - 254} textAnchor="end" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
            1
          </text>
          <text x={x0 + W} y={yb - hH - 272} textAnchor="end" fontFamily={F.serif} fontStyle="italic" fontSize={26} fill={C.accent}>
            F(x)
          </text>
        </g>
        <path d={step.join(' ')} fill="none" stroke={C.accent} strokeWidth={3} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - pCdf} opacity={pCdf > 0 ? 1 : 0} />
        {/* phổ điểm */}
        {xs.map((v, i) => (
          <rect key={v} x={sx(v)} y={yb - (ps[i] / maxP) * hH * pHist} width={Math.max(1, W / 120 - 2)} height={(ps[i] / maxP) * hH * pHist} fill={C.ink} opacity={0.85} />
        ))}
        <line x1={x0} y1={yb} x2={x0 + W} y2={yb} stroke={C.ink} strokeWidth={2} opacity={pHist > 0 ? 1 : 0} />
        {[0, 5, 10, 15, 20, 25, 30].map((t) => (
          <text key={t} x={sx(t)} y={yb + 32} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.ink2} opacity={pHist}>
            {t}
          </text>
        ))}
      </svg>
      <div style={{ position: 'absolute', right: 60, top: 560, opacity: pHist }}>
        <Minh>phổ điểm mô phỏng</Minh>
      </div>
    </div>
  );
};

export const C05Rank: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const part2 = ramp(f, cue(4), cue(4) + 16);
  const part1 = 1 - part2;
  // lưới 1000 chấm, 120 chấm tô
  const cols = 50;
  const dot = 14;
  const pFill = ramp(f, cue(2) + 20, cue(2) + 60);
  // cột quanh 24 (mô phỏng, bước 0,25)
  const marks = [23, 23.25, 23.5, 23.75, 24, 24.25, 24.5, 24.75, 25];
  const hs = [130, 120, 112, 100, 150, 84, 76, 66, 58];
  const bx = (i: number) => 120 + i * 120;
  const geOn = ramp(f, cue(5), cue(5) + 16);
  const gtOn = ramp(f, cue(6), cue(6) + 16);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: part1, position: 'absolute', inset: 0 }}>
        <Fade at={cue(0)}>
          <Eyebrow>Bước 3 / 4</Eyebrow>
          <Title size={50} style={{ marginTop: 8 }}>
            rank(x) = tỷ lệ đạt <Em>từ x trở lên</Em>
          </Title>
        </Fade>
        <Fade at={cue(1)} style={{ marginTop: 14 }}>
          <Body size={28} color={C.ink2}>
            “Mức điểm này thuộc top bao nhiêu phần trăm?”
          </Body>
        </Fade>
        <svg width={cols * dot + 20} height={20 * dot + 20} style={{ position: 'absolute', top: 260, left: 0, opacity: ramp(f, cue(2), cue(2) + 14) }}>
          {Array.from({ length: 1000 }, (_, i) => {
            const r = Math.floor(i / cols);
            const c = i % cols;
            const hot = i < 120 * pFill;
            return <circle key={i} cx={10 + c * dot} cy={10 + r * dot} r={4.4} fill={hot ? C.accent : C.grey} />;
          })}
        </svg>
        <div style={{ position: 'absolute', top: 270, left: cols * dot + 60, opacity: ramp(f, cue(2) + 40, cue(2) + 56) }}>
          <div style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2 }}>
            120 / 1.000 thí sinh đạt ≥ 24
          </div>
          <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 84, color: C.accent, marginTop: 6 }}>0,12</div>
          <div style={{ fontFamily: F.mono, fontSize: 22, color: C.ink2 }}>rank(24)</div>
        </div>
        <Fade at={cue(3)} style={{ position: 'absolute', top: 600, left: 0 }}>
          <Body size={26}>
            rank <b>nhỏ</b> = điểm <b>cao</b>, ít người đạt.
          </Body>
        </Fade>
      </div>
      <div style={{ opacity: part2, position: 'absolute', inset: 0 }}>
        <Formula size={50} on={f >= cue(4) ? ['lim'] : []} tex={String.raw`\mathrm{rank}(x) = 1 - F(\g{lim}{x^{-}}) \;\;\ne\;\; 1 - F(x)`} />
        <svg width={stageW} height={560} style={{ position: 'absolute', top: 160, left: 0 }}>
          {marks.map((m, i) => {
            const at24 = m === 24;
            return (
              <g key={m}>
                <rect x={bx(i) - 40} y={380 - hs[i]} width={80} height={hs[i]} fill={at24 ? C.accent : C.ink} opacity={at24 ? 1 : 0.8} />
                <text x={bx(i)} y={412} textAnchor="middle" fontFamily={F.mono} fontSize={19} fill={at24 ? C.accent : C.ink2}>
                  {vn(m, 2)}
                </text>
              </g>
            );
          })}
          <line x1={60} y1={380} x2={bx(8) + 60} y2={380} stroke={C.ink} strokeWidth={2} />
          {/* ≥ 24 */}
          <g opacity={geOn}>
            <line x1={bx(4) - 46} y1={440} x2={bx(8) + 46} y2={440} stroke={C.good} strokeWidth={4} />
            <text x={bx(8) + 60} y={448} fontFamily={F.mono} fontSize={22} fill={C.good}>
              ≥ 24: đúng
            </text>
          </g>
          {/* > 24 */}
          <g opacity={gtOn}>
            <line x1={bx(5) - 46} y1={486} x2={bx(8) + 46} y2={486} stroke={C.bad} strokeWidth={4} />
            <text x={bx(8) + 60} y={494} fontFamily={F.mono} fontSize={22} fill={C.bad}>
              &gt; 24: thiếu
            </text>
          </g>
          <text x={bx(4)} y={380 - hs[4] - 16} textAnchor="middle" fontFamily={F.sans} fontSize={20} fill={C.accent} opacity={ramp(f, cue(5), cue(5) + 14)}>
            đúng 24 điểm, vẫn đỗ
          </text>
        </svg>
        <Fade at={cue(7)} style={{ position: 'absolute', bottom: 0 }}>
          <Body size={24} color={C.ink2}>
            Điểm chấm theo bước cố định → nhiều người trùng tổng điểm → hai cách lệch nhau đúng bằng cột tô.
          </Body>
        </Fade>
        <div style={{ position: 'absolute', right: 40, top: 170 }}>
          <Minh />
        </div>
      </div>
    </div>
  );
};

export const C05Label: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const rows = [
    { cut: '24', blk: 'A00', r: 0.1, at: cue(3) },
    { cut: '24', blk: 'A01', r: 0.14, at: cue(3) + 12 },
    { cut: '22', blk: 'D01', r: 0.2, at: cue(5) },
  ];
  const third = f >= cue(5);
  const mean = third ? (0.1 + 0.14 + 0.2) / 3 : 0.12;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Bước 4 / 4</Eyebrow>
        <Title size={48} style={{ marginTop: 8 }}>
          Nhãn <Code>cutoff_rank</Code> của một chương trình-năm
        </Title>
      </Fade>
      <Fade at={cue(2)} style={{ marginTop: 18 }}>
        <Formula size={38} tex={String.raw`\text{cutoff\_rank} = \frac{1}{|P|}\sum_{(c,\,b)\in P}\mathrm{rank}_b(c)`} />
      </Fade>
      <div style={{ position: 'absolute', top: 270, left: 0, width: stageW - 40 }}>
        <div style={{ display: 'flex', gap: 20, fontFamily: F.mono, fontSize: 20, color: C.ink2, paddingLeft: 24, opacity: ramp(f, cue(3), cue(3) + 10) }}>
          <span style={{ width: 200 }}>điểm chuẩn</span>
          <span style={{ width: 160 }}>tổ hợp</span>
          <span>rank trên phổ điểm</span>
        </div>
        {rows.map((r) => (
          <div key={r.blk} style={{ display: 'flex', alignItems: 'center', gap: 20, marginTop: 12, padding: '14px 24px', background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 14, opacity: ramp(f, r.at, r.at + 14) }}>
            <span style={{ width: 200, fontFamily: F.serif, fontWeight: 600, fontSize: 40 }}>{r.cut}</span>
            <span style={{ width: 160, fontFamily: F.mono, fontSize: 30 }}>{r.blk}</span>
            <div style={{ width: 420, height: 18, background: C.parchment, borderRadius: 9, position: 'relative' }}>
              <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${(r.r / 0.25) * 100 * ramp(f, r.at + 8, r.at + 26)}%`, background: C.ink, borderRadius: 9 }} />
            </div>
            <span style={{ fontFamily: F.mono, fontSize: 30, fontWeight: 700 }}>{vn(r.r, 2)}</span>
          </div>
        ))}
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 18, marginTop: 26, paddingLeft: 24, opacity: ramp(f, cue(4), cue(4) + 14) }}>
          <span style={{ fontFamily: F.sans, fontSize: 26, color: C.ink2 }}>trung bình {third ? '3' : '2'} cặp =</span>
          <span style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 72, color: C.accent }}>{vn(mean, third ? 3 : 2)}</span>
        </div>
      </div>
      <Fade at={cue(6)} style={{ position: 'absolute', bottom: 0, width: stageW - 40 }}>
        <Body size={24} color={C.ink2}>
          Mỗi tổ hợp là một cửa vào ngang nhau. Cái giá: nhãn không phản ánh riêng tổ hợp nào.
        </Body>
      </Fade>
    </div>
  );
};

export const C05Prior: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const tl = ramp(f, cue(4), cue(4) + 30);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={48}>
          <Code>score_prior</Code>: điểm cũ, phổ điểm mới
        </Title>
      </Fade>
      <Fade at={cue(1)} style={{ marginTop: 14 }}>
        <Body size={26} color={C.ink2}>
          Giữ nguyên điểm chuẩn thô năm ngoái, năm nay mức đó là top bao nhiêu?
        </Body>
      </Fade>
      <svg width={1728} height={480} style={{ position: 'absolute', top: 150 }}>
        <DistRuler x={330} y={180} w={1000} h={130} mean={meanForShare(0.1)} drawAt={cue(2)} shadeAt={cue(2) + 20} label="năm ngoái" share={10} />
        <DistRuler x={330} y={420} w={1000} h={130} mean={meanForShare(0.18)} drawAt={cue(2) + 30} shadeAt={cue(2) + 50} label="năm nay" share={18} />
      </svg>
      <div style={{ position: 'absolute', right: 0, top: 260, opacity: ramp(f, cue(3), cue(3) + 14), textAlign: 'right' }}>
        <div style={{ fontFamily: F.mono, fontSize: 22, color: C.ink2 }}>score_prior_delta</div>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 64, color: C.accent }}>+0,08</div>
        <div style={{ fontFamily: F.sans, fontSize: 20, color: C.ink2 }}>chỉ do độ khó đề</div>
      </div>
      <svg width={1728} height={90} style={{ position: 'absolute', bottom: 0, opacity: tl > 0 ? 1 : 0 }}>
        <line x1={40} y1={40} x2={40 + 1500 * tl} y2={40} stroke={C.ink} strokeWidth={2} />
        {[
          { x: 300, t: 'tháng 7: có phổ điểm', c: C.good },
          { x: 900, t: 'sau đó: công bố điểm chuẩn', c: C.ink2 },
        ].map((m) => (
          <g key={m.t} opacity={ramp(f, cue(4) + (m.x / 1500) * 30, cue(4) + (m.x / 1500) * 30 + 10)}>
            <circle cx={40 + m.x} cy={40} r={9} fill={m.c} />
            <text x={40 + m.x + 18} y={30} fontFamily={F.sans} fontSize={22} fill={m.c}>
              {m.t}
            </text>
          </g>
        ))}
      </svg>
      <div style={{ position: 'absolute', left: 0, top: 590 }}>
        <Minh>phổ điểm mô phỏng</Minh>
      </div>
    </div>
  );
};

/* ---------------- Chương 6: đặc trưng ---------------- */

export const C06Pacf: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const pacf = data.pacf as Record<string, number>[];
  const H = 380;
  const y0 = 470;
  const sy = (v: number) => y0 - v * H;
  const bars = pacf.map((p) => ({ lag: p['bậc'], v: p['PACF'], ci: p['CI 95%'] }));
  const pBars = ramp(f, cue(3), cue(3) + 26);
  const lagOn = ramp(f, cue(5), cue(5) + 14);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>Năm ngoái gần như quyết định năm nay</Title>
      </Fade>
      <Fade at={cue(2)} style={{ marginTop: 12 }}>
        <Body size={24} color={C.ink2}>
          PACF bậc k: liên hệ với nhãn k năm trước, sau khi trừ ảnh hưởng các năm gần hơn.
        </Body>
      </Fade>
      <svg width={760} height={600} style={{ position: 'absolute', top: 130, left: 0 }}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t} opacity={ramp(f, cue(1), cue(1) + 14)}>
            <line x1={80} y1={sy(t)} x2={700} y2={sy(t)} stroke={C.line} />
            <text x={66} y={sy(t) + 6} textAnchor="end" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
              {vn(t, 2)}
            </text>
          </g>
        ))}
        {bars.map((b, i) => {
          const x = 140 + i * 190;
          const h = b.v * H * pBars;
          return (
            <g key={b.lag}>
              <rect x={x} y={y0 - h} width={110} height={h} fill={i === 0 ? C.accent : C.ink} />
              <rect x={x - 10} y={sy(b.ci)} width={130} height={b.ci * H} fill={C.blueSoft} opacity={pBars} />
              <text x={x + 55} y={y0 - h - 14} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={26} fill={i === 0 ? C.accent : C.ink} opacity={pBars}>
                {vn(b.v, 3)}
              </text>
              <text x={x + 55} y={y0 + 34} textAnchor="middle" fontFamily={F.mono} fontSize={22} fill={C.ink2} opacity={ramp(f, cue(1), cue(1) + 14)}>
                bậc {b.lag}
              </text>
            </g>
          );
        })}
        <text x={700} y={y0 + 70} textAnchor="end" fontFamily={F.sans} fontSize={18} fill={C.ink2} opacity={pBars}>
          dải xanh: ngưỡng ý nghĩa ±{vn(bars[0].ci, 3)}
        </text>
      </svg>
      <div style={{ position: 'absolute', left: 800, top: 200, width: stageW - 820, opacity: lagOn }}>
        <Eyebrow>Mốc so sánh lag-1</Eyebrow>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginTop: 16 }}>
          <Chip size={26}>2024: 0,15</Chip>
          <span style={{ fontFamily: F.sans, fontSize: 28 }}>→</span>
          <Chip size={26} border={C.accent} color={C.accent}>
            dự báo 2025: 0,15
          </Chip>
        </div>
        <Fade at={cue(6)} style={{ marginTop: 30 }}>
          <Body size={26}>
            Không hơn được lag-1 thì mô hình <Em>không có ích</Em>.
          </Body>
        </Fade>
      </div>
    </div>
  );
};

export const C06Floor: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const t8 = data.top8_marks as Record<string, number>;
  const bars = Object.entries(t8).map(([k, v]) => ({ label: `${vn(Number(k), Number(k) % 1 ? 1 : 0)} điểm`, value: v, color: k === '15.0' ? C.accent : C.ink }));
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>
          Điểm chuẩn dồn về các <Em>ngưỡng sàn tròn</Em>
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 110 }}>
        <Eyebrow style={{ opacity: ramp(f, cue(1), cue(1) + 10) }}>8 mức điểm chuẩn phổ biến nhất (số dòng)</Eyebrow>
        <div style={{ marginTop: 12 }}>
          <HBars bars={bars} at={cue(1)} width={1000} rowH={60} labelW={200} />
        </div>
      </div>
      <div style={{ position: 'absolute', right: 0, top: 140, width: 600 }}>
        <Fade at={cue(2)}>
          <Body size={26}>
            Điểm thô <b>đứng yên</b> ở 15, còn phân vị <b>chạy theo</b> độ khó đề.
          </Body>
        </Fade>
        <Fade at={cue(3)} style={{ marginTop: 40 }}>
          <div style={{ background: C.card, border: `1.5px solid ${C.accent}`, borderRadius: 16, padding: 24 }}>
            <div style={{ fontFamily: F.mono, fontSize: 24, color: C.accent }}>cutoff_floor_lag1 = 1 khi</div>
            <div style={{ fontFamily: F.sans, fontSize: 24, marginTop: 12, lineHeight: 1.5 }}>
              điểm chuẩn năm trước ≤ 18
              <br />
              và là số tròn hoặc số nửa (15; 15,5; 16…)
            </div>
          </div>
        </Fade>
      </div>
    </div>
  );
};

export const C06Peers: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const cx = 560;
  const cy = 380;
  const groups = [
    { t: 'mọi chương trình trường A', x: 140, y: 140, at: cue(1) + 20 },
    { t: 'mọi chương trình Kế toán cả nước', x: 980, y: 140, at: cue(1) + 50 },
    { t: 'cả nhóm ngành Kinh doanh', x: 560, y: 650, at: cue(1) + 80 },
  ];
  const merge = ramp(f, cue(2) + 30, cue(2) + 60);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>Đặc trưng theo trường, ngành, nhóm ngành</Eyebrow>
      </Fade>
      <svg width={1728} height={740} style={{ position: 'absolute', top: 30 }}>
        {groups.map((g) => {
          const p = ramp(f, g.at, g.at + 16);
          return (
            <g key={g.t} opacity={p}>
              <line x1={g.x} y1={g.y} x2={cx} y2={cy} stroke={C.hair} strokeWidth={2} strokeDasharray="6 6" />
              <rect x={g.x - 200} y={g.y - 40} width={400} height={80} rx={40} fill={C.paper} stroke={C.ink} strokeWidth={1.5} />
              <text x={g.x} y={g.y - 2} textAnchor="middle" fontFamily={F.sans} fontSize={22}>
                {g.t}
              </text>
              <text x={g.x} y={g.y + 26} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={C.ink2}>
                trung bình phân vị năm trước
              </text>
            </g>
          );
        })}
        <g opacity={ramp(f, cue(1), cue(1) + 14)}>
          <rect x={cx - 170} y={cy - 50} width={340} height={100} rx={16} fill={C.card} stroke={C.accent} strokeWidth={2.5} />
          <text x={cx} y={cy - 6} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={26}>
            Kế toán · trường A
          </text>
          <text x={cx} y={cy + 26} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
            chương trình cần dự báo
          </text>
        </g>
        <g opacity={merge}>
          <circle cx={1300} cy={420} r={150} fill={C.accentSoft} stroke={C.accent} strokeWidth={2} />
          <circle cx={1300 - 60 * merge} cy={420} r={90} fill="none" stroke={C.ink} strokeWidth={2} strokeDasharray="6 6" />
          <text x={1300} y={300} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.accent}>
            prog_prior
          </text>
          <text x={1240} y={426} textAnchor="middle" fontFamily={F.sans} fontSize={18} fill={C.ink}>
            thông tin nhóm
          </text>
          <text x={1300} y={610} textAnchor="middle" fontFamily={F.sans} fontSize={20} fill={C.ink2}>
            phần lớn đã nằm sẵn bên trong
          </text>
        </g>
      </svg>
    </div>
  );
};

export const C06Trends: React.FC = () => {
  const { cue, stageW } = useScene();
  const f = useCurrentFrame();
  const r = rng(7);
  const peaks = [100, 22, 9, 4, 2];
  const n = 36;
  const series = peaks.map((pk, k) => {
    const raw = Array.from({ length: n }, (_, i) => {
      const season = 1 + 0.45 * Math.sin(((i % 12) - 3.5) * (Math.PI / 6)) + 0.3 * Math.max(0, Math.cos(((i % 12) - 6.5) * (Math.PI / 3)));
      return season * (0.7 + 0.3 * r()) * (1 + k * 0.05);
    });
    const mx = Math.max(...raw);
    return raw.map((v) => Math.round((v / mx) * pk));
  });
  const part2 = ramp(f, cue(5), cue(5) + 16);
  const pS = ramp(f, cue(3), cue(3) + 30);
  const w = stageW - 60;
  const chartH = 300;
  const sx = (i: number) => 40 + (i / (n - 1)) * (w - 80);
  const sy = (v: number) => 420 - (v / 100) * chartH;
  const on = f >= cue(7) ? ['c1', 'c2'] : f >= cue(6) ? ['sum'] : [];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ opacity: 1 - part2, position: 'absolute', inset: 0 }}>
        <Fade at={cue(0)}>
          <Title size={46}>Google Trends: chỉ số tương đối</Title>
        </Fade>
        <Fade at={cue(2)} style={{ marginTop: 14 }}>
          <Formula size={36} tex={String.raw`I_t = c \cdot v_t,\qquad c\ \text{chưa biết}`} />
        </Fade>
        <svg width={stageW} height={560} style={{ position: 'absolute', top: 170 }}>
          <line x1={40} y1={sy(100)} x2={w - 40} y2={sy(100)} stroke={C.accent} strokeDasharray="4 6" opacity={ramp(f, cue(1), cue(1) + 10)} />
          <text x={w - 40} y={sy(100) - 10} textAnchor="end" fontFamily={F.mono} fontSize={18} fill={C.accent} opacity={ramp(f, cue(1), cue(1) + 10)}>
            100 = tháng cao nhất trong cả yêu cầu
          </text>
          <line x1={40} y1={sy(0)} x2={w - 40} y2={sy(0)} stroke={C.ink} strokeWidth={1.5} />
          {series.map((s, k) => (
            <path
              key={k}
              d={s.map((v, i) => `${i ? 'L' : 'M'} ${sx(i).toFixed(1)} ${sy(v).toFixed(1)}`).join(' ')}
              fill="none"
              stroke={k === 0 ? C.accent : C.ink}
              strokeOpacity={k === 0 ? 1 : 0.75 - k * 0.1}
              strokeWidth={k === 0 ? 3 : 2}
              pathLength={1}
              strokeDasharray="1 1"
              strokeDashoffset={1 - pS}
              opacity={pS > 0 ? 1 : 0}
            />
          ))}
          {peaks.slice(1).map((pk, k) => (
            <text key={pk} x={w - 30} y={sy(pk) + 6} fontFamily={F.mono} fontSize={17} fill={C.ink2} opacity={ramp(f, cue(4), cue(4) + 12)}>
              đỉnh {pk}
            </text>
          ))}
        </svg>
        <div style={{ position: 'absolute', top: 620, left: 0, display: 'flex', gap: 24, opacity: ramp(f, cue(4), cue(4) + 14) }}>
          <Chip size={22}>đỉnh trung vị chuỗi phụ: {vn(data.trends.non_leader_peak_median)}</Chip>
          <Chip size={22}>{vn(data.trends.all_zero * 100)}% chuỗi toàn số 0</Chip>
          <Minh>5 chuỗi mô phỏng, một yêu cầu</Minh>
        </div>
      </div>
      <div style={{ opacity: part2, position: 'absolute', inset: 0 }}>
        <Eyebrow>Log tăng trưởng cùng kỳ</Eyebrow>
        <Formula
          size={42}
          style={{ marginTop: 30 }}
          on={on}
          colors={{ c1: C.good, c2: C.good }}
          tex={String.raw`\mathrm{yoy} = \ln\frac{\g{sum}{\sum_{m=1}^{6} I_{y,m}} + s}{\sum_{m=1}^{6} I_{y-1,m} + s}`}
        />
        <Fade at={cue(7)} style={{ marginTop: 50 }}>
          <Formula
            size={36}
            on={['c1', 'c2']}
            colors={{ c1: C.good, c2: C.good }}
            tex={String.raw`s=0:\quad \ln\frac{\g{c1}{c}\cdot\sum v_{y}}{\g{c2}{c}\cdot\sum v_{y-1}} = \ln\frac{\sum v_{y}}{\sum v_{y-1}}`}
          />
        </Fade>
        <Fade at={cue(7) + 40} style={{ marginTop: 40 }}>
          <Body size={24} color={C.ink2}>
            s = 1 tránh chia cho 0, đổi lại hằng số c không còn triệt tiêu hoàn toàn.
          </Body>
        </Fade>
      </div>
    </div>
  );
};

export const C06Window: React.FC = () => {
  const { cue } = useScene();
  const f = useCurrentFrame();
  const se = data.seasonality as Record<string, number>;
  const months = Object.keys(se).map(Number);
  const tf = (data.features as { name: string; group: string; verdict: string }[]).filter((x) => x.group === 'trends');
  const H = 300;
  const y0 = 400;
  const red = f >= cue(3) + 20;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>Vì sao chỉ tháng 1 đến tháng 6?</Title>
      </Fade>
      <svg width={1728} height={480} style={{ position: 'absolute', top: 90 }}>
        <rect x={40} y={60} width={6 * 120} height={y0 - 60 + 40} fill={C.goodSoft} opacity={ramp(f, cue(0) + 20, cue(0) + 36)} />
        <rect x={40 + 6 * 120} y={60} width={2 * 120} height={y0 - 60 + 40} fill={C.badSoft} opacity={ramp(f, cue(2), cue(2) + 14)} />
        <text x={40 + 3 * 120} y={50} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.good} opacity={ramp(f, cue(0) + 20, cue(0) + 36)}>
          cửa sổ đặc trưng
        </text>
        <text x={40 + 7 * 120} y={50} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.bad} opacity={ramp(f, cue(2), cue(2) + 14)}>
          rò rỉ
        </text>
        {months.map((m, i) => {
          const p = ramp(f, cue(1) + i * 2, cue(1) + i * 2 + 18);
          const h = (se[String(m)] / 1.5) * H * p;
          const hot = m === 7 || m === 8;
          return (
            <g key={m}>
              <rect x={40 + i * 120 + 25} y={y0 - h} width={70} height={h} fill={hot ? C.bad : C.ink} />
              <text x={40 + i * 120 + 60} y={y0 + 32} textAnchor="middle" fontFamily={F.mono} fontSize={20} fill={C.ink2}>
                T{m}
              </text>
              <text x={40 + i * 120 + 60} y={y0 - h - 10} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={hot ? C.bad : C.ink2} opacity={p}>
                {vn(se[String(m)], 2)}
              </text>
            </g>
          );
        })}
      </svg>
      <div style={{ position: 'absolute', top: 600, left: 0, display: 'flex', gap: 16, alignItems: 'center', opacity: ramp(f, cue(3), cue(3) + 14) }}>
        {tf.map((t) => (
          <Chip key={t.name} size={22} border={red ? C.bad : C.hair} color={red ? C.bad : C.ink} bg={red ? C.badSoft : C.card}>
            {t.name}
          </Chip>
        ))}
        <span style={{ fontFamily: F.sans, fontSize: 24, color: C.bad, opacity: red ? 1 : 0 }}>cả 4: gây hại</span>
      </div>
      <div style={{ position: 'absolute', top: 120, right: 0 }}>
        <Eyebrow>chỉ số mùa vụ trung bình (1 = bình thường)</Eyebrow>
      </div>
    </div>
  );
};

