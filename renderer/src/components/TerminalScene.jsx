import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, RED, TEXT, W} from '../theme';
import {SceneTitle, titleHeight} from './CodeScene';
import {typingState} from './CodeView';
import {flash, shake, Window, WIN_BAR} from './Window';

// Terminal: the command types itself after the prompt, Enter, then output streams in (errors red).
export const TerminalScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, typing, line_times: times = [], error} = scene;
  const cmd = visual.command;
  const st = typingState(typing, cmd.length, t);
  const typingDone = !st.typing && t > typing.start;
  const caretOn = st.typing || Math.floor(t * 2) % 2 === 0;

  const longest = Math.max(cmd.length + 5, ...visual.output.map((l) => l.text.length + 1), 20); // +5: '➜ ~ ' prompt
  const fs = Math.max(20, Math.min(34, (W - 2 * MARGIN - 80) / (longest * 0.62)));
  const lh = fs * 1.55;
  const top = CONTENT_TOP + titleHeight(script.title) + 30;
  const height = Math.min(CONTENT_BOTTOM - top, WIN_BAR + 60 + (visual.output.length + 2) * lh + 40);
  const boxTop = top + (CONTENT_BOTTOM - top - height) * 0.35;
  const fl = flash(t, error, 0.7);
  const done = times.length && t > times[times.length - 1] + 0.3;

  return (
    <AbsoluteFill style={{transform: `translateX(${shake(t, error)}px)`}}>
      <SceneTitle title={script.title} />
      <Window top={boxTop} height={height} title={visual.title} accent={script.accent} border={fl ? RED : undefined}
        style={{background: '#010409', boxShadow: fl ? `0 0 ${80 * fl}px ${alpha(RED, 0.55)}` : undefined}}>
        <div style={{padding: '30px 34px', fontFamily: MONO, fontSize: fs, color: TEXT}}>
          <div style={{minHeight: lh, whiteSpace: 'pre-wrap', wordBreak: 'break-all'}}>
            <span style={{color: GREEN, fontWeight: 700}}>➜ </span><span style={{color: script.accent}}>~ </span>
            {cmd.slice(0, st.visible)}
            {!typingDone ? <span style={{display: 'inline-block', width: fs * 0.55, height: fs * 1.1, verticalAlign: 'text-bottom', background: TEXT, opacity: caretOn ? 0.9 : 0}} /> : null}
          </div>
          {visual.output.map((ln, k) => {
            const at = times[k] ?? Infinity;
            if (t < at) return null;
            const inK = interpolate(t, [at, at + 0.1], [0, 1], {extrapolateRight: 'clamp'});
            return <div key={k} style={{minHeight: lh, whiteSpace: 'pre-wrap', color: ln.error ? RED : alpha(TEXT, 0.9), fontWeight: ln.error ? 700 : 400, opacity: inK}}>{ln.text || ' '}</div>;
          })}
          {done ? (
            <div style={{minHeight: lh}}>
              <span style={{color: GREEN, fontWeight: 700}}>➜ </span><span style={{color: script.accent}}>~ </span>
              <span style={{display: 'inline-block', width: fs * 0.55, height: fs * 1.1, verticalAlign: 'text-bottom', background: TEXT, opacity: caretOn ? 0.9 : 0}} />
            </div>
          ) : null}
        </div>
      </Window>
    </AbsoluteFill>
  );
};
