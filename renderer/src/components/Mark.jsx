import {interpolate, random} from 'remotion';
import {SANS} from '../theme';

const MARKER = '#ffd33d';

// Wobbly hand-drawn loop: an ellipse traced ~1.1 times with a little jitter.
const loopPath = (cx, cy, rx, ry, seed) => {
  const pts = [];
  const steps = 48;
  for (let i = 0; i <= steps * 1.1; i++) {
    const a = -Math.PI * 0.85 + (i / steps) * Math.PI * 2;
    const j = 1 + (random(`${seed}-${i}`) - 0.5) * 0.06;
    pts.push([cx + Math.cos(a) * rx * j, cy + Math.sin(a) * ry * j]);
  }
  return 'M' + pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(' L');
};

/** Circle around a line + arrow + note, drawn like a marker on a whiteboard. Coordinates are absolute. */
export const Mark = ({t, at, box, note, seed = 'mark'}) => {
  if (t < at) return null;
  const draw = interpolate(t, [at, at + 0.55], [0, 1], {extrapolateRight: 'clamp'});
  const arrow = interpolate(t, [at + 0.45, at + 0.8], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const text = interpolate(t, [at + 0.7, at + 0.95], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const cx = box.x + box.w / 2;
  const cy = box.y + box.h / 2;
  const rx = box.w / 2 + 34;
  const ry = box.h / 2 + 26;
  const len = 2 * Math.PI * Math.max(rx, ry) * 1.15;
  // arrow from below-right of the loop out to the note
  // note sits centred under the loop, arrow pointing straight up into it: the camera zoom is centred on
  // the marked line, so a centred note always stays on screen
  const ax0 = cx, ay0 = cy + ry + 8;
  const ax1 = cx, ay1 = ay0 + 105;
  const dir = 1;
  return (
    <>
      <svg style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}} width={1} height={1}>
        <path d={loopPath(cx, cy, rx, ry, seed)} fill="none" stroke={MARKER} strokeWidth={7} strokeLinecap="round"
          strokeDasharray={len} strokeDashoffset={len * (1 - draw)} style={{filter: 'drop-shadow(0 0 6px rgba(255,211,61,0.4))'}} />
        <path d={`M${ax1 + 18} ${ay1} Q ${ax0 + 30} ${ay0 + 55} ${ax0} ${ay0}`} fill="none" stroke={MARKER} strokeWidth={6}
          strokeLinecap="round" strokeDasharray={260} strokeDashoffset={260 * (1 - arrow)} />
        {arrow >= 1 ? (
          <path d={`M${ax0 - 18} ${ay0 + 24} L${ax0} ${ay0} L${ax0 + 20} ${ay0 + 22}`} fill="none" stroke={MARKER} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
        ) : null}
      </svg>
      {note ? (
        <div style={{position: 'absolute', left: ax1, top: ay1 + 6, color: MARKER, fontFamily: SANS, fontWeight: 800,
          fontStyle: 'italic', fontSize: 50, transform: `translateX(-50%) rotate(-4deg) scale(${0.8 + 0.2 * text})`, opacity: text,
          whiteSpace: 'nowrap', textShadow: '0 4px 14px rgba(0,0,0,0.7)'}}>{note}</div>
      ) : null}
    </>
  );
};
