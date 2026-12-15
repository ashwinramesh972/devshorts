import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, BG, BORDER, CONTENT_BOTTOM, CONTENT_TOP, MARGIN, MONO, MUTED, PANEL, SANS, TEXT, W} from '../theme';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

// Long videos: a chapter card. Left: "CHAPTER 2 / 4" + the title landing word by word.
// Right: the whole chapter list, done ones ticked, the current one lit - viewers always know where they are.
export const ChapterScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {visual} = scene;
  const accent = script.accent;
  const words = visual.title.split(' ');
  const pill = spring({frame, fps, config: {damping: 16, stiffness: 180}});
  const bar = interpolate(frame, [6, 22], [0, 1], clamp);
  const listIn = interpolate(frame, [10, 24], [0, 1], clamp);
  const chapters = visual.chapters || [];
  const listW = chapters.length ? 620 : 0;
  const leftW = W - 2 * MARGIN - (listW ? listW + 80 : 0);
  const size = visual.title.length > 34 ? 76 : 92;
  const midY = (CONTENT_TOP + CONTENT_BOTTOM) / 2;

  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: MARGIN, top: CONTENT_TOP, width: leftW, height: CONTENT_BOTTOM - CONTENT_TOP,
        display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        <div style={{alignSelf: 'flex-start', background: accent, color: BG, fontFamily: SANS, fontWeight: 900, fontSize: 30,
          letterSpacing: 4, padding: '10px 22px', borderRadius: 12, opacity: pill, transform: `translateY(${(1 - pill) * 30}px)`}}>
          CHAPTER {visual.number}{visual.total ? ` / ${visual.total}` : ''}
        </div>
        <div style={{display: 'flex', flexWrap: 'wrap', gap: `0 ${size * 0.26}px`, marginTop: 34}}>
          {words.map((w, i) => {
            const s = spring({frame: frame - 6 - i * 3, fps, config: {damping: 13, stiffness: 200}});
            return (
              <span key={i} style={{fontSize: size, fontWeight: 900, color: TEXT, lineHeight: 1.12, display: 'inline-block',
                opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 50}px)`}}>{w}</span>
            );
          })}
        </div>
        <div style={{width: 180 * bar, height: 10, borderRadius: 5, background: accent, marginTop: 36}} />
        {visual.sub ? (
          <div style={{marginTop: 30, color: MUTED, fontSize: 40, opacity: bar}}>{visual.sub}</div>
        ) : null}
      </div>

      {chapters.length ? (
        <div style={{position: 'absolute', right: MARGIN, top: midY, width: listW, transform: `translateY(-50%) translateX(${(1 - listIn) * 60}px)`,
          opacity: listIn, background: PANEL, border: `2px solid ${BORDER}`, borderRadius: 24, padding: '26px 30px'}}>
          {chapters.map((c, i) => {
            const n = i + 1;
            const current = n === visual.number;
            const done = n < visual.number;
            return (
              <div key={i} style={{display: 'flex', alignItems: 'center', gap: 20, padding: '14px 0',
                borderTop: i ? `1px solid ${alpha('#ffffff', 0.06)}` : 'none', opacity: current ? 1 : done ? 0.55 : 0.4}}>
                <span style={{width: 44, height: 44, borderRadius: 12, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontFamily: MONO, fontWeight: 800, fontSize: 24,
                  background: current ? accent : alpha('#ffffff', 0.07), color: current ? BG : MUTED}}>{done ? '✓' : n}</span>
                <span style={{fontSize: 30, fontWeight: current ? 800 : 600, color: current ? TEXT : MUTED,
                  whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis'}}>{c}</span>
              </div>
            );
          })}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
