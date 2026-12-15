import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, BORDER, CAPTION_ZONE_TOP, CD, QUIZ_COLS, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, MUTED, PANEL, RED, SANS, TEXT, W} from '../theme';
import {BAR_H, CodeView, editorHeight, fitFont, PAD} from './CodeView';
import {Countdown} from './Countdown';

const LETTERS = ['A', 'B', 'C', 'D'];

// "What does this print?" - code, then answer cards pop in, countdown, then the right one lights up green.
export const QuizScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, options_at: at = [], countdown, reveal} = scene;
  const accent = script.accent;
  const revealed = t >= reveal;

  const qTop = CONTENT_TOP;
  const optH = 92, optGap = 18;
  const cols = QUIZ_COLS;                                   // 16:9: options in a 2x2 grid under the code
  const rows = Math.ceil(visual.options.length / cols);
  const optsH = rows * (optH + optGap);
  const optW = (W - 2 * MARGIN - (cols - 1) * 24) / cols;
  const codeTop = qTop + (cols > 1 ? 110 : 150);
  const availH = CONTENT_BOTTOM - codeTop - optsH - 40 - BAR_H - 2 * PAD;
  const fs = visual.lines.length ? fitFont(visual.lines, availH, 46) : 0;
  const codeH = visual.lines.length ? editorHeight(visual.lines.length, fs) : 0;
  const optTop = codeTop + codeH + 36;

  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: qTop, left: MARGIN, right: MARGIN, textAlign: 'center', color: TEXT,
        fontFamily: SANS, fontWeight: 900, fontSize: cols > 1 ? 60 : 70, lineHeight: 1.15}}>{visual.question}</div>
      {visual.lines.length ? (
        <CodeView lines={visual.lines} fs={fs} top={codeTop} accent={accent} filename={visual.filename} />
      ) : null}
      {visual.options.map((opt, i) => {
        const s0 = at[i] ?? scene.start;
        if (t < s0) return null;
        const pop = spring({frame: frame - Math.round((s0 - scene.start) * fps), fps, config: {damping: 13, stiffness: 220}});
        const right = i === visual.answer;
        const glow = revealed ? interpolate(t, [reveal, reveal + 0.25], [0, 1], {extrapolateRight: 'clamp'}) : 0;
        const border = revealed ? (right ? GREEN : BORDER) : BORDER;
        return (
          <div key={i} style={{position: 'absolute', left: MARGIN + (i % cols) * (optW + 24), width: optW, top: optTop + Math.floor(i / cols) * (optH + optGap), height: optH,
            display: 'flex', alignItems: 'center', gap: 24, padding: '0 28px', borderRadius: 22, background: right && revealed ? alpha(GREEN, 0.18 * glow) : PANEL,
            border: `3px solid ${border}`, opacity: Math.min(1, pop * 1.3) * (revealed && !right ? 1 - 0.55 * glow : 1),
            transform: `translateX(${(1 - pop) * 80}px) scale(${right && revealed ? 1 + 0.03 * glow : 1})`,
            boxShadow: right && revealed ? `0 0 ${40 * glow}px ${alpha(GREEN, 0.45)}` : 'none'}}>
            <span style={{width: 56, height: 56, borderRadius: 14, background: right && revealed ? GREEN : alpha('#ffffff', 0.08),
              color: right && revealed ? '#0d1117' : MUTED, fontFamily: SANS, fontWeight: 900, fontSize: 32,
              display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{right && revealed ? '✓' : LETTERS[i]}</span>
            <span style={{fontFamily: MONO, fontSize: 40, color: TEXT, whiteSpace: 'pre'}}>{opt}</span>
            {revealed && !right ? <span style={{marginLeft: 'auto', color: alpha(RED, 0.8), fontSize: 40, fontWeight: 900}}>✗</span> : null}
          </div>
        );
      })}
      <Countdown t={t} fps={fps} cd={countdown} accent={accent} label="YOUR ANSWER?"
        {...(CD || {x: W / 2, y: CAPTION_ZONE_TOP + 190, size: 190})} />{/* captions are empty during the thinking pause */}
    </AbsoluteFill>
  );
};
