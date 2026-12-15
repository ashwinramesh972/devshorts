import {AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, BORDER, CD, CODE_MAX_FS, FOCUS_CENTER, FOCUS_MAX_Z, CODE_CD_SPACE, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, MUTED, PANEL, RED, TEXT, W} from '../theme';
import {BAR_H, CodeView, editorHeight, EDITOR_W, EDITOR_X, fitFont, gutterWidth, LINE, PAD, totalChars, typingState} from './CodeView';
import {ClickRipple, Cursor} from './Cursor';
import {Mark} from './Mark';
import {Countdown} from './Countdown';
import {flash, shake} from './Window';

export const titleHeight = (title, size = 58) => Math.ceil(title.length / ((W - 2 * MARGIN) / (size * 0.56))) * size * 1.22;

export const SceneTitle = ({title, size = 58}) => (
  <div style={{position: 'absolute', top: CONTENT_TOP, left: MARGIN, right: MARGIN, color: TEXT, fontSize: size, fontWeight: 800, lineHeight: 1.22}}>
    {title}
  </div>
);

const lineText = (line) => line.map(([s]) => s).join('');
const TERM_FS = 30;
const termHeight = (n) => 56 + 28 + Math.max(n, 1) * TERM_FS * 1.5;

// Code scene: types itself (odd typo included) -> optional: cursor clicks Run, output streams into a terminal
// -> camera pushes in on the highlighted line while the rest dims -> optional marker circle + note.
export const CodeScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const tLocal = frame / fps;
  const t = scene.start + tLocal;                     // absolute time - the timeline is absolute
  const {visual, typing, focus, run: runT, steps} = scene;
  const lines = visual.lines;
  const accent = script.accent;
  const output = visual.run || null;

  const areaTop = CONTENT_TOP + titleHeight(script.title) + 40;
  const termH = output ? termHeight(output.length) + 28 : 0;
  const availH = CONTENT_BOTTOM - areaTop - termH - BAR_H - 2 * PAD;
  const fs = scene.countdown ? fitFont(lines, availH - CODE_CD_SPACE, CODE_MAX_FS) : fitFont(lines, availH, CODE_MAX_FS);
  const height = editorHeight(lines.length, fs);
  const editorTop = areaTop + (scene.countdown ? 0 : Math.max(0, (CONTENT_BOTTOM - areaTop - termH - height) * (output ? 0.25 : 0.4)));

  const state = typingState(typing, totalChars(lines), t);
  const caretOn = state.typing || Math.floor(tLocal * 2) % 2 === 0;
  const lineStart = EDITOR_X + PAD + gutterWidth(lines.length, fs);
  const lh = fs * LINE;

  // camera
  const hi = (visual.highlight || []).filter((n) => n >= 1 && n <= lines.length);
  let transform = `scale(${1 + 0.05 * interpolate(tLocal, [0, scene.end - scene.start], [0, 1])})`;
  let origin = `${W / 2}px ${editorTop + height / 2}px`;
  let p = 0;
  if (hi.length && focus) {
    const inP = spring({frame: frame - Math.round((focus.start - scene.start) * fps), fps, config: {damping: 20, stiffness: 90}});
    const outP = interpolate(t, [focus.end - 0.45, focus.end], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
    p = Math.min(inP, outP);
    const mid = (Math.min(...hi) + Math.max(...hi)) / 2 - 1;      // centre of the highlighted block
    const hy = editorTop + BAR_H + PAD + (mid + 0.5) * lh;
    const lineW = Math.max(...hi.map((n) => lineText(lines[n - 1]).length)) * 0.6 * fs;
    // zoom as much as the line allows (never past the screen edges); long lines just get the dim + highlight
    const Z = Math.max(1, Math.min(FOCUS_MAX_Z, 62 / fs, (W - 2 * MARGIN - 40) / Math.max(lineW + 60, 1)));
    const desiredX = !FOCUS_CENTER ? lineStart : lineW * Z < W - 2 * MARGIN ? (W - lineW * Z) / 2 : MARGIN;   // 16:9: zoom around the line's start
    const targetY = (CONTENT_TOP + CONTENT_BOTTOM) / 2 + 20;
    transform = `translate(${(desiredX - Z * lineStart) * p}px, ${(targetY - Z * hy) * p}px) scale(${1 + (Z - 1) * p})`;
    origin = '0px 0px';
  }

  // narrated line by line ([line N] in the script): the line being explained lights up, the rest dim
  let stepLines = [];
  let stepP = 0;
  if (steps && steps.length) {
    const k = steps.reduce((acc, st, i) => (t >= st.at ? i : acc), -1);
    if (k >= 0) {
      stepLines = steps[k].lines;
      const fadeIn = interpolate(t, [steps[k].at, steps[k].at + 0.25], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
      const prevLit = k > 0 && steps[k - 1].lines.length > 0;
      stepP = stepLines.length ? (prevLit ? 1 : fadeIn) : 0;
      if (!stepLines.length && prevLit) {                       // [line 0]: fade back to the whole code
        stepLines = steps[k - 1].lines;
        stepP = 1 - fadeIn;
      }
    }
  }

  // run button + terminal
  const btn = {x: EDITOR_X + EDITOR_W - 96, y: editorTop + BAR_H / 2};
  const clicked = runT && t >= runT.click;
  const pressed = runT && t >= runT.click && t < runT.click + 0.15;
  const runButton = output ? (
    <span style={{display: 'inline-flex', alignItems: 'center', gap: 8, padding: '6px 18px', borderRadius: 10,
      background: clicked ? GREEN : alpha(GREEN, 0.18), color: clicked ? '#0d1117' : GREEN, fontWeight: 800, fontSize: 24,
      transform: `scale(${pressed ? 0.9 : 1})`, fontFamily: MONO}}>▶ Run</span>
  ) : null;
  const termIn = runT ? spring({frame: frame - Math.round((runT.click + 0.15 - scene.start) * fps), fps, config: {damping: 18, stiffness: 150}}) : 0;
  const errShake = runT ? shake(t, runT.error) : 0;
  const errFlash = runT ? flash(t, runT.error) : 0;
  const termTop = editorTop + height + 28;

  // marker: a loop around the marked line's code (indentation skipped)
  let markBox = null;
  if (visual.mark && scene.mark_at != null) {
    const n = Math.min(Math.max(visual.mark.line, 1), lines.length);
    const text = lineText(lines[n - 1]);
    const indent = (text.length - text.trimStart().length) * 0.6 * fs;
    markBox = {x: lineStart + indent, y: editorTop + BAR_H + PAD + (n - 1) * lh, w: Math.max(text.trim().length, 4) * 0.6 * fs, h: lh};
  }

  return (
    <AbsoluteFill style={{transform: `translateX(${errShake}px)`}}>
      <div style={{opacity: 1 - p}}><SceneTitle title={script.title} /></div>
      <AbsoluteFill style={{transform, transformOrigin: origin}}>
        <CodeView
          lines={lines} fs={fs} top={editorTop} accent={accent}
          filename={visual.filename} label={visual.label} labelColour={accent} right={runButton}
          visible={state.visible} typoChar={state.typoChar} caret caretOn={caretOn}
          highlight={steps && steps.length ? stepLines : hi} focus={steps && steps.length ? stepP : p}
        />
        {markBox ? <Mark t={t} at={scene.mark_at} box={markBox} note={visual.mark.note} seed={`${script.id}-${scene.index}`} /> : null}
      </AbsoluteFill>

      {output && runT ? (
        <div style={{position: 'absolute', left: MARGIN, top: termTop, width: W - 2 * MARGIN, height: termHeight(output.length),
          background: '#010409', border: `2px solid ${errFlash ? RED : BORDER}`, borderRadius: 22, overflow: 'hidden',
          opacity: termIn * (1 - p), transform: `translateY(${(1 - termIn) * 80}px)`,
          boxShadow: errFlash ? `0 0 ${60 * errFlash}px ${alpha(RED, 0.6)}` : '0 20px 60px rgba(0,0,0,0.5)'}}>
          <div style={{height: 56, display: 'flex', alignItems: 'center', padding: '0 24px', color: MUTED, fontFamily: MONO, fontSize: 24,
            borderBottom: `2px solid ${BORDER}`, background: PANEL}}>TERMINAL · output</div>
          <div style={{padding: '14px 26px', fontFamily: MONO, fontSize: TERM_FS}}>
            {output.map((ln, k) => {
              const at = runT.lines[k] ?? Infinity;
              if (t < at) return null;
              const inK = interpolate(t, [at, at + 0.12], [0, 1], {extrapolateRight: 'clamp'});
              return (
                <div key={k} style={{height: TERM_FS * 1.5, whiteSpace: 'pre', overflow: 'hidden', color: ln.error ? RED : TEXT, opacity: inK,
                  fontWeight: ln.error ? 700 : 400, transform: `translateX(${(1 - inK) * -20}px)`}}>{ln.text || ' '}</div>
              );
            })}
          </div>
        </div>
      ) : null}

      {scene.countdown ? (
        <Countdown t={t} fps={fps} cd={scene.countdown} accent={accent} label={visual.prompt || 'SPOT THE BUG'}
          {...(CD || {x: W / 2, y: editorTop + height + Math.max(200, (CONTENT_BOTTOM - editorTop - height) / 2 + 40)})} />
      ) : null}

      {output && runT ? (
        <>
          <ClickRipple t={t} click={runT.click} x={btn.x} y={btn.y} colour={GREEN} />
          <Cursor t={t} appear={runT.cursor} click={runT.click} from={[W * 0.62, CONTENT_BOTTOM - 40]} to={[btn.x, btn.y + 6]} />
        </>
      ) : null}
    </AbsoluteFill>
  );
};
