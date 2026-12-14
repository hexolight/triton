"""Pieces that paint themselves and therefore have to repaint on a theme change.

CustomTkinter swaps a (light, dark) pair for us, but a plain Tk widget, a
canvas and anything drawn with Pillow take one colour and keep it. Those live
here, each registered with the theme so the switch reaches them too.
"""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from app.ui import theme


class Hairline(tk.Frame):
    """The one-pixel cut this interface is built from.

    A CustomTkinter frame draws itself on a canvas and renders nothing at a
    single pixel tall, so the rules are plain Tk frames -- which means they
    need telling when the palette changes.
    """

    def __init__(self, master, token=None, **kw):
        self._token = token if token is not None else theme.RULE
        super().__init__(master, height=1, bd=0, highlightthickness=0,
                         bg=theme.now(self._token), **kw)
        theme.on_change(self._repaint)
        self.bind("<Destroy>", lambda _e: theme.forget(self._repaint), add="+")

    def _repaint(self) -> None:
        try:
            self.configure(bg=theme.now(self._token))
        except tk.TclError:
            theme.forget(self._repaint)


def heading(master, text: str, size: int, token=None, *, weight: str = "Medium",
            tracking: float = 0.0, **kw) -> ctk.CTkLabel:
    """Display type, drawn rather than set, with a real label as the fallback."""
    from app.ui import icons

    token = theme.TEXT if token is None else token
    image = icons.lettering(text, token, size, weight, tracking)
    if image is not None:
        return ctk.CTkLabel(master, text="", image=image, **kw)
    return ctk.CTkLabel(master, text=text, text_color=token,
                        font=(theme.FONT_DISPLAY, size), **kw)
