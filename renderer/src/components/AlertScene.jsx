import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, CONTENT_BOTTOM, CONTENT_TOP, MUTED, RED, SANS, TEXT, W} from '../theme';

// 1AM lock screen: the phone buzzes and alert notifications slide in one by one.
export const AlertScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, alert_times: times = []} = scene;

  const phoneW = 600;
  const phoneH = Math.min(CONTENT_BOTTOM - CONTENT_TOP - 20, 900);
  const left = (W - phoneW) / 2;
  const top = CONTENT_TOP + (CONTENT_BOTTOM - CONTENT_TOP - phoneH) / 2;

  // vibration: short jitter after each alert
  const buzz = times.reduce((acc, at) => (t >= at && t < at + 0.45 ? acc + Math.sin((t - at) * 95) * 9 * (1 - (t - at) / 0.45) : acc), 0);
  const lit = times.some((at) => t >= at) ? 1 : 0.55;           // screen wakes on the first alert

  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left, top, width: phoneW, height: phoneH, borderRadius: 70, background: '#05070b',
        border: '10px solid #2b3036', boxShadow: `0 40px 120px rgba(0,0,0,0.6), 0 0 ${80 * lit}px ${alpha(RED, 0.18 * lit)}`,
        transform: `translateX(${buzz}px) rotate(${buzz * 0.08}deg)`, overflow: 'hidden'}}>
        <div style={{position: 'absolute', inset: 0, opacity: lit,
          background: `radial-gradient(circle at 30% 20%, ${alpha(script.accent, 0.35)}, transparent 60%), radial-gradient(circle at 80% 90%, ${alpha('#8957e5', 0.35)}, transparent 55%), #0b0f17`}} />
        <div style={{position: 'absolute', top: 18, left: '50%', width: 150, height: 40, marginLeft: -75, borderRadius: 20, background: '#000'}} />
        <div style={{position: 'absolute', top: 110, width: '100%', textAlign: 'center', color: TEXT, opacity: 0.4 + 0.6 * lit, fontFamily: SANS}}>
          <div style={{fontSize: 30, fontWeight: 600, color: alpha(TEXT, 0.8)}}>{visual.date || 'Wednesday'}</div>
          <div style={{fontSize: 160, fontWeight: 300, letterSpacing: -4, lineHeight: 1.05}}>{visual.clock}</div>
        </div>
        <div style={{position: 'absolute', top: 400, left: 28, right: 28, display: 'flex', flexDirection: 'column', gap: 18}}>
          {visual.alerts.map((a, i) => {
            const at = times[i] ?? Infinity;
            if (t < at) return null;
            const s = spring({frame: frame - Math.round((at - scene.start) * fps), fps, config: {damping: 14, stiffness: 180}});
            return (
              <div key={i} style={{background: alpha('#2d333b', 0.82), backdropFilter: 'blur(10px)', borderRadius: 30, padding: '22px 24px',
                display: 'flex', gap: 20, alignItems: 'flex-start', transform: `translateY(${(1 - s) * -60}px) scale(${0.92 + 0.08 * s})`, opacity: s,
                border: `1px solid ${alpha('#ffffff', 0.08)}`}}>
                <div style={{width: 64, height: 64, borderRadius: 16, background: RED, color: 'white', fontSize: 40, fontWeight: 900,
                  display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>!</div>
                <div style={{flex: 1, minWidth: 0}}>
                  <div style={{display: 'flex', justifyContent: 'space-between', color: MUTED, fontSize: 24, fontWeight: 700, textTransform: 'uppercase', letterSpacing: 1}}>
                    <span>{a.app}</span><span style={{textTransform: 'none'}}>{a.time}</span>
                  </div>
                  <div style={{color: TEXT, fontSize: 32, fontWeight: 600, marginTop: 6, lineHeight: 1.25}}>{a.text}</div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
