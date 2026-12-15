"""Stage: visuals. Renders two 1080x1920 images into jobs/<id>/:
  title.png     - the hook card (while the hook is spoken)
  scene_NN.png  - one card per scene: "code" (optional line highlight), "compare" (before/after), "text" (takeaway)

Run on its own:  python -m src.visuals py-decorators-001
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.styles import get_style_by_name
from pygments.util import ClassNotFound

from src.job_queue import ROOT, get_script, job_dir
from src.speech import clean

W, H = 1080, 1920
MARGIN = 60
CAPTION_ZONE_TOP = 1160  # captions sit here; the bottom ~400px is covered by the Shorts UI

BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
CODE_STYLE = "github-dark"

SERIES_LABEL = {"concept": "PYTHON IN 30s", "incident": "PROD INCIDENT"}
SERIES_ACCENT = {"concept": "#58a6ff", "incident": "#f85149"}

# First match wins: your own fonts in assets/fonts, then Windows, then Linux.
FONT_FILES = {
    "mono": ["JetBrainsMono-Regular.ttf", "consola.ttf", "DejaVuSansMono.ttf"],
    "bold": ["Inter-Bold.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"],
    "regular": ["Inter-Regular.ttf", "segoeui.ttf", "DejaVuSans.ttf"],
}
FONT_DIRS = [ROOT / "assets" / "fonts", Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu")]


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for name in FONT_FILES[kind]:
        for folder in FONT_DIRS:
            path = folder / name
            if path.exists():
                return ImageFont.truetype(str(path), size)
    raise FileNotFoundError(f"No {kind} font found - drop a .ttf into assets/fonts")


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    """Greedy word wrap by pixel width."""
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if draw.textlength(candidate, font=fnt) <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def draw_label(draw, series: str, y: int) -> int:
    """Coloured series pill at the top. Returns the y below it."""
    fnt = font("bold", 34)
    label = SERIES_LABEL.get(series, series.upper())
    width = draw.textlength(label, font=fnt)
    draw.rounded_rectangle((MARGIN, y, MARGIN + width + 48, y + 64), radius=32, fill=SERIES_ACCENT.get(series, MUTED))
    draw.text((MARGIN + 24, y + 32), label, font=fnt, fill=BG, anchor="lm")
    return y + 64


def render_title(script: dict, path: Path) -> None:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    series = script.get("series", "concept")

    hook_font = font("bold", 88)
    lines = wrap(draw, clean(script["hook"]), hook_font, W - 2 * MARGIN)  # no [pause] on screen
    line_h = 112
    block_h = len(lines) * line_h
    y = (H - block_h) // 2 - 120
    for line in lines:
        draw.text((W // 2, y), line, font=hook_font, fill=TEXT, anchor="mt")
        y += line_h

    sub_font = font("regular", 44)
    for line in wrap(draw, script["title"], sub_font, W - 2 * MARGIN):
        y += 20
        draw.text((W // 2, y), line, font=sub_font, fill=MUTED, anchor="mt")
        y += 40

    draw_label(draw, series, 160)
    img.save(path)


def _code_lines(code: str, language: str) -> list[list[tuple[str, str]]]:
    """Split highlighted tokens into lines of (text, colour)."""
    try:
        style = get_style_by_name(CODE_STYLE)
    except ClassNotFound:
        style = get_style_by_name("monokai")
    lexer = get_lexer_by_name(language)
    lines, current = [], []
    for ttype, value in lex(code.expandtabs(4), lexer):
        colour = style.style_for_token(ttype)["color"]
        colour = f"#{colour}" if colour else TEXT
        parts = value.split("\n")
        for i, part in enumerate(parts):
            if part:
                current.append((part, colour))
            if i < len(parts) - 1:
                lines.append(current)
                current = []
    if current:
        lines.append(current)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def get_scenes(script: dict) -> list[dict]:
    """Scenes drive the video. Old single-snippet scripts become one code scene."""
    if script.get("scenes"):
        return script["scenes"]
    return [{"say": script.get("narration", ""), "visual": {"type": "code", "code": script["code"]}}]


def _blend(c1: str, c2: str, t: float) -> str:
    """Mix colour c1 towards c2 by t (0..1)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _header(draw, script: dict) -> int:
    """Series pill + title. Returns the y where content can start."""
    y = draw_label(draw, script.get("series", "concept"), 160) + 40
    title_font = font("bold", 58)
    for line in wrap(draw, script["title"], title_font, W - 2 * MARGIN):
        draw.text((MARGIN, y), line, font=title_font, fill=TEXT)
        y += 72
    return y + 40


PAD, BAR_H = 40, 64
INNER_W = W - 2 * MARGIN - 2 * PAD


def _fit(draw, lines, available_h: int):
    """Largest mono size where the widest line fits the width and all lines fit available_h."""
    for size in range(46, 21, -2):
        mono = font("mono", size)
        line_h = int(size * 1.5)
        widest = max((draw.textlength("".join(t for t, _ in ln), font=mono) for ln in lines), default=0)
        if widest <= INNER_W and line_h * len(lines) <= available_h:
            return mono, line_h
    print("warning: snippet too big - shorten the code")
    return mono, line_h


def _panel(draw, y, lines, mono, line_h, accent, highlight=None, label=None, label_colour=None, pad=PAD) -> int:
    """Editor-window panel with code. highlight = 1-based line numbers to spotlight. Returns bottom y."""
    panel_h = BAR_H + 2 * pad + line_h * len(lines)
    draw.rounded_rectangle((MARGIN, y, W - MARGIN, y + panel_h), radius=24, fill=PANEL, outline=BORDER, width=2)
    for i, dot in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        cx = MARGIN + 40 + i * 36
        draw.ellipse((cx - 10, y + BAR_H // 2 - 10, cx + 10, y + BAR_H // 2 + 10), fill=dot)
    if label:
        lf = font("bold", 30)
        draw.text((W - MARGIN - 32, y + BAR_H // 2), label, font=lf, fill=label_colour or MUTED, anchor="rm")
    draw.line((MARGIN, y + BAR_H, W - MARGIN, y + BAR_H), fill=BORDER, width=2)

    hl = set(highlight or [])
    ty = y + BAR_H + pad
    for n, ln in enumerate(lines, start=1):
        if n in hl:
            top, bottom = ty - line_h * 0.18, ty + line_h * 0.82
            draw.rectangle((MARGIN + 2, top, W - MARGIN - 2, bottom), fill=_blend(PANEL, accent, 0.18))
            draw.rectangle((MARGIN + 2, top, MARGIN + 10, bottom), fill=accent)
        x = MARGIN + PAD
        for text, colour in ln:
            fill = colour if (not hl or n in hl) else _blend(colour, PANEL, 0.6)
            draw.text((x, ty), text, font=mono, fill=fill)
            x += draw.textlength(text, font=mono)
        ty += line_h
    return y + panel_h


def render_code_scene(script: dict, visual: dict, path: Path) -> None:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    accent = SERIES_ACCENT.get(script.get("series", "concept"), MUTED)
    y = _header(draw, script)
    lines = _code_lines(visual["code"], visual.get("language", script.get("language", "python")))
    mono, line_h = _fit(draw, lines, CAPTION_ZONE_TOP - 40 - y - BAR_H - 2 * PAD)
    _panel(draw, y, lines, mono, line_h, accent, highlight=visual.get("highlight"))
    img.save(path)


def render_compare_scene(script: dict, visual: dict, path: Path) -> None:
    """Before/after: two stacked panels, same font size so they line up."""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    accent = SERIES_ACCENT.get(script.get("series", "concept"), MUTED)
    y = _header(draw, script)
    lang = visual.get("language", script.get("language", "python"))
    before = _code_lines(visual["before"], lang)
    after = _code_lines(visual["after"], lang)
    gap, pad = 28, 22
    # split the height in proportion to line counts, so a 3-line "before" doesn't waste space
    total_h = CAPTION_ZONE_TOP - 40 - y - gap - 2 * (BAR_H + 2 * pad)
    mono, line_h = _fit(draw, before + after, total_h)
    y = _panel(draw, y, before, mono, line_h, accent, label=visual.get("before_label", "BEFORE"), label_colour="#f85149", pad=pad)
    _panel(draw, y + gap, after, mono, line_h, accent, label=visual.get("after_label", "AFTER"), label_colour="#3fb950", pad=pad)
    img.save(path)


def render_text_scene(script: dict, visual: dict, path: Path) -> None:
    """Big one-line takeaway, centred between the header and the caption zone."""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    accent = SERIES_ACCENT.get(script.get("series", "concept"), MUTED)
    top = _header(draw, script)

    big = font("bold", 96)
    lines = wrap(draw, visual["text"], big, W - 2 * MARGIN - 40)
    sub_font = font("regular", 46)
    sub_lines = wrap(draw, visual["sub"], sub_font, W - 2 * MARGIN - 40) if visual.get("sub") else []
    block_h = len(lines) * 120 + (30 + len(sub_lines) * 60 if sub_lines else 0)
    y = top + (CAPTION_ZONE_TOP - 40 - top - block_h) // 2

    draw.rectangle((W // 2 - 60, y - 50, W // 2 + 60, y - 40), fill=accent)
    for line in lines:
        draw.text((W // 2, y), line, font=big, fill=TEXT, anchor="mt")
        y += 120
    y += 30
    for line in sub_lines:
        draw.text((W // 2, y), line, font=sub_font, fill=MUTED, anchor="mt")
        y += 60
    img.save(path)


def render_fallback_scene(script: dict, visual: dict, path: Path) -> None:
    """Animated-only scene types (alert/graph/logs/terminal) become a plain text card in the classic renderer."""
    kind = visual.get("type")
    if kind == "alert":
        alerts = visual.get("alerts") or [{}]
        text, sub = alerts[0].get("text", "Alert"), alerts[0].get("app", "")
    elif kind == "graph":
        pts = visual.get("points") or [0]
        text, sub = visual.get("label", "Metrics"), f"{pts[0]} -> {max(pts)} {visual.get('unit', '')}".strip()
    elif kind == "logs":
        lines = visual.get("lines") or [""]
        text, sub = next((ln for ln in lines if "error" in ln.lower()), lines[-1])[:60], "logs"
    elif kind == "quiz":
        opts = visual.get("options") or [""]
        text, sub = visual.get("question", "Quiz"), "Answer: " + str(opts[min(visual.get("answer", 0), len(opts) - 1)])
    elif kind == "race":
        l, r = visual.get("left", {}), visual.get("right", {})
        text, sub = f"{l.get('label', 'A')} vs {r.get('label', 'B')}", f"{l.get('ms', '?')} ms vs {r.get('ms', '?')} ms"
    else:
        text, sub = "$ " + str(visual.get("command", "")), str(visual.get("output", "")).splitlines()[-1:] or ""
        sub = sub[0] if isinstance(sub, list) and sub else ""
    render_text_scene(script, {"type": "text", "text": text, "sub": sub}, path)


RENDERERS = {"code": render_code_scene, "compare": render_compare_scene, "text": render_text_scene,
             "alert": render_fallback_scene, "graph": render_fallback_scene,
             "logs": render_fallback_scene, "terminal": render_fallback_scene,
             "quiz": render_fallback_scene, "race": render_fallback_scene}


def run(script_id: str) -> None:
    from src.settings import is_long, renderer
    script = get_script(script_id)
    out = job_dir(script_id)
    if is_long(script) or renderer() == "remotion":
        print("visuals: animated renderer draws every frame - no still cards needed")
        return
    render_title(script, out / "title.png")
    scenes = get_scenes(script)
    for i, scene in enumerate(scenes):
        visual = scene["visual"]
        kind = visual.get("type", "code")
        if kind not in RENDERERS:
            raise ValueError(f"scene {i}: unknown visual type {kind!r} (use: {', '.join(RENDERERS)})")
        RENDERERS[kind](script, visual, out / f"scene_{i:02d}.png")
    print(f"visuals: title.png + {len(scenes)} scene card(s) -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.visuals <script_id>")
    run(sys.argv[1])
