import {interpolate, spring} from 'remotion';
import {alpha, BG, MONO, SANS, TEXT} from '../theme';

/** A ring that drains while the number ticks 3-2-1, with a label pill above. Absolute times (seconds). */
export const Countdown = ({t, fps, cd, accent, label = 'SPOT THE BUG', x = 540, y = 600, size = 230, labelSide = 'top'}) => {
  if (!cd || t < cd.start - 0.25 || t > cd.end + 0.35) return null;
  const inP = interpolate(t, [cd.start - 0.25, cd.start], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const outP = interpolate(t, [cd.end, cd.end + 0.35], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const vis = Math.min(inP, outP);
  const total = Math.max(cd.end - cd.start, 0.1);
  const left = Math.min(Math.max(cd.end - t, 0), total);
  const n = Math.max(1, Math.ceil(left - 1e-6 + (cd.n - total)));        // shows n..1
  const secIn = (t - cd.start) % 1;
  const pulse = spring({frame: Math.round(secIn * fps), fps, config: {damping: 10, stiffness: 300}});
  const r = size / 2 - 14;
  const circ = 2 * Math.PI * r;
  return (
    <div style={{position: 'absolute', left: x - size / 2, top: y - size / 2, width: size, height: labelSide === 'left' ? size : size + 90,
      opacity: vis, transform: `scale(${0.85 + 0.15 * vis})`}}>
      <div style={{position: 'absolute', whiteSpace: 'nowrap',
        ...(labelSide === 'left' ? {top: '50%', right: size + 24, transform: 'translateY(-50%)'}
          : {top: -84, left: '50%', transform: 'translateX(-50%)'}),
        background: accent, color: BG, fontFamily: SANS, fontWeight: 900, fontSize: 38, letterSpacing: 3,
        padding: '12px 28px', borderRadius: 16, boxShadow: `0 10px 40px ${alpha(accent, 0.5)}`}}>{label}</div>
      <svg width={size} height={size} style={{position: 'absolute', top: 0, left: 0}}>
        <circle cx={size / 2} cy={size / 2} r={r + 8} fill={alpha(BG, 0.85)} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={alpha('#ffffff', 0.12)} strokeWidth={14} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={accent} strokeWidth={14} strokeLinecap="round"
          strokeDasharray={circ} strokeDashoffset={circ * (1 - left / total)} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <div style={{position: 'absolute', top: 0, left: 0, width: size, height: size, display: 'flex', alignItems: 'center',
        justifyContent: 'center', fontFamily: MONO, fontWeight: 800, fontSize: size * 0.45, color: TEXT,
        transform: `scale(${1.25 - 0.25 * pulse})`}}>{n}</div>
    </div>
  );
};
