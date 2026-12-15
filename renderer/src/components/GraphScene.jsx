import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {alpha, CONTENT_BOTTOM, CONTENT_TOP, GREEN, MARGIN, MONO, MUTED, RED, TEXT, W} from '../theme';
import {SceneTitle, titleHeight} from './CodeScene';
import {flash, shake, Window, WIN_BAR} from './Window';

const fmt = (v) => (Math.abs(v) >= 1000 ? v.toLocaleString('en-US', {maximumFractionDigits: 0}) : String(Math.round(v)));

// Metric chart that draws itself left to right; the counter follows the line, and crossing the
// threshold turns everything red with a flash and a shake.
export const GraphScene = ({scene, script}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = scene.start + frame / fps;
  const {visual, draw, cross} = scene;
  const pts = visual.points;
  const th = visual.threshold;

  const u = interpolate(t, draw, [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.quad)});
  const fi = u * (pts.length - 1);                       // fractional index reached so far
  const i0 = Math.floor(fi);
  const current = pts.length > 1 ? pts[i0] + (pts[Math.min(i0 + 1, pts.length - 1)] - pts[i0]) * (fi - i0) : pts[0];
  const bad = th != null && current > th;
  const colour = bad ? RED : th != null ? GREEN : script.accent;

  const top = CONTENT_TOP + titleHeight(script.title) + 30;
  const height = CONTENT_BOTTOM - top;
  const chartX = 70, chartY = 250;
  const cw = W - 2 * MARGIN - chartX - 40;
  const ch = height - WIN_BAR - chartY + 30;
  const maxV = Math.max(...pts, th ?? 0) * 1.12;
  const minV = Math.min(0, ...pts);
  const X = (i) => chartX + (cw * i) / Math.max(pts.length - 1, 1);
  const Y = (v) => chartY + ch - ((v - minV) / (maxV - minV || 1)) * ch;

  const drawn = pts.slice(0, i0 + 1).map((v, i) => [X(i), Y(v)]);
  if (fi > i0) drawn.push([X(fi), Y(current)]);
  const line = drawn.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ');
  const area = drawn.length ? `${line} L${drawn[drawn.length - 1][0]} ${chartY + ch} L${chartX} ${chartY + ch} Z` : '';
  const last = drawn[drawn.length - 1] || [chartX, chartY + ch];
  const sx = shake(t, cross, 0.5, 18);
  const fl = flash(t, cross, 0.7);

  return (
    <AbsoluteFill style={{transform: `translateX(${sx}px)`}}>
      <SceneTitle title={script.title} />
      <Window top={top} height={height} title="metrics · live" accent={script.accent} border={fl ? RED : undefined}
        style={{boxShadow: fl ? `0 0 ${80 * fl}px ${alpha(RED, 0.55)}` : undefined}}
        right={<span style={{color: bad ? RED : MUTED, fontFamily: MONO, fontSize: 24, fontWeight: 700}}>{bad ? '● ALERT' : '● OK'}</span>}>
        <div style={{position: 'absolute', top: WIN_BAR + 40, left: 50, color: MUTED, fontSize: 32, fontWeight: 600}}>{visual.label}</div>
        <div style={{position: 'absolute', top: WIN_BAR + 84, left: 50, color: bad ? RED : TEXT, fontSize: 110, fontWeight: 800, fontFamily: MONO, letterSpacing: -2}}>
          {fmt(current)}<span style={{fontSize: 44, color: MUTED, marginLeft: 12}}>{visual.unit}</span>
        </div>
        <svg width={W - 2 * MARGIN} height={height - WIN_BAR} style={{position: 'absolute', top: WIN_BAR, left: 0}}>
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colour} stopOpacity="0.35" />
              <stop offset="100%" stopColor={colour} stopOpacity="0" />
            </linearGradient>
          </defs>
          {[0.25, 0.5, 0.75, 1].map((g) => (
            <line key={g} x1={chartX} x2={chartX + cw} y1={chartY + ch * g} y2={chartY + ch * g} stroke={alpha('#ffffff', 0.06)} strokeWidth={2} />
          ))}
          {th != null ? (
            <>
              <line x1={chartX} x2={chartX + cw} y1={Y(th)} y2={Y(th)} stroke={alpha(RED, 0.8)} strokeWidth={3} strokeDasharray="14 10" />
              <text x={chartX + cw} y={Y(th) - 12} fill={RED} fontSize={26} fontFamily={MONO} textAnchor="end">limit {fmt(th)}{visual.unit}</text>
            </>
          ) : null}
          {area ? <path d={area} fill="url(#fill)" /> : null}
          {line ? <path d={line} fill="none" stroke={colour} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round" /> : null}
          <circle cx={last[0]} cy={last[1]} r={13} fill={colour} />
          <circle cx={last[0]} cy={last[1]} r={13 + 14 * ((t * 1.6) % 1)} fill="none" stroke={colour} strokeWidth={3} opacity={1 - ((t * 1.6) % 1)} />
        </svg>
      </Window>
    </AbsoluteFill>
  );
};
