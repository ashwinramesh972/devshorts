import {alpha, BORDER, MARGIN, MONO, MUTED, PANEL, W} from '../theme';

export const WIN_BAR = 64;

// Shared window chrome (traffic lights + title) for terminals, logs and graphs.
export const Window = ({top, height, title, accent, border = BORDER, right = null, children, style = {}}) => (
  <div style={{position: 'absolute', left: MARGIN, top, width: W - 2 * MARGIN, height, background: PANEL,
    border: `2px solid ${border}`, borderRadius: 26, overflow: 'hidden',
    boxShadow: `0 30px 80px rgba(0,0,0,0.45), 0 0 0 1px ${alpha(accent, 0.08)}`, ...style}}>
    <div style={{height: WIN_BAR, display: 'flex', alignItems: 'center', padding: '0 26px', gap: 14,
      borderBottom: `2px solid ${BORDER}`, background: alpha('#ffffff', 0.02)}}>
      {['#ff5f57', '#febc2e', '#28c840'].map((c) => <span key={c} style={{width: 18, height: 18, borderRadius: 9, background: c}} />)}
      <span style={{marginLeft: 18, color: MUTED, fontFamily: MONO, fontSize: 26}}>{title}</span>
      {right ? <span style={{marginLeft: 'auto'}}>{right}</span> : null}
    </div>
    {children}
  </div>
);

// Horizontal shake that decays - used when something errors.
export const shake = (t, at, dur = 0.45, amp = 16) => {
  if (at == null || t < at || t > at + dur) return 0;
  const k = (t - at) / dur;
  return amp * Math.sin((t - at) * 70) * (1 - k);
};

// Short red flash 0..1 after an error.
export const flash = (t, at, dur = 0.6) => (at == null || t < at || t > at + dur ? 0 : 1 - (t - at) / dur);
