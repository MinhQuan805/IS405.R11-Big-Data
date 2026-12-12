import React from 'react';
import { useCurrentFrame } from 'remotion';
import data from '../../../data/video-data.json';
import { Arrow, Body, Chip, Code, CountUp, Em, Eyebrow, Fade, HBars, ramp, Title, useScene } from '../kit';
import { C, F, vn } from '../theme';

/* ---------------- Chương 3 ---------------- */

export const C03Sources: React.FC = () => {
  const { cue } = useScene();
  const files = [
    { at: cue(1), name: 'score-distribution-2016-2025-ct2006.parquet', big: vn(data.exam_rows_read), unit: 'dòng điểm thí sinh (cả 2 nguồn)' },
    { at: cue(1) + 10, name: 'score-distribution-2025-ct2018.parquet', big: '2025', unit: 'chương trình mới CT2018' },
    { at: cue(2), name: 'cutoff-scores.parquet', big: vn(147671), unit: 'dòng điểm chuẩn, 2010–2026' },
    { at: cue(3), name: 'majors.parquet · score-blocks.parquet', big: '506 · 280', unit: 'ngành · dòng tổ hợp' },
    { at: cue(4), name: 'google-trends/trends.json', big: '879', unit: 'truy vấn, chuỗi tháng 2004–2026' },
  ];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>Năm nguồn dữ liệu thô</Title>
      </Fade>
      <div style={{ position: 'absolute', top: 120, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 22, width: 1728 }}>
        {files.map((f) => (
          <Fade key={f.name} at={f.at}>
            <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 16, padding: '22px 28px', height: 150 }}>
              <div style={{ fontFamily: F.mono, fontSize: 20, color: C.ink2 }}>{f.name}</div>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: 16, marginTop: 18 }}>
                <span style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 54 }}>{f.big}</span>
                <span style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2 }}>{f.unit}</span>
              </div>
            </div>
          </Fade>
        ))}
      </div>
    </div>
  );
};

export const C03Exam: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const subj = ['Toán', 'Văn', 'N.ngữ', 'Lí', 'Hóa', 'Sinh', 'Sử', 'Địa', 'GDCD', 'KTPL', 'Tin', 'CNCN', 'CNNN'];
  const ct2006 = [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0];
  const ct2018 = [1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1];
  const rounds = Object.entries(data.exam_rounds as Record<string, number>);
  const lift = ramp(frame, cue(4), cue(4) + 24);
  const cw = 66;
  const Row: React.FC<{ label: string; mask: number[]; at: number }> = ({ label, mask, at }) => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 4, opacity: ramp(frame, at, at + 14) }}>
      <div style={{ width: 110, fontFamily: F.mono, fontSize: 20, color: C.ink2 }}>{label}</div>
      {mask.map((m, i) => (
        <div key={i} style={{ width: cw, height: 40, borderRadius: 6, background: m ? C.card : 'transparent', border: m ? `1.5px solid ${C.hair}` : `1.5px dashed ${C.ink3}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: F.mono, fontSize: 18, color: m ? C.ink : C.ink3 }}>
          {m ? '8,25' : ''}
        </div>
      ))}
    </div>
  );
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ display: 'flex', gap: 4, marginLeft: 114, opacity: ramp(frame, cue(0), cue(0) + 14) }}>
        {subj.map((s) => (
          <div key={s} style={{ width: cw, fontFamily: F.sans, fontSize: 17, fontWeight: 600, textAlign: 'center' }}>
            {s}
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 10 }}>
        <Row label="CT2006" mask={ct2006} at={cue(0) + 6} />
        <Row label="CT2018" mask={ct2018} at={cue(0) + 12} />
      </div>
      <Fade at={cue(1)} style={{ marginTop: 18 }}>
        <Body size={25} color={C.ink2}>
          Ô nét đứt là <b style={{ color: C.ink }}>để trống</b>, không phải 0 điểm.
        </Body>
      </Fade>
      {/* số dòng theo đợt thi */}
      <div style={{ position: 'absolute', top: 260, left: 0, width: 1728 }}>
        <div style={{ display: 'flex', alignItems: 'flex-end', gap: 14, height: 300 }}>
          {rounds.map(([r, n], i) => {
            const p = ramp(frame, cue(2) + i * 2, cue(2) + i * 2 + 16);
            const h = (n / 1200000) * 240;
            const isDup = r === '20-2';
            const is212 = r === '21-2';
            const hh = Math.max(6, h * p);
            return (
              <div key={r} style={{ width: 104, display: 'flex', flexDirection: 'column', alignItems: 'center', transform: isDup ? `translateY(${-lift * 60}px)` : undefined }}>
                <div style={{ fontFamily: F.mono, fontSize: 15, color: isDup ? C.bad : C.ink2, marginBottom: 6, opacity: p }}>{vn(n)}</div>
                <div style={{ width: 70, height: hh, background: isDup ? (lift > 0 ? C.bad : C.ink) : is212 && frame >= cue(5) ? C.good : C.ink, opacity: isDup ? 1 - lift * 0.3 : 1, borderRadius: 4 }} />
                <div style={{ fontFamily: F.mono, fontSize: 19, marginTop: 8, color: isDup ? C.bad : C.ink }}>{r}</div>
              </div>
            );
          })}
        </div>
        <div style={{ display: 'flex', gap: 30, marginTop: 24 }}>
          <Fade at={cue(3)}>
            <div style={{ background: C.badSoft, borderRadius: 12, padding: '14px 20px', fontFamily: F.sans, fontSize: 24 }}>
              <b style={{ color: C.bad }}>20-2</b> trùng đợt 20: <b>10.857 / 10.857</b> dòng → loại
            </div>
          </Fade>
          <Fade at={cue(5)}>
            <div style={{ background: C.goodSoft, borderRadius: 12, padding: '14px 20px', fontFamily: F.sans, fontSize: 24 }}>
              <b style={{ color: C.good }}>21-2</b> chỉ trùng <b>30 / 12.086</b> → thí sinh thật, giữ
            </div>
          </Fade>
        </div>
      </div>
      <div style={{ position: 'absolute', right: 0, bottom: 0, textAlign: 'right', opacity: ramp(frame, cue(6), cue(6) + 14) }}>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 76, color: C.accent }}>
          <CountUp to={9640366} at={cue(6)} len={40} />
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2 }}>thí sinh trong silver/exam_scores</div>
      </div>
    </div>
  );
};

export const C03Cutoff: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const ci = data.clean_issue as Record<string, number>;
  const total = Object.values(ci).reduce((a, b) => a + b, 0);
  const segs = [
    { k: 'missing_required_field', n: ci.missing_required_field, c: '#8E8A82' },
    { k: 'invalid_year', n: ci.invalid_year, c: '#8E8A82' },
    { k: 'non_positive_mark', n: ci.non_positive_mark, c: '#A8A39A' },
    { k: 'duplicate_row', n: ci.duplicate_row, c: '#C3BEB4' },
    { k: 'hợp lệ (null)', n: ci.valid, c: C.ink },
  ];
  const W = 1600;
  let acc = 0;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>
          Giữ mọi dòng, <Em>đánh dấu</Em> thay vì xóa
        </Title>
      </Fade>
      <Fade at={cue(1)} style={{ marginTop: 18 }}>
        <Body size={26} color={C.ink2}>
          Cột <Code>clean_issue</Code> ghi lỗi đầu tiên của mỗi dòng. Tổng các nhóm = <b style={{ color: C.ink }}>{vn(total)}</b> dòng.
        </Body>
      </Fade>
      <div style={{ position: 'absolute', top: 230, left: 0, width: W, height: 90, display: 'flex', borderRadius: 8, overflow: 'hidden', border: `1.5px solid ${C.ink}` }}>
        {segs.map((s, i) => {
          const at = i < 4 ? cue(3) + i * 14 : cue(4);
          const p = ramp(frame, at, at + 18);
          const w = (s.n / total) * W;
          acc += w;
          return <div key={s.k} style={{ width: Math.max(w, i === 1 ? 3 : 0), background: s.c, opacity: p }} />;
        })}
      </div>
      <div style={{ position: 'absolute', top: 350, left: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
        {segs.map((s, i) => {
          const at = i < 4 ? cue(3) + i * 14 : cue(4);
          return (
            <div key={s.k} style={{ display: 'flex', alignItems: 'center', gap: 16, opacity: ramp(frame, at, at + 14) }}>
              <div style={{ width: 22, height: 22, background: s.c, borderRadius: 4 }} />
              <div style={{ width: 380, fontFamily: F.mono, fontSize: 24 }}>{s.k}</div>
              <div style={{ fontFamily: F.mono, fontSize: 26, fontWeight: 700, color: i === 4 ? C.ink : C.ink2 }}>{vn(s.n)}</div>
            </div>
          );
        })}
      </div>
      <Fade at={cue(5)} style={{ position: 'absolute', right: 0, top: 380, width: 520 }}>
        <div style={{ borderLeft: `4px solid ${C.accent}`, paddingLeft: 22 }}>
          <Body size={28}>Dòng lỗi vẫn ở đó. Luôn đếm lại được đã bỏ bao nhiêu và vì sao.</Body>
        </div>
      </Fade>
    </div>
  );
};

export const C03Repairs: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const Panel: React.FC<{ at: number; n: string; title: string; children: React.ReactNode }> = ({ at, n, title, children }) => (
    <Fade at={at} style={{ width: 540 }}>
      <div style={{ background: C.card, border: `1.5px solid ${C.line}`, borderRadius: 18, padding: 28, height: 520 }}>
        <div style={{ fontFamily: F.mono, fontSize: 22, color: C.accent }}>{n}</div>
        <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: 30, marginTop: 6 }}>{title}</div>
        <div style={{ marginTop: 26 }}>{children}</div>
      </div>
    </Fade>
  );
  const fix1 = ramp(frame, cue(1) + 40, cue(1) + 60);
  const fix2 = ramp(frame, cue(2) + 40, cue(2) + 60);
  const q = ramp(frame, cue(4), cue(4) + 20);
  return (
    <div style={{ position: 'absolute', inset: 0, display: 'flex', gap: 54 }}>
      <Panel at={cue(1)} n="01" title="Ký tự hỏng mã hóa">
        <div style={{ fontFamily: F.mono, fontSize: 30 }}>
          Đi<span style={{ color: C.bad, background: C.badSoft }}>���</span>m thi THPT
        </div>
        <div style={{ fontFamily: F.mono, fontSize: 30, marginTop: 18, opacity: fix1 }}>
          Đi<span style={{ color: C.good, background: C.goodSoft }}>ể</span>m thi THPT
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, marginTop: 30, opacity: fix1, lineHeight: 1.4 }}>
          Sửa khi khớp <b style={{ color: C.ink }}>đúng một</b> tên lành. Khớp từ hai tên trở lên thì để nguyên. 14 biến thể được sửa.
        </div>
      </Panel>
      <Panel at={cue(2)} n="02" title="Mã tổ hợp gõ nhầm">
        <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
          <Chip size={34} border={C.bad} color={C.bad}>
            COO
          </Chip>
          <span style={{ fontFamily: F.sans, fontSize: 30, color: C.ink3, opacity: fix2 }}>→</span>
          <Chip size={34} border={C.good} color={C.good} style={{ opacity: fix2 }}>
            C00
          </Chip>
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, marginTop: 30, opacity: fix2, lineHeight: 1.4 }}>
          Chữ O, I, L thay cho số 0, 1. Chỉ sửa khi mã đã sửa <b style={{ color: C.ink }}>có trong danh mục</b> tổ hợp.
        </div>
      </Panel>
      <Panel at={cue(3)} n="03" title="Môn nhân hệ số">
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 60 }}>18,87</div>
        <svg width={480} height={200} style={{ marginTop: 10, opacity: q }}>
          {[
            { y: 50, max: 30, label: '/30' },
            { y: 140, max: 40, label: '/40' },
          ].map((r) => (
            <g key={r.label}>
              <line x1={20} y1={r.y} x2={400} y2={r.y} stroke={C.ink} strokeWidth={2} />
              <circle cx={20 + (18.87 / r.max) * 380} cy={r.y} r={9} fill={C.accent} />
              <text x={420} y={r.y + 8} fontFamily={F.mono} fontSize={24} fill={C.ink2}>
                {r.label}
              </text>
              <text x={20 + (18.87 / r.max) * 380} y={r.y - 18} textAnchor="middle" fontFamily={F.sans} fontSize={18} fill={C.ink2}>
                {r.max === 30 ? 'trung bình' : 'khá thấp'}
              </text>
            </g>
          ))}
        </svg>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, lineHeight: 1.4, opacity: q }}>
          Không biết thang nào → <b style={{ color: C.ink }}>chỉ gắn cờ</b> <Code>weighted_subject</Code>.
        </div>
      </Panel>
    </div>
  );
};

export const C03Majors: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const leaf = (x: number, y: number, name: string, n: number, at: number, hot = false) => (
    <g opacity={ramp(frame, at, at + 14)}>
      <rect x={x} y={y} width={300} height={74} rx={12} fill={hot ? C.accentSoft : C.card} stroke={hot ? C.accent : C.ink} strokeWidth={hot ? 2.5 : 1.5} />
      <text x={x + 150} y={y + 32} textAnchor="middle" fontFamily={F.mono} fontSize={20} fontWeight={700} fill={hot ? C.accent : C.ink}>
        {name}
      </text>
      <text x={x + 150} y={y + 58} textAnchor="middle" fontFamily={F.mono} fontSize={18} fill={C.ink2}>
        {vn(n)} dòng
      </text>
    </g>
  );
  const q = (x: number, y: number, text: string, at: number) => (
    <g opacity={ramp(frame, at, at + 14)}>
      <rect x={x} y={y} width={380} height={64} rx={32} fill={C.paper} stroke={C.ink} strokeWidth={1.5} />
      <text x={x + 190} y={y + 40} textAnchor="middle" fontFamily={F.sans} fontSize={21}>
        {text}
      </text>
    </g>
  );
  const ex = frame >= cue(4);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <svg width={1728} height={720}>
        {q(40, 20, 'Bao nhiêu ngành chứa mã này?', cue(1))}
        {leaf(20, 160, 'code_not_in_catalog', 20273, cue(2))}
        {leaf(360, 160, 'unique_code', 75400, cue(2) + 10)}
        <Arrow x1={150} y1={86} x2={150} y2={156} at={cue(2)} />
        <text x={160} y={130} fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={ramp(frame, cue(2), cue(2) + 10)}>
          0
        </text>
        <Arrow x1={330} y1={86} x2={480} y2={156} at={cue(2) + 10} />
        <text x={420} y={115} fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={ramp(frame, cue(2) + 10, cue(2) + 20)}>
          1
        </text>
        <Arrow x1={420} y1={52} x2={760} y2={52} at={cue(3)} />
        <text x={560} y={40} fontFamily={F.mono} fontSize={18} fill={C.ink2} opacity={ramp(frame, cue(3), cue(3) + 10)}>
          ≥ 2
        </text>
        {q(770, 20, 'Tên trùng đúng một ngành?', cue(3))}
        {leaf(810, 160, 'exact_title', 9434, cue(3) + 8, ex)}
        <Arrow x1={960} y1={86} x2={960} y2={156} at={cue(3) + 8} color={ex ? C.accent : C.ink} />
        <Arrow x1={1150} y1={52} x2={1260} y2={52} at={cue(5)} />
        {q(1270, 20, 'Cụm tên dài nhất duy nhất?', cue(5))}
        {leaf(1180, 160, 'longest_title_phrase', 1651, cue(5) + 8)}
        {leaf(1420, 300, 'ambiguous', 24958, cue(5) + 16)}
        <Arrow x1={1360} y1={86} x2={1330} y2={156} at={cue(5) + 8} />
        <Arrow x1={1560} y1={86} x2={1570} y2={296} at={cue(5) + 16} />
      </svg>
      <div style={{ position: 'absolute', top: 330, left: 0, width: 1100, opacity: ramp(frame, cue(4), cue(4) + 16) }}>
        <Eyebrow>Ví dụ</Eyebrow>
        <div style={{ display: 'flex', alignItems: 'center', gap: 20, marginTop: 14 }}>
          <Chip size={28}>Kế toán (chất lượng cao)</Chip>
          <span style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2 }}>bỏ ngoặc →</span>
          <Chip size={28} border={C.accent} color={C.accent}>
            Kế toán
          </Chip>
        </div>
        <div style={{ display: 'flex', gap: 14, marginTop: 20, alignItems: 'center' }}>
          <span style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>ứng viên:</span>
          <Chip size={24} border={C.accent} color={C.accent}>
            Kế toán ✓
          </Chip>
          <Chip size={24} color={C.ink3}>
            Kiểm toán
          </Chip>
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2, marginTop: 24 }}>
          Thử tên đã bỏ phần trong ngoặc trước, vì ngoặc thường là ghi chú như “chất lượng cao”, “tiếng Anh”.
        </div>
      </div>
      <div style={{ position: 'absolute', bottom: 0, left: 0, opacity: ramp(frame, cue(5) + 20, cue(5) + 34) }}>
        <Body size={22} color={C.ink2}>
          Số dòng tính trên dòng hợp lệ. Độ chính xác của các phép gán <Em color={C.ink}>chưa được đo</Em>.
        </Body>
      </div>
    </div>
  );
};

export const C03Trends: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const flow = ramp(frame, cue(2), cue(2) + 40);
  const fix = ramp(frame, cue(3) + 30, cue(3) + 50);
  const flow2 = ramp(frame, cue(3) + 50, cue(3) + 85);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={50}>Schema tường minh và mặt trái của nó</Title>
      </Fade>
      <Fade at={cue(1)} style={{ marginTop: 16 }}>
        <Body size={25} color={C.ink2}>
          Không khai báo: Spark tự đoán kiểu. Mảng <Code>regions: []</Code> luôn rỗng → đoán sai, mỗi lần thu thập một kiểu.
        </Body>
      </Fade>
      <svg width={1728} height={480} style={{ position: 'absolute', top: 220 }}>
        <g opacity={ramp(frame, cue(2), cue(2) + 12)}>
          <rect x={0} y={150} width={360} height={90} rx={12} fill={C.card} stroke={C.ink} strokeWidth={1.5} />
          <text x={180} y={205} textAnchor="middle" fontFamily={F.mono} fontSize={26}>
            "max_interest": 100.0
          </text>
        </g>
        <g>
          <rect x={620} y={110} width={400} height={170} rx={16} fill={fix > 0.5 ? C.goodSoft : C.parchment} stroke={fix > 0.5 ? C.good : C.ink} strokeWidth={2} opacity={ramp(frame, cue(2), cue(2) + 12)} />
          <text x={820} y={170} textAnchor="middle" fontFamily={F.sans} fontSize={22} fill={C.ink2} opacity={ramp(frame, cue(2), cue(2) + 12)}>
            schema khai báo
          </text>
          <text x={820} y={225} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={34} fill={fix > 0.5 ? C.good : C.bad} opacity={ramp(frame, cue(2), cue(2) + 12)}>
            {fix > 0.5 ? 'DoubleType' : 'IntegerType'}
          </text>
        </g>
        <circle cx={360 + flow * 260} cy={195} r={9} fill={C.ink} opacity={flow > 0 && flow < 1 ? 1 : 0} />
        <g opacity={ramp(frame, cue(2) + 40, cue(2) + 52) * (1 - fix)}>
          <text x={1260} y={210} fontFamily={F.mono} fontWeight={700} fontSize={44} fill={C.bad}>
            null
          </text>
          <text x={1260} y={250} fontFamily={F.sans} fontSize={21} fill={C.ink2}>
            cả cột, không báo lỗi
          </text>
        </g>
        <circle cx={1020 + flow2 * 220} cy={195} r={9} fill={C.good} opacity={flow2 > 0 && flow2 < 1 ? 1 : 0} />
        <g opacity={ramp(frame, cue(3) + 80, cue(3) + 92)}>
          <text x={1260} y={210} fontFamily={F.mono} fontWeight={700} fontSize={44} fill={C.good}>
            100.0
          </text>
          <text x={1260} y={250} fontFamily={F.sans} fontSize={21} fill={C.ink2}>
            đọc đúng (bản 5.1)
          </text>
        </g>
        <Arrow x1={1030} y1={195} x2={1230} y2={195} at={cue(2) + 34} color={C.ink2} />
      </svg>
      <Fade at={cue(3) + 90} style={{ position: 'absolute', bottom: 0 }}>
        <Body size={23} color={C.ink2}>
          Lỗi này từng sinh ra nhận định sai “mọi chuỗi Trends có đỉnh 100” ở bản 5.0.
        </Body>
      </Fade>
    </div>
  );
};

/* ---------------- Chương 4 ---------------- */

export const C04Funnel: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const sr = data.scope_reason as Record<string, number>;
  const bars = [
    { label: 'other_admission_method', value: sr.other_admission_method, color: C.grey, at: cue(1) },
    { label: 'outside_study_years', value: sr.outside_study_years, color: C.grey, at: cue(1) + 8 },
    { label: 'no_supported_block', value: sr.no_supported_block, color: C.grey, at: cue(2) },
    { label: 'non_university', value: sr.non_university, color: C.grey, at: cue(2) + 5 },
    { label: 'forecast_year', value: sr.forecast_year, color: C.grey, at: cue(2) + 10 },
    { label: 'cutoff_outside_0_30', value: sr.cutoff_outside_0_30, color: C.grey, at: cue(2) + 15 },
    { label: 'weighted_subject', value: sr.weighted_subject, color: C.grey, at: cue(2) + 20 },
    { label: 'trong phạm vi', value: sr.in_scope, color: C.ink, at: cue(3) },
  ];
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Eyebrow>131.716 dòng hợp lệ → scope_reason</Eyebrow>
      </Fade>
      <div style={{ position: 'absolute', top: 60 }}>
        {bars.map((b) => (
          <div key={b.label} style={{ opacity: frame >= b.at ? 1 : 0 }}>
            <HBars bars={[b]} at={b.at} width={1180} max={56000} rowH={62} labelW={360} mono />
          </div>
        ))}
      </div>
      <div style={{ position: 'absolute', right: 0, top: 120, width: 440, opacity: ramp(frame, cue(4), cue(4) + 14) }}>
        <div style={{ fontFamily: F.sans, fontSize: 24, color: C.ink2 }}>gộp theo chương trình và năm</div>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 90, color: C.accent, lineHeight: 1.1, marginTop: 8 }}>
          <CountUp to={data.labelled_program_years} at={cue(4)} len={36} />
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 26 }}>chương trình-năm có nhãn</div>
        <div style={{ fontFamily: F.mono, fontSize: 20, color: C.ink2, marginTop: 6 }}>2016–2025</div>
      </div>
    </div>
  );
};

export const C04History: React.FC = () => {
  const { cue } = useScene();
  const frame = useCurrentFrame();
  const ms = data.model_scope_by_year as Record<string, { in_scope: number; no_latest_cutoff: number; short_history: number }>;
  const years = Object.keys(ms);
  const H = 430;
  const maxT = 5500;
  const sy = (v: number) => (v / maxT) * H;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Fade at={cue(0)}>
        <Title size={46}>
          Lớp lọc thứ hai: <Em>đủ lịch sử</Em> để dự báo
        </Title>
      </Fade>
      <div style={{ position: 'absolute', top: 120, left: 0, display: 'flex', gap: 26, fontFamily: F.sans, fontSize: 22, opacity: ramp(frame, cue(1), cue(1) + 14) }}>
        {[
          ['được dự báo', C.ink],
          ['không có nhãn năm trước', C.grey],
          ['lịch sử < 2 năm', '#E2DCD0'],
        ].map(([t, c]) => (
          <span key={t} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ width: 20, height: 20, background: c, borderRadius: 4, display: 'inline-block' }} />
            {t}
          </span>
        ))}
      </div>
      <svg width={1728} height={560} style={{ position: 'absolute', top: 170 }}>
        {years.map((y, i) => {
          const p = ramp(frame, cue(1) + i * 4, cue(1) + i * 4 + 18);
          const v = ms[y];
          const x = 40 + i * 140;
          const base = H + 20;
          const h1 = sy(v.in_scope) * p;
          const h2 = sy(v.no_latest_cutoff) * p;
          const h3 = sy(v.short_history) * p;
          const hot = y === '2017' && frame >= cue(3);
          return (
            <g key={y}>
              <rect x={x} y={base - h1} width={96} height={h1} fill={C.ink} />
              <rect x={x} y={base - h1 - h2} width={96} height={h2} fill={C.grey} />
              <rect x={x} y={base - h1 - h2 - h3} width={96} height={h3} fill="#E2DCD0" />
              <text x={x + 48} y={base + 34} textAnchor="middle" fontFamily={F.mono} fontSize={21} fill={hot ? C.accent : C.ink}>
                {y === '2026' ? '2026*' : y}
              </text>
              <text x={x + 48} y={base - h1 + (h1 > 30 ? 26 : -8)} textAnchor="middle" fontFamily={F.mono} fontSize={17} fill={h1 > 30 ? C.paper : C.ink} opacity={p}>
                {vn(v.in_scope)}
              </text>
              {hot ? <rect x={x - 8} y={base - h1 - h2 - h3 - 10} width={112} height={h1 + h2 + h3 + 20} fill="none" stroke={C.accent} strokeWidth={2.5} rx={8} /> : null}
            </g>
          );
        })}
      </svg>
      <Fade at={cue(2)} style={{ position: 'absolute', right: 0, top: 0, width: 520 }}>
        <Body size={22} color={C.ink2}>
          Một năm lịch sử cho biết một mức, chưa cho biết chương trình dao động thế nào.
        </Body>
      </Fade>
      <div style={{ position: 'absolute', right: 0, top: 300, textAlign: 'right', width: 280, opacity: ramp(frame, cue(4), cue(4) + 14) }}>
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 64, color: C.accent }}>
          <CountUp to={data.gold_rows} at={cue(4)} len={30} />
        </div>
        <div style={{ fontFamily: F.sans, fontSize: 22, color: C.ink2 }}>dòng gold (2026* là năm dự báo, chưa có nhãn)</div>
      </div>
    </div>
  );
};

