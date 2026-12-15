import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// Every scene slides up and fades in on its cut (the whoosh lands here), and eases out at its end.
export const SceneShell = ({children, first = false}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const enter = first ? 1 : spring({frame, fps, config: {damping: 18, stiffness: 170}});
  const exit = interpolate(frame, [durationInFrames - 5, durationInFrames], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill
      style={{
        opacity: Math.min(enter, exit),
        transform: `translateY(${(1 - enter) * 70}px) scale(${0.97 + 0.03 * enter})`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};
