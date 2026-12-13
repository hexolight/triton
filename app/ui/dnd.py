"""Drag and drop support, shared by the main window and the quick window.

tkinterdnd2 is optional: without it the windows still work, they just stop
accepting files dropped onto them.
"""

from __future__ import annotations

import customtkinter as ctk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    class DndWindow(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.TkdndVersion = TkinterDnD._require(self)

    DND_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    DndWindow = ctk.CTk  # type: ignore[assignment,misc]
    DND_FILES = None
    DND_AVAILABLE = False


def register(window, on_enter, on_leave, on_drop) -> None:
    """Wire a DndWindow up to three callbacks. A no-op without tkinterdnd2.

    `on_drop` is called with the list of dropped paths.
    """
    if not DND_AVAILABLE:
        return

    def _enter(event):
        on_enter()
        return event.action

    def _leave(event):
        on_leave()
        return event.action

    def _drop(event):
        on_leave()
        on_drop(list(window.tk.splitlist(event.data)))
        return event.action

    window.drop_target_register(DND_FILES)
    window.dnd_bind("<<DropEnter>>", _enter)
    window.dnd_bind("<<DropLeave>>", _leave)
    window.dnd_bind("<<Drop>>", _drop)
