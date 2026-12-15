import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, BG, BORDER, CONTENT_BOTTOM, CONTENT_TOP, MARGIN, MONO, MUTED, PANEL, SANS, TEXT, W} from '../theme';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

// The end-of-lesson assignment: numbered question cards land one by one as they're read out.
// No answers here on purpose - they come in the next video, so nobody (including the author) can peek.
export const AssignmentScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, question_times: at = []} = scene;
  const accent = script.accent;
  const qs = visual.questions;
  const head = spring({frame, fps, config: {damping: 16, stiffness: 180}});
  const gap = 22;
  const top = CONTENT_TOP + 110;
  const cardH = Math.min(150, (CONTENT_BOTTOM - top - 70 - gap * (qs.length - 1)) / qs.length);
  const last = at.length ? at[at.length - 1] : scene.start;
  const footIn = interpolate(t, [last + 0.6, last + 1.1], [0, 1], clamp);

  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: CONTENT_TOP, left: MARGIN, right: MARGIN, display: 'flex', alignItems: 'center', gap: 24,
        opacity: head, transform: `translateY(${(1 - head) * 30}px)`}}>
        <span style={{background: accent, color: BG, fontFamily: SANS, fontWeight: 900, fontSize: 30, letterSpacing: 4,
          padding: '10px 22px', borderRadius: 12}}>{visual.label || 'YOUR ASSIGNMENT'}</span>
        <span style={{color: TEXT, fontSize: 52, fontWeight: 900}}>{visual.title || 'Answer these without looking anything up'}</span>
      </div>
      {qs.map((q, i) => {
        const s0 = at[i] ?? scene.start;
        if (t < s0) return null;
        const pop = spring({frame: frame - Math.round((s0 - scene.start) * fps), fps, config: {damping: 14, stiffness: 200}});
        return (
          <div key={i} style={{position: 'absolute', left: MARGIN, width: W - 2 * MARGIN, top: top + i * (cardH + gap), height: cardH,
            display: 'flex', alignItems: 'center', gap: 30, padding: '0 34px', borderRadius: 24, background: PANEL,
            border: `2px solid ${BORDER}`, borderLeft: `8px solid ${accent}`,
            opacity: Math.min(1, pop * 1.3), transform: `translateX(${(1 - pop) * 90}px)`}}>
            <span style={{fontFamily: MONO, fontWeight: 900, fontSize: 56, color: accent, width: 70, flexShrink: 0}}>{i + 1}</span>
            <span style={{fontSize: q.length > 90 ? 34 : 40, fontWeight: 700, color: TEXT, lineHeight: 1.3}}>{q}</span>
          </div>
        );
      })}
      <div style={{position: 'absolute', left: MARGIN, right: MARGIN, top: top + qs.length * (cardH + gap) + 10, textAlign: 'center',
        color: MUTED, fontSize: 32, fontWeight: 600, opacity: footIn}}>
        {visual.footer || 'Answers in the next video - write yours down first.'}
      </div>
    </AbsoluteFill>
  );
};
