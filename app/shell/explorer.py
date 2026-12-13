"""Reads the file selection out of the Explorer window the user is looking at.

This is what makes "select a file, press the hotkey" work. Explorer exposes its
windows through the Shell.Application automation object; we ask the foreground
window for its selection and ignore every other open window, so the hotkey can
never pick up files the user is not actually looking at.

Late-bound (dynamic) dispatch is used on purpose: it needs no generated type
library, which would not survive being frozen into a one-file exe.
"""

from __future__ import annotations

import ctypes
from pathlib import Path

# Explorer folder windows; the desktop is a different beast (not an automation
# window) and is deliberately not supported -- the hotkey just opens empty there.
_EXPLORER_CLASSES = {"CabinetWClass", "ExploreWClass"}


def _foreground() -> tuple[int, str]:
    user32 = ctypes.windll.user32
    hwnd = int(user32.GetForegroundWindow())
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return hwnd, buf.value


def selected_paths() -> list[Path]:
    """Files selected in the Explorer window that currently has focus.

    Returns an empty list for anything else -- another app in front, the
    desktop, a folder with nothing selected, or Explorer being unresponsive.
    """
    try:
        hwnd, cls = _foreground()
        if cls not in _EXPLORER_CLASSES:
            return []

        import comtypes
        import comtypes.client

        comtypes.CoInitialize()
        try:
            shell = comtypes.client.CreateObject("Shell.Application", dynamic=True)
            windows = shell.Windows()
            for i in range(windows.Count):
                window = windows.Item(i)
                if window is None:
                    continue
                try:
                    if int(window.HWND) != hwnd:
                        continue
                    items = window.Document.SelectedItems()
                    raw = [items.Item(k).Path for k in range(items.Count)]
                except Exception:  # noqa: BLE001 - a window can close mid-enumeration
                    continue
                # Path entries can also be shell locations ("::{GUID}") rather than files
                return [Path(p) for p in raw if p and Path(p).exists()]
        finally:
            comtypes.CoUninitialize()
    except Exception:  # noqa: BLE001 - never let a shell quirk break the hotkey
        return []
    return []


def expand_selection(paths: list[str]) -> list[str]:
    """Explorer's right-click only passes the file that was clicked.

    When that file is part of a larger selection, convert the whole selection:
    that is what the user had highlighted when they opened the menu.
    """
    if len(paths) != 1:
        return paths
    try:
        clicked = Path(paths[0]).resolve()
        selected = selected_paths()
        if len(selected) > 1 and clicked in {p.resolve() for p in selected}:
            return [str(p) for p in selected]
    except OSError:
        pass
    return paths
