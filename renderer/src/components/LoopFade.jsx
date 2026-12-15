import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {Background} from './Background';
import {BG} from '../theme';

// Seamless loop: in the last ~0.5 s everything fades back to the bare background - exactly what frame 1
// looks like - so when YouTube replays the Short the jump back to the start is invisible.
export const LoopFade = ({accent}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const len = 15;
  const k = interpolate(frame, [durationInFrames - len, durationInFrames - 1], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  if (k <= 0) return null;
  return (
    <AbsoluteFill style={{opacity: k, background: BG}}>
      <Background accent={accent} />
    </AbsoluteFill>
  );
};
