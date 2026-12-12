import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { Formula, ramp } from './kit';
import { SCENE_TERMS, TERMS } from './glossary';
import { C, EASE_OUT, F, FPS } from './theme';

export const STAGE_TOP = 120;
export const STAGE_H = 770;
export const TERM_COL_W = 470;

type Line = { text: string; startMs: number; endMs: number };

const f = (ms: number) => Math.round((ms * FPS) / 1000);

/** Dải đầu: chương hiện tại và tiến độ 13 chương */
const Header: React.FC<{ no: number; title: string; total: number }> = ({ no, title, total }) => (
  <div style={{ position: 'absolute', left: 96, right: 96, top: 44, height: 40, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ fontFamily: F.mono, fontSize: 21, color: C.ink2, letterSpacing: 0.3 }}>
      <span style={{ color: C.accent }}>{String(no).padStart(2, '0')}</span>
      <span style={{ margin: '0 12px', color: C.ink3 }}>/</span>
      {title}
    </div>
    <div style={{ display: 'flex', gap: 6 }}>
      {Array.from({ length: total }).map((_, i) => (
        <div key={i} style={{ width: i === no ? 30 : 14, height: 4, borderRadius: 2, background: i < no ? C.ink : i === no ? C.accent : C.line }} />
      ))}
    </div>
  </div>
);

/** Phụ đề: tách câu thành cụm theo dấu câu, chia thời gian theo số ký tự */
const Captions: React.FC<{ lines: Line[]; offsetMs: number }> = ({ lines, offsetMs }) => {
  const frame = useCurrentFrame();
  const now = offsetMs + (frame * 1000) / FPS;
  const line = lines.find((l) => now >= l.startMs && now < l.endMs + 250);
  if (!line) return null;
  const chunks = splitChunks(line.text);
  const totalChars = chunks.reduce((a, c) => a + c.length, 0);
  let acc = line.startMs;
  let text = chunks[chunks.length - 1];
  for (const c of chunks) {
    const d = ((line.endMs - line.startMs) * c.length) / totalChars;
    if (now < acc + d) {
      text = c;
      break;
    }
    acc += d;
  }
  return (
    <div style={{ position: 'absolute', left: 0, right: 0, top: 952, display: 'flex', justifyContent: 'center' }}>
      <div
        style={{
          maxWidth: 1500,
          fontFamily: F.sans,
          fontWeight: 500,
          fontSize: 31,
          lineHeight: 1.32,
          color: C.ink,
          textAlign: 'center',
          background: 'rgba(250,248,245,0.92)',
          padding: '6px 18px',
          borderRadius: 10,
        }}
      >
        {text}
      </div>
    </div>
  );
};

export const splitChunks = (s: string): string[] => {
  const parts = s.match(/(?:[^,.:;?!]|(?<=\d)[,.](?=\d))+[,.:;?!]*/g)?.map((p) => p.trim()).filter(Boolean) ?? [s];
  // gộp cụm quá ngắn, tách cụm quá dài theo từ
  const out: string[] = [];
  for (const p of parts) {
    const last = out[out.length - 1];
    if (last && (last.length < 28 || p.length < 16) && last.length + p.length < 92) out[out.length - 1] = `${last} ${p}`;
    else out.push(p);
  }
  return out.flatMap((p) => {
    if (p.length <= 96) return [p];
    const words = p.split(' ');
    const half = Math.ceil(words.length / 2);
    return [words.slice(0, half).join(' '), words.slice(half).join(' ')];
  });
};

/** Cột thẻ thuật ngữ: thẻ mới nhất to ở trên, thẻ cũ thu gọn bên dưới */
const TermColumn: React.FC<{ sceneId: string; cue: (i: number) => number }> = ({ sceneId, cue }) => {
  const frame = useCurrentFrame();
  const items = (SCENE_TERMS[sceneId] ?? []).map((t) => ({ ...t, at: cue(t.line) })).filter((t) => frame >= t.at - 2);
  if (!items.length) return null;
  const latest = items.length - 1;
  return (
    <div style={{ position: 'absolute', right: 72, top: STAGE_TOP + 10, width: TERM_COL_W - 40, display: 'flex', flexDirection: 'column', gap: 14 }}>
      {items
        .slice()
        .reverse()
        .map((t, idx) => {
          const term = TERMS[t.key];
          const p = ramp(frame, t.at, t.at + 14);
          const big = items.length - 1 - idx === latest;
          return (
            <div
              key={t.key}
              style={{
                opacity: big ? p : 0.75,
                transform: `translateX(${(1 - p) * 30}px)`,
                background: C.card,
                border: `1.5px solid ${big ? C.accent : C.line}`,
                borderLeft: `5px solid ${big ? C.accent : C.hair}`,
                borderRadius: 14,
                padding: big ? '20px 24px' : '10px 18px',
                boxShadow: big ? '0 14px 34px rgba(26,24,22,0.08)' : 'none',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12 }}>
                <div style={{ fontFamily: F.sans, fontWeight: 700, fontSize: big ? 29 : 22, color: C.ink }}>{term.vi}</div>
                <div style={{ fontFamily: F.mono, fontSize: big ? 17 : 15, color: C.ink3 }}>{term.en}</div>
              </div>
              {big ? (
                <>
                  <div style={{ fontFamily: F.sans, fontSize: 23, lineHeight: 1.4, color: C.ink2, marginTop: 10 }}>{term.def}</div>
                  {term.tex ? <Formula tex={term.tex} size={25} style={{ marginTop: 14, textAlign: 'left' }} display={false} /> : null}
                </>
              ) : null}
            </div>
          );
        })}
    </div>
  );
};

export const hasTerms = (sceneId: string) => (SCENE_TERMS[sceneId] ?? []).length > 0;

/** Khung chung của mọi cảnh */
export const SceneFrame: React.FC<{
  sceneId: string;
  no: number;
  title: string;
  total: number;
  lines: Line[];
  sceneStartMs: number;
  durFrames: number;
  cue: (i: number) => number;
  children: React.ReactNode;
}> = ({ sceneId, no, title, total, lines, sceneStartMs, durFrames, cue, children }) => {
  const frame = useCurrentFrame();
  const fadeIn = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: 'clamp', easing: EASE_OUT });
  const fadeOut = interpolate(frame, [durFrames - 9, durFrames], [1, 0], { extrapolateLeft: 'clamp' });
  return (
    <AbsoluteFill>
      <Header no={no} title={title} total={total} />
      <AbsoluteFill style={{ opacity: Math.min(fadeIn, fadeOut) }}>
        {children}
        <TermColumn sceneId={sceneId} cue={cue} />
      </AbsoluteFill>
      <Captions lines={lines} offsetMs={sceneStartMs} />
    </AbsoluteFill>
  );
};

export const msToFrames = f;
