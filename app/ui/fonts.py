"""Loads the bundled typeface for this process.

Tk can only set a family Windows knows about, so the font ships with the app
and is handed to GDI privately at startup: nothing is installed, and the font
disappears with the process. Everything falls back to the platform sans if the
file is missing or the call fails, so a broken font never costs a usable window.

Space Grotesk, SIL Open Font License 1.1 — see assets/fonts/OFL.txt.
"""

from __future__ import annotations

import ctypes
import sys

from app.utils.paths import assets_dir

FR_PRIVATE = 0x10

# the named instances of the variable font, as GDI reports them once loaded
DISPLAY = "Space Grotesk"
DISPLAY_LIGHT = "Space Grotesk Light"
DISPLAY_MEDIUM = "Space Grotesk Medium"
FALLBACK = "Segoe UI"

_loaded: bool | None = None


def file() -> object:
    return assets_dir() / "fonts" / "SpaceGrotesk.ttf"


def load() -> bool:
    """Register the bundled face. Safe to call more than once."""
    global _loaded
    if _loaded is not None:
        return _loaded
    _loaded = False
    if sys.platform != "win32":
        return _loaded
    path = file()
    if not path.exists():
        return _loaded
    try:
        gdi = ctypes.WinDLL("gdi32")
        gdi.AddFontResourceExW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        _loaded = bool(gdi.AddFontResourceExW(str(path), FR_PRIVATE, None))
    except Exception:  # noqa: BLE001 - the platform sans is a working fallback
        _loaded = False
    return _loaded


def family(weight: str = "regular") -> str:
    """The family name to hand Tk, or the platform sans if the face is absent."""
    if not load():
        return FALLBACK
    return {"light": DISPLAY_LIGHT, "medium": DISPLAY_MEDIUM}.get(weight, DISPLAY)
