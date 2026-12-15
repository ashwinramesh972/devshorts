import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {alpha, H, W} from '../theme';

// Dark background with one soft accent glow drifting slowly - never fully static.
export const Background = ({accent}) => {
  const t = useCurrentFrame() / 30;
  const x = W * (0.3 + 0.25 * Math.sin(t * 0.25));
  const y = H * (0.32 + 0.12 * Math.cos(t * 0.18));
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{background: `radial-gradient(900px circle at ${x}px ${y}px, ${alpha(accent, 0.13)}, transparent 70%)`}}
      />
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${alpha('#ffffff', 0.025)} 1px, transparent 1px), linear-gradient(90deg, ${alpha('#ffffff', 0.025)} 1px, transparent 1px)`,
          backgroundSize: '60px 60px',
          maskImage: 'radial-gradient(ellipse at 50% 35%, black 30%, transparent 75%)',
        }}
      />
    </AbsoluteFill>
  );
};
