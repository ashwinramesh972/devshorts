import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {alpha, BG, HANDLE_TOP, HEADER_TOP, LAYOUT, MARGIN, MONO, MUTED, TEXT} from '../theme';

// The fixed frame every video shares: progress bar, series pill, wordmark, live 1AM clock, handle.
export const BrandHeader = ({script, brand, duration}) => {
  const frame = useCurrentFrame();
  const t = frame / 30;
  const accent = script.accent;

  // clock starts at 1:07:12 AM and really ticks; the colon blinks once a second
  const total = 7 * 60 + 12 + Math.floor(t);
  const mm = String(Math.floor(total / 60)).padStart(2, '0');
  const ss = String(total % 60).padStart(2, '0');
  const colon = Math.floor(t * 2) % 2 === 0 ? 1 : 0.25;

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div style={{position: 'absolute', top: 0, left: 0, height: 8, width: `${Math.min(t / duration, 1) * 100}%`, background: accent}} />

      <div style={{position: 'absolute', top: HEADER_TOP, left: MARGIN, right: LAYOUT === 'long' && brand?.handle ? MARGIN + 260 : MARGIN, display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 22}}>
          <div style={{background: accent, color: BG, fontWeight: 800, fontSize: 32, letterSpacing: 2, padding: '12px 24px', borderRadius: 14}}>
            {script.label}
          </div>
          <div style={{color: MUTED, fontWeight: 700, fontSize: 28, letterSpacing: 4}}>THE 1AM DEV</div>
        </div>
        <div style={{fontFamily: MONO, fontSize: 34, color: TEXT, background: alpha('#ffffff', 0.06), padding: '10px 18px', borderRadius: 12, display: 'flex', alignItems: 'center', gap: 10}}>
          <span style={{width: 12, height: 12, borderRadius: 6, background: accent, boxShadow: `0 0 14px ${accent}`, opacity: colon}} />
          <span>1</span>
          <span style={{opacity: colon}}>:</span>
          <span>{mm}</span>
          <span style={{opacity: colon}}>:</span>
          <span>{ss}</span>
          <span style={{color: MUTED, fontSize: 26}}>AM</span>
        </div>
      </div>

      {brand?.handle ? (
        <div style={{position: 'absolute', top: HANDLE_TOP + (LAYOUT === 'long' ? 14 : 0), right: MARGIN, color: MUTED, fontSize: 28, fontWeight: 600}}>{brand.handle}</div>
      ) : null}
    </AbsoluteFill>
  );
};
