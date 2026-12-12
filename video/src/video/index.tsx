import React from 'react';
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame } from 'remotion';
import timing from '../../data/timing.json';
import { SceneCtx, ramp } from './kit';
import { hasTerms, msToFrames, SceneFrame, STAGE_H, STAGE_TOP, TERM_COL_W } from './Frame';
import { SCENES } from './scenes';
import { C, F } from './theme';

type Line = { text: string; startMs: number; endMs: number };
type SceneT = { id: string; startMs: number; endMs: number; lines: Line[] };
type ChapterT = { title: string; no: number; durationMs: number; scenes: SceneT[] };

const T = timing as unknown as Record<string, ChapterT>;
export const CHAPTER_IDS = Object.keys(T).sort();
const TOTAL = 13;

export const chapterFrames = (id: string) => msToFrames(T[id].durationMs);
export const TOTAL_FRAMES_1212 = CHAPTER_IDS.reduce((a, id) => a + chapterFrames(id), 0);

const Paper: React.FC = () => (
  <AbsoluteFill style={{ background: C.paper }}>
    <svg width="100%" height="100%" style={{ position: 'absolute', inset: 0, opacity: 0.05 }}>
      <filter id="grain">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" />
        <feColorMatrix values="0 0 0 0 0.1  0 0 0 0 0.09  0 0 0 0 0.08  0 0 0 0.9 0" />
      </filter>
      <rect width="100%" height="100%" filter="url(#grain)" />
    </svg>
  </AbsoluteFill>
);

const ChapterCard: React.FC<{ no: number; title: string }> = ({ no, title }) => {
  const frame = useCurrentFrame();
  const p = ramp(frame, 2, 26);
  const q = ramp(frame, 10, 34);
  const out = ramp(frame, 82, 96, 1, 0);
  return (
    <AbsoluteFill style={{ opacity: out }}>
      <div style={{ position: 'absolute', left: 160, top: 300 }}>
        <div style={{ fontFamily: F.mono, fontSize: 26, color: C.ink2, opacity: p }}>{no === 0 ? "Mở đầu" : `Chương ${no} trên 12`}</div>
        <div
          style={{
            fontFamily: F.serif,
            fontWeight: 500,
            fontSize: 260,
            lineHeight: 1,
            color: C.accent,
            marginTop: 10,
            opacity: p,
            transform: `translateY(${(1 - p) * 24}px)`,
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {String(no).padStart(2, '0')}
        </div>
        <div style={{ height: 2, width: 1200 * q, background: C.ink, marginTop: 18 }} />
        <div style={{ fontFamily: F.serif, fontWeight: 600, fontSize: 92, color: C.ink, marginTop: 26, opacity: q, letterSpacing: -1 }}>{title}</div>
      </div>
    </AbsoluteFill>
  );
};

const Missing: React.FC<{ id: string }> = ({ id }) => (
  <div style={{ fontFamily: F.mono, fontSize: 30, color: C.bad }}>Thiếu cảnh: {id}</div>
);

export const Chapter: React.FC<{ id: string }> = ({ id }) => {
  const ch = T[id];
  const cardFrames = msToFrames(ch.scenes[0]?.startMs ?? 0);
  return (
    <AbsoluteFill style={{ fontFamily: F.sans }}>
      <Paper />
      <Audio src={staticFile(`long/2026-12-12/audio/${id}.mp3`)} />
      <Sequence durationInFrames={cardFrames}>
        <ChapterCard no={ch.no} title={ch.title} />
      </Sequence>
      {ch.scenes.map((sc) => {
        const from = msToFrames(sc.startMs);
        const dur = msToFrames(sc.endMs) - from;
        const Comp = SCENES[sc.id];
        const terms = hasTerms(sc.id);
        const stageW = terms ? 1920 - 96 - TERM_COL_W - 40 : 1728;
        const cue = (i: number) => msToFrames((sc.lines[Math.min(i, sc.lines.length - 1)]?.startMs ?? sc.startMs) - sc.startMs);
        const end = (i: number) => msToFrames((sc.lines[Math.min(i, sc.lines.length - 1)]?.endMs ?? sc.endMs) - sc.startMs);
        return (
          <Sequence key={sc.id} from={from} durationInFrames={dur} name={sc.id}>
            <SceneCtx.Provider value={{ cue, end, dur, stageW }}>
              <SceneFrame
                sceneId={sc.id}
                no={ch.no}
                title={ch.title}
                total={TOTAL}
                lines={sc.lines}
                sceneStartMs={sc.startMs}
                durFrames={dur}
                cue={cue}
              >
                <div style={{ position: 'absolute', left: 96, top: STAGE_TOP, width: stageW, height: STAGE_H }}>
                  {Comp ? <Comp /> : <Missing id={sc.id} />}
                </div>
              </SceneFrame>
            </SceneCtx.Provider>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

export const StudyVideo1212: React.FC = () => {
  let from = 0;
  return (
    <AbsoluteFill>
      {CHAPTER_IDS.map((id) => {
        const d = chapterFrames(id);
        const el = (
          <Sequence key={id} from={from} durationInFrames={d} name={id}>
            <Chapter id={id} />
          </Sequence>
        );
        from += d;
        return el;
      })}
    </AbsoluteFill>
  );
};
