"""Hands the window frame itself to the design.

The title bar, its text and the window border are drawn by Windows, not by Tk,
and left alone they stay system grey while the app below them is ink -- the
seam that makes an app look assembled. The Desktop Window Manager will take
colours for all three on Windows 11, so the frame becomes one surface with the
window while Snap, the caption buttons and accessibility keep working.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from app.ui import theme

# DwmSetWindowAttribute keys (Windows 11 build 22000 and later)
_CORNER_PREFERENCE = 33
_BORDER_COLOUR = 34
_CAPTION_COLOUR = 35
_TEXT_COLOUR = 36
_ROUND = 2


def _colorref(colour: str) -> int:
    """#rrggbb -> the 0x00bbggrr integer Windows wants."""
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return (b << 16) | (g << 8) | r


def _hwnd(window) -> int | None:
    try:
        handle = window.winfo_id()
    except Exception:  # noqa: BLE001
        return None
    # Tk hands back the client area; the caption belongs to its parent frame
    parent = ctypes.windll.user32.GetParent(handle)
    return parent or handle


def apply(window) -> None:
    """Tint the frame of one window. A no-op anywhere it is not supported."""
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()  # the frame has to exist before it can be told anything
        handle = _hwnd(window)
        if not handle:
            return
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        for key, value in (
            (_CAPTION_COLOUR, _colorref(theme.now(theme.BG))),
            (_TEXT_COLOUR, _colorref(theme.now(theme.TEXT_MUTED))),
            (_BORDER_COLOUR, _colorref(theme.now(theme.RULE))),
            (_CORNER_PREFERENCE, _ROUND),
        ):
            data = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(handle, key, ctypes.byref(data), ctypes.sizeof(data))
    except Exception:  # noqa: BLE001 - an older Windows just keeps its own frame
        pass
