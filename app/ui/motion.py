"""Motion for a Tk interface: eased colour and value tweens driven by `after`.

Tk has no compositor and no widget opacity, so the materials here are colour,
geometry on a canvas, and timing. Every tween starts from a state that is
already correct on screen and ends on an explicit final value, so a cancelled,
skipped or reduced-motion run leaves the interface right rather than blank.
"""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk

from app.ui import theme

FRAME_MS = 16  # one tick per display frame at 60 Hz

# Durations, by how much consequence the change carries.
FEEDBACK = 110   # a control acknowledging a click or a hover
STATE = 190      # a routine state change
TRANSITION = 320  # a view or layout change
AUTHORED = 620   # the one sequence that is allowed to be noticed


def ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def ease_out_expo(t: float) -> float:
    """Confident arrival: most of the distance is covered immediately."""
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def ease_in_out(t: float) -> float:
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def reduced_motion() -> bool:
    """Windows' own animation switch (Settings → Accessibility → Visual effects).

    The desktop equivalent of prefers-reduced-motion: when the user has turned
    animations off system-wide, tweens jump straight to their final value and
    the meaning still lands, because nothing is conveyed by movement alone.
    """
    if sys.platform != "win32":
        return False
    try:
        enabled = ctypes.c_int()
        ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
        return bool(ok) and not enabled.value
    except Exception:  # noqa: BLE001 - motion must never be the thing that breaks
        return False


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def mix(start: str, end: str, t: float) -> str:
    """Blend two #rrggbb colours. Tk's only real fade."""
    a, b = _rgb(start), _rgb(end)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class Tween:
    """One running animation, owned by the widget it draws into.

    Starting a second tween on the same widget and key cancels the first, so a
    value that changes twice in quick succession never has two writers.
    """

    _running: dict[tuple[int, str], "Tween"] = {}

    def __init__(self, widget, duration: int, step, *, key: str = "", ease=ease_out_cubic, done=None):
        self._widget = widget
        self._duration = max(1, duration)
        self._step = step
        self._ease = ease
        self._done = done
        self._key = (id(widget), key)
        self._job = None
        self._elapsed = 0

    def start(self) -> "Tween":
        previous = Tween._running.get(self._key)
        if previous is not None:
            previous.cancel()
        if reduced_motion():
            self._finish()
            return self
        Tween._running[self._key] = self
        self._tick()
        return self

    def cancel(self) -> None:
        if self._job is not None:
            try:
                self._widget.after_cancel(self._job)
            except (tk.TclError, ValueError):
                pass
            self._job = None
        Tween._running.pop(self._key, None)

    def _finish(self) -> None:
        Tween._running.pop(self._key, None)
        try:
            self._step(1.0)
            if self._done:
                self._done()
        except tk.TclError:
            pass  # the widget went away mid-animation

    def _tick(self) -> None:
        self._elapsed += FRAME_MS
        progress = min(1.0, self._elapsed / self._duration)
        try:
            self._step(self._ease(progress))
        except tk.TclError:
            self.cancel()
            return
        if progress >= 1.0:
            Tween._running.pop(self._key, None)
            self._job = None
            if self._done:
                try:
                    self._done()
                except tk.TclError:
                    pass
            return
        try:
            self._job = self._widget.after(FRAME_MS, self._tick)
        except tk.TclError:
            self.cancel()


def tween(widget, duration: int, step, *, key: str = "", ease=ease_out_cubic, done=None) -> Tween:
    return Tween(widget, duration, step, key=key, ease=ease, done=done).start()


def fade(widget, option: str, start: str, end: str, duration: int = STATE, *, ease=ease_out_cubic) -> Tween:
    """Tween one colour option of a CustomTkinter widget."""
    def step(t: float) -> None:
        widget.configure(**{option: mix(start, end, t)})

    return tween(widget, duration, step, key=option, ease=ease)


def _text_colour(widget) -> str | None:
    try:
        value = widget.cget("text_color")
    except Exception:  # noqa: BLE001 - not every widget carries one
        return None
    if isinstance(value, (list, tuple)):  # CustomTkinter keeps (light, dark)
        value = value[1] if len(value) > 1 else value[0]
    return value if isinstance(value, str) and value.startswith("#") else None


def reveal(container, duration: int = FEEDBACK, *, floor: float = 0.72) -> None:
    """Settle a screen's text in from the ink behind it.

    Short, and it starts from legible rather than from nothing: switching
    screens in a tool should read as the content arriving, not as a load.
    Only labels: a button's colour says what state it is in, and that belongs
    to the code that owns the state, not to a transition.
    """
    import customtkinter as ctk

    targets: list[tuple[object, str]] = []

    def walk(widget) -> None:
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                colour = _text_colour(child)
                if colour:
                    targets.append((child, colour))
            walk(child)

    walk(container)
    if not targets:
        return

    def step(t: float) -> None:
        for widget, colour in targets:
            widget.configure(text_color=mix(mix(colour, theme.INK, floor), colour, t))

    tween(container, duration, step, key="reveal", ease=ease_out_cubic)
