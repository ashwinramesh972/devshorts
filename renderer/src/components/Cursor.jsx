import {Easing, interpolate} from 'remotion';

// macOS-style mouse pointer that glides from `from` to `to`, then presses (scales down) at `click`.
export const Cursor = ({t, appear, click, from, to, hideAfter = 0.7}) => {
  if (t < appear || t > click + hideAfter) return null;
  const move = interpolate(t, [appear, click - 0.08], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  const x = from[0] + (to[0] - from[0]) * move;
  const y = from[1] + (to[1] - from[1]) * move - Math.sin(move * Math.PI) * 60; // slight arc, like a hand
  const press = t >= click && t < click + 0.12 ? 0.82 : 1;
  const fade = interpolate(t, [click + hideAfter - 0.25, click + hideAfter], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const appearIn = interpolate(t, [appear, appear + 0.15], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <svg width={56} height={70} viewBox="0 0 28 35" style={{position: 'absolute', left: x - 6, top: y - 4,
      transform: `scale(${press})`, transformOrigin: '6px 4px', opacity: Math.min(fade, appearIn),
      filter: 'drop-shadow(0 6px 10px rgba(0,0,0,0.55))'}}>
      <path d="M3 2 L3 27 L9.5 21 L14 31 L18.5 29 L14 19.5 L23 19.5 Z" fill="white" stroke="black" strokeWidth="2" strokeLinejoin="round" />
    </svg>
  );
};

// Expanding ring where the click landed.
export const ClickRipple = ({t, click, x, y, colour}) => {
  if (t < click || t > click + 0.5) return null;
  const k = (t - click) / 0.5;
  return <div style={{position: 'absolute', left: x - 60 * k, top: y - 60 * k, width: 120 * k, height: 120 * k,
    borderRadius: '50%', border: `4px solid ${colour}`, opacity: 1 - k}} />;
};
