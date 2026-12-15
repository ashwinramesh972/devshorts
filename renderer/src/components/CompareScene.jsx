import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {alpha, BORDER, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, MUTED, PANEL, RED, TEXT, W} from '../theme';
import {BAR_H, fitFont, LINE, PAD} from './CodeView';
import {SceneTitle, titleHeight} from './CodeScene';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

// Diff swap: one editor shows the "before" code. At the swap the changed lines turn red and get struck
// through, then collapse away while the fixed lines grow in, green. Unchanged lines never move.
export const CompareScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, swap} = scene;
  const rows = visual.diff;

  const strike = interpolate(t, [swap, swap + 0.35], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  const morph = interpolate(t, [swap + 0.45, swap + 0.95], [0, 1], {...clamp, easing: Easing.inOut(Easing.cubic)});
  const glow = interpolate(t, [swap + 0.95, swap + 2.4], [1, 0.35], clamp);
  const after = morph > 0.5;

  const areaTop = CONTENT_TOP + titleHeight(script.title) + 40;
  const maxRows = Math.max(rows.filter((r) => r.kind !== 'add').length, rows.filter((r) => r.kind !== 'del').length, 1);
  const availH = CONTENT_BOTTOM - areaTop - BAR_H - 2 * PAD;
  // width: every row + room for the -/+ marker column; height: the taller of before/after
  const widest = rows.map((r) => [['   ', ''], ...r.tokens]);
  const fs = Math.min(fitFont(widest, availH, 46), availH / (maxRows * LINE));
  const lh = fs * LINE;
  const height = BAR_H + 2 * PAD + maxRows * lh;
  const top = areaTop + Math.max(0, (CONTENT_BOTTOM - areaTop - height) * 0.4);

  return (
    <AbsoluteFill>
      <SceneTitle title={script.title} />
      <div style={{position: 'absolute', left: MARGIN, top, width: W - 2 * MARGIN, background: PANEL,
        border: `2px solid ${BORDER}`, borderRadius: 26, overflow: 'hidden', boxShadow: '0 30px 80px rgba(0,0,0,0.45)'}}>
        <div style={{height: BAR_H, display: 'flex', alignItems: 'center', padding: '0 26px', gap: 14, borderBottom: `2px solid ${BORDER}`, background: alpha('#ffffff', 0.02)}}>
          {['#ff5f57', '#febc2e', '#28c840'].map((c) => <span key={c} style={{width: 18, height: 18, borderRadius: 9, background: c}} />)}
          <span style={{marginLeft: 18, color: MUTED, fontFamily: MONO, fontSize: 26}}>{visual.filename}</span>
          <span style={{marginLeft: 'auto', fontWeight: 800, fontSize: 26, letterSpacing: 2, color: after ? GREEN : strike > 0 ? RED : MUTED}}>
            {after ? (visual.after_label || 'FIXED') : (visual.before_label || 'BEFORE')}
          </span>
        </div>
        <div style={{padding: PAD, fontFamily: MONO, fontSize: fs, color: TEXT}}>
          {rows.map((row, i) => {
            const k = row.kind;
            const h = k === 'same' ? 1 : k === 'del' ? 1 - morph : morph;
            if (h <= 0.001) return null;
            const bg = k === 'del' ? alpha(RED, 0.22 * strike) : k === 'add' ? alpha(GREEN, 0.22 * glow) : 'transparent';
            const mark = k === 'del' && strike > 0 ? '-' : k === 'add' ? '+' : ' ';
            const markColour = k === 'del' ? RED : GREEN;
            return (
              <div key={i} style={{height: lh * h, overflow: 'hidden', position: 'relative', display: 'flex', alignItems: 'center',
                opacity: k === 'add' ? morph : 1}}>
                <div style={{position: 'absolute', left: -PAD, right: -PAD, top: 0, bottom: 0, background: bg,
                  borderLeft: k !== 'same' ? `6px solid ${alpha(markColour, k === 'del' ? strike : glow)}` : 'none'}} />
                <span style={{width: fs * 1.2, color: markColour, fontWeight: 800, position: 'relative', flexShrink: 0}}>{mark}</span>
                <span style={{whiteSpace: 'pre', position: 'relative', opacity: k === 'del' ? 1 - 0.45 * strike : 1}}>
                  {row.tokens.map(([text, colour], j) => <span key={j} style={{color: colour}}>{text}</span>)}
                  {k === 'del' ? (
                    <span style={{position: 'absolute', left: 0, top: '52%', height: Math.max(3, fs * 0.09), width: `${strike * 100}%`,
                      background: RED, borderRadius: 2}} />
                  ) : null}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
