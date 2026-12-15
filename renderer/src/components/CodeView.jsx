import {alpha, BORDER, EDITOR_W, EDITOR_X, MONO, MUTED, PANEL, TEXT} from '../theme';

export {EDITOR_W, EDITOR_X} from '../theme';   // live: change with the layout (Short / Long)
export const BAR_H = 64;
export const PAD = 34;
export const LINE = 1.45; // line-height multiplier

const lineChars = (line) => line.reduce((n, [text]) => n + text.length, 0);

// Pick a font size so the code fits the box (monospace ~0.6em per char).
export const fitFont = (lines, availH, max = 42) => {
  const longest = Math.max(1, ...lines.map(lineChars));
  const gutter = gutterWidth(lines.length, max);
  const byWidth = (EDITOR_W - 2 * PAD - gutter) / (longest * 0.6);
  const byHeight = availH / (Math.max(lines.length, 1) * LINE);
  return Math.max(20, Math.min(max, byWidth, byHeight));
};

export const gutterWidth = (count, fs) => String(count).length * 0.6 * fs + 34;
export const editorHeight = (count, fs) => BAR_H + 2 * PAD + count * fs * LINE;

/**
 * One editor window. Shows the first `visible` characters (newlines count as one), plus an optional
 * wrong `typoChar` at the end - that's how typing, the human typo and the backspace are drawn.
 */
export const CodeView = ({
  lines, fs, top, filename, label, labelColour, accent,
  visible = Infinity, typoChar = null, caret = false, caretOn = true,
  highlight = [], focus = 0, dim = 0, right = null,
}) => {
  const gutter = gutterWidth(lines.length, fs);
  const lh = fs * LINE;

  // where each line starts in the flat character stream (newline = 1 char)
  const starts = [];
  let off = 0;
  for (const line of lines) { starts.push(off); off += lineChars(line) + 1; }
  const all = visible === Infinity;
  let caretLine = lines.length - 1;
  if (!all) {
    const idx = lines.findIndex((line, li) => visible <= starts[li] + lineChars(line));
    if (idx >= 0) caretLine = idx;
  }

  const caretEl = (
    <span key="caret" style={{display: 'inline-block', width: Math.max(3, fs * 0.12), height: fs * 1.15, marginLeft: 1,
      verticalAlign: 'text-bottom', background: accent, opacity: caretOn ? 1 : 0, boxShadow: `0 0 10px ${alpha(accent, 0.8)}`}} />
  );

  const rows = lines.map((line, li) => {
    const isHi = highlight.includes(li + 1);
    let remaining = all ? Infinity : Math.max(0, Math.min(visible - starts[li], lineChars(line)));
    const reached = all || visible >= starts[li];
    const spans = [];
    for (let ti = 0; ti < line.length && remaining > 0; ti++) {
      const [text, colour] = line[ti];
      const part = text.slice(0, remaining);
      remaining -= part.length;
      spans.push(<span key={ti} style={{color: colour}}>{part}</span>);
    }
    if (li === caretLine) {
      if (typoChar) spans.push(<span key="typo" style={{color: TEXT}}>{typoChar}</span>);
      if (caret) spans.push(caretEl);
    }
    return (
      <div key={li} style={{display: 'flex', height: lh, alignItems: 'center', position: 'relative',
        opacity: highlight.length && !isHi ? 1 - 0.55 * focus : 1}}>
        {isHi && focus > 0 ? (
          <div style={{position: 'absolute', left: -PAD, right: -PAD, top: 0, bottom: 0,
            background: alpha(accent, 0.17 * focus), borderLeft: `6px solid ${alpha(accent, focus)}`}} />
        ) : null}
        <span style={{width: gutter, flexShrink: 0, color: alpha(MUTED, reached ? 0.55 : 0.18), textAlign: 'right', paddingRight: 30, position: 'relative'}}>
          {li + 1}
        </span>
        <span style={{whiteSpace: 'pre', position: 'relative'}}>{spans}</span>
      </div>
    );
  });

  return (
    <div style={{position: 'absolute', left: EDITOR_X, top, width: EDITOR_W, background: PANEL,
      border: `2px solid ${BORDER}`, borderRadius: 26, overflow: 'hidden', opacity: 1 - dim,
      boxShadow: `0 30px 80px rgba(0,0,0,0.45), 0 0 0 1px ${alpha(accent, 0.08)}`}}>
      <div style={{height: BAR_H, display: 'flex', alignItems: 'center', padding: '0 26px', gap: 14, borderBottom: `2px solid ${BORDER}`, background: alpha('#ffffff', 0.02)}}>
        {['#ff5f57', '#febc2e', '#28c840'].map((c) => <span key={c} style={{width: 18, height: 18, borderRadius: 9, background: c}} />)}
        <span style={{marginLeft: 18, color: MUTED, fontFamily: MONO, fontSize: 26}}>{filename}</span>
        {right ? <span style={{marginLeft: 'auto'}}>{right}</span> : label ? (
          <span style={{marginLeft: 'auto', color: labelColour || accent, fontWeight: 800, fontSize: 26, letterSpacing: 2}}>{label}</span>
        ) : null}
      </div>
      <div style={{padding: PAD, fontFamily: MONO, fontSize: fs, color: TEXT}}>{rows}</div>
    </div>
  );
};

// How many characters are visible at time t (seconds, absolute) - mirrors src/timeline.py keystroke_times.
export const typingState = (typing, total, t) => {
  if (!typing) return {visible: total, typoChar: null, typing: false};
  const {start, cps, typo} = typing;
  const e = t - start;
  if (e < 0) return {visible: 0, typoChar: null, typing: false};
  if (!typo) {
    const n = Math.min(total, Math.floor(e * cps) + 1);
    return {visible: n, typoChar: null, typing: n < total};
  }
  const p = typo.index;
  const tp = p / cps;
  if (e < tp) return {visible: Math.min(p, Math.floor(e * cps) + 1), typoChar: null, typing: true};
  if (e < tp + 1 / cps + typo.hold) return {visible: p, typoChar: typo.char, typing: true};
  const tb = tp + 2 / cps + typo.hold;
  if (e < tb) return {visible: p, typoChar: null, typing: true};
  const n = Math.min(total, p + 1 + Math.floor((e - tb) * cps));
  return {visible: n, typoChar: null, typing: n < total};
};

export const totalChars = (lines) => lines.reduce((n, l) => n + lineChars(l), 0) + Math.max(lines.length - 1, 0);
