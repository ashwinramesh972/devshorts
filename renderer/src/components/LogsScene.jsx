import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, CONTENT_BOTTOM, CONTENT_TOP, MONO, MUTED, RED, TEXT} from '../theme';
import {SceneTitle, titleHeight} from './CodeScene';
import {flash, shake, Window, WIN_BAR} from './Window';

const LEVEL = {error: RED, warn: '#d29922', info: TEXT};

// `tail -f` style: log lines stream in at the bottom and scroll up; errors land red with a flash + shake.
export const LogsScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, line_times: times = [], error} = scene;

  const top = CONTENT_TOP + titleHeight(script.title) + 30;
  const height = CONTENT_BOTTOM - top;
  const fs = 27;
  const lh = fs * 1.75;
  const fit = Math.floor((height - WIN_BAR - 50) / lh);
  const shown = visual.lines.map((ln, i) => ({...ln, at: times[i] ?? Infinity, i})).filter((ln) => t >= ln.at);
  // smooth scroll: when lines overflow, slide everything up
  const overflow = Math.max(0, shown.length - fit);
  const lastAt = shown.length ? shown[shown.length - 1].at : 0;
  const slide = interpolate(t, [lastAt, lastAt + 0.15], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const offset = (overflow - (overflow > 0 ? slide : 0)) * lh;
  const fl = flash(t, error, 0.7);
  const stamp = (i) => `01:07:${String(20 + i * 2).padStart(2, '0')}`;
  const blink = Math.floor(t * 2) % 2 === 0;

  return (
    <AbsoluteFill style={{transform: `translateX(${shake(t, error)}px)`}}>
      <SceneTitle title={script.title} />
      <Window top={top} height={height} title={`tail -f ${visual.title}`} accent={script.accent} border={fl ? RED : undefined}
        style={{background: '#010409', boxShadow: fl ? `0 0 ${80 * fl}px ${alpha(RED, 0.55)}` : undefined}}
        right={<span style={{color: RED, fontFamily: MONO, fontSize: 24, fontWeight: 700, opacity: blink ? 1 : 0.3}}>● LIVE</span>}>
        <div style={{position: 'absolute', top: WIN_BAR + 20, left: 30, right: 30, bottom: 20, overflow: 'hidden'}}>
          <div style={{transform: `translateY(${-offset}px)`, fontFamily: MONO, fontSize: fs}}>
            {shown.map((ln) => {
              const inK = interpolate(t, [ln.at, ln.at + 0.12], [0, 1], {extrapolateRight: 'clamp'});
              return (
                <div key={ln.i} style={{minHeight: lh, display: 'flex', alignItems: 'center', gap: 18, opacity: inK, paddingLeft: 10,
                  background: ln.level === 'error' ? alpha(RED, 0.16) : 'transparent', borderLeft: ln.level === 'error' ? `5px solid ${RED}` : '5px solid transparent'}}>
                  <span style={{color: alpha(MUTED, 0.8), flexShrink: 0}}>{stamp(ln.i)}</span>
                  <span style={{color: LEVEL[ln.level], fontWeight: ln.level === 'info' ? 400 : 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'}}>{ln.text}</span>
                </div>
              );
            })}
          </div>
        </div>
      </Window>
    </AbsoluteFill>
  );
};
