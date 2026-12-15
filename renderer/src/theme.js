// Mirrors src/visuals.py so the animated renderer keeps the channel's look.
// Layout values are live bindings: Short and Long call setLayout() before their scenes render, and every
// component reads these at render time - so the same scene components draw 9:16 Shorts and 16:9 long videos.
const LAYOUTS = {
  short: {W: 1080, H: 1920, MARGIN: 60, CONTENT_TOP: 250, CAPTION_ZONE_TOP: 1160, CONTENT_BOTTOM: 1120,
    HEADER_TOP: 92, HANDLE_TOP: 178, CAPTION_MAX: 88, QUIZ_COLS: 1, CODE_CD_SPACE: 380, CD: null, FOCUS_CENTER: true, FOCUS_MAX_Z: 1.65, CODE_MAX_FS: 52},
  // 16:9: header strip on top, captions along the bottom; countdowns sit bottom-right in the caption strip
  long: {W: 1920, H: 1080, MARGIN: 110, CONTENT_TOP: 160, CAPTION_ZONE_TOP: 840, CONTENT_BOTTOM: 880,
    HEADER_TOP: 40, HANDLE_TOP: 44, CAPTION_MAX: 62, QUIZ_COLS: 2, CODE_CD_SPACE: 0, FOCUS_CENTER: false, FOCUS_MAX_Z: 1.35, CODE_MAX_FS: 64,
    CD: {x: 1920 - 110 - 70, y: 975, size: 140, labelSide: 'left'}},
};
export let LAYOUT = 'short';
export let W = 1080;
export let H = 1920;
export let MARGIN = 60;
export let CAPTION_ZONE_TOP = 1160; // captions live here; the bottom ~400px of a Short is covered by the Shorts UI
export let CONTENT_TOP = 250;
export let CONTENT_BOTTOM = 1120;
export let HEADER_TOP = 92;
export let HANDLE_TOP = 178;
export let CAPTION_MAX = 88;
export let QUIZ_COLS = 1;
export let CODE_CD_SPACE = 380;
export let FOCUS_CENTER = true;     // camera push: centre the highlighted line (9:16) or zoom in place (16:9)
export let FOCUS_MAX_Z = 1.65;
export let CODE_MAX_FS = 52;       // biggest code font (16:9 lessons have room for larger code)
export let CD = null;               // countdown placement override (null = the scene decides)
export let EDITOR_X = 60;
export let EDITOR_W = 960;

export const setLayout = (name) => {
  const l = LAYOUTS[name];
  LAYOUT = name;
  ({W, H, MARGIN, CONTENT_TOP, CAPTION_ZONE_TOP, CONTENT_BOTTOM, HEADER_TOP, HANDLE_TOP, CAPTION_MAX, QUIZ_COLS, CODE_CD_SPACE, CD, FOCUS_CENTER, FOCUS_MAX_Z, CODE_MAX_FS} = l);
  EDITOR_X = MARGIN;
  EDITOR_W = W - 2 * MARGIN;
};
setLayout('short');

export const BG = '#0d1117';
export const PANEL = '#161b22';
export const BORDER = '#30363d';
export const TEXT = '#e6edf3';
export const MUTED = '#8b949e';
export const RED = '#f85149';
export const GREEN = '#3fb950';

export const SANS = "'Inter', 'Ubuntu', 'DejaVu Sans', 'Helvetica Neue', Arial, sans-serif";
export const MONO = "'JetBrains Mono', 'Ubuntu Mono', 'DejaVu Sans Mono', Menlo, monospace";

export const FPS = 30;
export const sec = (s) => Math.max(1, Math.round(s * FPS));

// hex colour + alpha (0..1) -> rgba()
export const alpha = (hex, a) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
};
