import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CAPTION_ZONE_TOP, CONTENT_TOP, MARGIN, MUTED, TEXT} from '../theme';
import {SceneTitle, titleHeight} from './CodeScene';

// Takeaway: accent bar draws itself, the line lands word by word, the sub-line fades in.
export const TextScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {visual} = scene;
  const words = visual.text.split(' ');
  const size = visual.text.length > 40 ? 82 : 96;
  const bar = interpolate(frame, [0, 12], [0, 1], {extrapolateRight: 'clamp'});
  const subIn = interpolate(frame, [words.length * 3 + 8, words.length * 3 + 20], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const top = CONTENT_TOP + titleHeight(script.title);

  return (
    <AbsoluteFill>
      <SceneTitle title={script.title} />
      <AbsoluteFill style={{top, height: CAPTION_ZONE_TOP - 40 - top, justifyContent: 'center', alignItems: 'center', padding: `0 ${MARGIN + 20}px`}}>
        <div style={{width: 140 * bar, height: 12, borderRadius: 6, background: script.accent, marginBottom: 44}} />
        <div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: `0 ${size * 0.26}px`}}>
          {words.map((w, i) => {
            const s = spring({frame: frame - 4 - i * 3, fps, config: {damping: 13, stiffness: 200}});
            return (
              <span key={i} style={{fontSize: size, fontWeight: 800, color: TEXT, lineHeight: 1.2, display: 'inline-block',
                opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 50}px)`}}>{w}</span>
            );
          })}
        </div>
        {visual.sub ? (
          <div style={{marginTop: 36, color: MUTED, fontSize: 46, textAlign: 'center', opacity: subIn}}>{visual.sub}</div>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
