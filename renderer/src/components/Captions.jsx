import {AbsoluteFill, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CAPTION_MAX, CAPTION_ZONE_TOP, W} from '../theme';

// Captions, 1-3 words at a time; the word being spoken right now lights up in the series colour.
export const Captions = ({captions, words, hookEnd, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const chunk = captions.find((c) => c.start >= hookEnd - 0.05 && t >= c.start && t < c.end);
  if (!chunk) return null;

  const chunkWords = words.filter((w) => w.start >= chunk.start - 0.01 && w.start < chunk.end - 0.001);
  const shown = chunk.text.split(' ');
  let current = -1;
  chunkWords.forEach((w, i) => { if (w.start <= t) current = i; });
  const pop = spring({frame: frame - Math.round(chunk.start * fps), fps, config: {damping: 14, stiffness: 260}});
  const size = Math.min(CAPTION_MAX, (W - 160) / (chunk.text.length * 0.66)); // shrink long chunks to fit one line

  return (
    <AbsoluteFill style={{top: CAPTION_ZONE_TOP + 60, height: 260, alignItems: 'center', pointerEvents: 'none'}}>
      <div style={{width: W - 100, textAlign: 'center', whiteSpace: 'nowrap', transform: `scale(${0.85 + 0.15 * pop})`}}>
        {shown.map((word, i) => (
          <span key={i} style={{
            fontSize: size, fontWeight: 900, textTransform: 'uppercase', margin: `0 ${size * 0.14}px`,
            color: i === current ? accent : 'white',
            WebkitTextStroke: `${Math.round(size * 0.18)}px black`, paintOrder: 'stroke fill',
            textShadow: '0 6px 0 rgba(0,0,0,0.6)',
          }}>{word}</span>
        ))}
      </div>
    </AbsoluteFill>
  );
};
