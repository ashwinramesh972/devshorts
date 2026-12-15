import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CAPTION_ZONE_TOP, CONTENT_TOP, MARGIN, MUTED, TEXT} from '../theme';

// The hook: a punchy headline (hook_text) or the spoken words popping in as said; title fades in underneath.
export const Hook = ({script, words}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  // hook_text (optional): a short headline in DIFFERENT words from the spoken hook - it lands fast, word
  // by word, and the spoken line shows in the captions underneath. Without it, the spoken words pop in as said.
  const headline = script.hook_text ? script.hook_text.split(' ') : null;
  const hookWords = headline || script.hook_words;   // display words (markup already stripped)
  // headline: first word already up on frame 1 (the Shorts feed shows it), the rest land 0.1 s apart
  const timings = headline ? headline.map((_, i) => ({start: -0.2 + i * 0.1})) : words.slice(0, hookWords.length);
  const size = headline ? (script.hook_text.length > 28 ? 104 : 124) : hookWords.join(' ').length > 48 ? 84 : 100;
  const lineIn = interpolate(t, [0.1, 0.6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{top: CONTENT_TOP, height: CAPTION_ZONE_TOP - CONTENT_TOP, justifyContent: 'center', padding: `0 ${MARGIN + 10}px`}}>
      <div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: `0 ${size * 0.28}px`}}>
        {hookWords.map((w, i) => {
          const start = timings[i]?.start ?? i * 0.3;
          const local = frame - Math.round(start * fps);
          const pop = spring({frame: local, fps, config: {damping: 12, stiffness: 220}});
          return (
            <span
              key={i}
              style={{
                fontSize: size,
                fontWeight: headline ? 900 : 800,
                lineHeight: 1.12,
                color: headline && i === hookWords.length - 1 ? script.accent : TEXT,
                opacity: local < 0 ? 0 : Math.min(1, pop * 1.4),
                transform: `translateY(${(1 - pop) * 40}px) scale(${0.7 + 0.3 * pop})`,
                display: 'inline-block',
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      <div style={{margin: '46px auto 0', height: 10, width: 220 * lineIn, borderRadius: 5, background: script.accent}} />
      <div style={{marginTop: 36, textAlign: 'center', color: MUTED, fontSize: 46, fontWeight: 500, opacity: lineIn}}>{script.title}</div>
    </AbsoluteFill>
  );
};
