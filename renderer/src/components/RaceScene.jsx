import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, BORDER, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, MUTED, PANEL, RED, SANS, TEXT, W} from '../theme';
import {SceneTitle, titleHeight} from './CodeScene';

const fmt = (ms) => (ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`);
const lineText = (line) => line.map(([s]) => s).join('');

// Split screen: both versions start together; timers race; the fast one finishes with a check, the slow
// one keeps counting and lands red.
export const RaceScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, go, finish, fast} = scene;
  const sides = [visual.left, visual.right];
  const top = CONTENT_TOP + titleHeight(script.title) + 30;
  const colW = (W - 2 * MARGIN - 24) / 2;
  const height = CONTENT_BOTTOM - top;
  const longest = Math.max(...sides.flatMap((sd) => sd.lines.map((l) => lineText(l).length)), 12);
  const fs = Math.max(16, Math.min(30, (colW - 40) / (longest * 0.6)));

  return (
    <AbsoluteFill>
      <SceneTitle title={script.title} />
      {sides.map((side, i) => {
        const done = t >= finish[i];
        const p = interpolate(t, [go, finish[i]], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        const ms = side.ms * p;
        const win = i === fast;
        const colour = done ? (win ? GREEN : RED) : TEXT;
        const stamp = done ? spring({frame: frame - Math.round((finish[i] - scene.start) * fps), fps, config: {damping: 10, stiffness: 240}}) : 0;
        return (
          <div key={i} style={{position: 'absolute', top, left: MARGIN + i * (colW + 24), width: colW, height, background: PANEL,
            borderRadius: 24, border: `3px solid ${done ? colour : BORDER}`, overflow: 'hidden',
            boxShadow: done ? `0 0 50px ${alpha(colour, 0.35)}` : '0 20px 60px rgba(0,0,0,0.4)'}}>
            <div style={{padding: '22px 24px 0', color: done ? colour : MUTED, fontFamily: SANS, fontWeight: 900, fontSize: 34, letterSpacing: 1}}>{side.label}</div>
            <div style={{padding: '18px 24px', fontFamily: MONO, fontSize: fs, lineHeight: 1.45}}>
              {side.lines.map((line, k) => (
                <div key={k} style={{whiteSpace: 'pre'}}>{line.map(([s, c], j) => <span key={j} style={{color: c}}>{s}</span>)}</div>
              ))}
            </div>
            <div style={{position: 'absolute', bottom: 40, left: 0, right: 0, textAlign: 'center'}}>
              <div style={{fontFamily: MONO, fontWeight: 800, fontSize: 64, color: colour}}>{fmt(ms)}</div>
              <div style={{margin: '18px auto 0', width: colW - 70, height: 14, borderRadius: 7, background: alpha('#ffffff', 0.08), overflow: 'hidden'}}>
                <div style={{width: `${p * 100}%`, height: '100%', background: done ? colour : alpha(TEXT, 0.6)}} />
              </div>
            </div>
            {done ? (
              <div style={{position: 'absolute', top: '42%', left: '50%', transform: `translate(-50%, -50%) scale(${stamp}) rotate(-8deg)`,
                width: 150, height: 150, borderRadius: 75, background: colour, color: '#0d1117', fontSize: 96, fontWeight: 900,
                display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: `0 10px 40px ${alpha(colour, 0.6)}`}}>
                {win ? '✓' : '✗'}
              </div>
            ) : null}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};
