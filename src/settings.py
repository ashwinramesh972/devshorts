"""Settings read from .env, in one place so every stage agrees."""
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def renderer() -> str:
    """'remotion' (animated, default) or 'classic' (still cards). Falls back to classic only if Node is missing."""
    choice = os.getenv("DEVSHORTS_RENDERER", "remotion").strip().lower()
    if choice == "classic":
        return "classic"
    installed = (ROOT / "renderer" / "node_modules" / ".bin" / "remotion").exists()
    if not installed and not shutil.which("npm"):
        print("warning: Node/npm not found - using the classic (non-animated) renderer. "
              "Install Node (nvm install --lts) for animations.")
        return "classic"
    return "remotion"


def sfx_mode() -> str:
    """'subtle' (default), 'full' or 'off' - how much sound design goes on top of the voice."""
    mode = os.getenv("DEVSHORTS_SFX", "subtle").strip().lower()
    return mode if mode in {"subtle", "full", "off"} else "subtle"


def is_long(script: dict) -> bool:
    """Long videos (16:9 lessons) have "format": "long"; everything else is a Short."""
    return str(script.get("format", "short")).lower() == "long"
