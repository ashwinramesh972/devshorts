import {AbsoluteFill, Freeze, interpolate, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {Hook} from './Hook';
import {BG} from '../theme';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

/**
 * The first seconds: the hook text sits big on top of scene 1's opening frame (frozen, dimmed, a little
 * blurred) - so the video starts on the action, not on an empty screen. As the hook ends, the text lifts
 * away and the scene brightens into its live version with no cut.
 */
export const HookOpening = ({script, words, firstScene, Scene}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const out = Math.min(10, Math.floor(durationInFrames / 3));            // last ~0.33 s: hand over
  const reveal = interpolate(frame, [durationInFrames - out, durationInFrames - 1], [0, 1], {...clamp, easing: Easing.inOut(Easing.cubic)});
  const intro = interpolate(frame, [0, 6], [0, 1], clamp);

  return (
    <AbsoluteFill>
      {firstScene && Scene ? (
        <AbsoluteFill style={{opacity: (0.5 + 0.5 * reveal) * intro, filter: `blur(${4 * (1 - reveal)}px)`,
          transform: `scale(${1.04 - 0.04 * reveal})`}}>
          <Freeze frame={0}>
            <Scene scene={firstScene} script={script} />
          </Freeze>
        </AbsoluteFill>
      ) : null}
      {/* soft dark pool behind the words so they read on any background */}
      <AbsoluteFill style={{opacity: 1 - reveal,
        background: `radial-gradient(ellipse 85% 45% at 50% 42%, ${BG}cc 0%, ${BG}80 55%, transparent 100%)`}} />
      <AbsoluteFill style={{opacity: 1 - reveal, transform: `translateY(${-60 * reveal}px) scale(${1 + 0.04 * reveal})`}}>
        <Hook script={script} words={words} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
