"""Motion for a Tk interface: eased colour and value tweens driven by `after`.

Tk has no compositor and no widget opacity, so the materials here are colour,
geometry on a canvas, and timing. Every tween starts from a state that is
already correct on screen and ends on an explicit final value, so a cancelled,
skipped or reduced-motion run leaves the interface right rather than blank.
"""

from __future__ import annotations

import ctypes
import sys
import time
import tkinter as tk

from app.ui import theme

FRAME_MS = 16  # one tick per display frame at 60 Hz

# Durations, by how much consequence the change carries.
FEEDBACK = 110   # a control acknowledging a click or a hover
STATE = 190      # a routine state change
AUTHORED = 620   # the one sequence that is allowed to be noticed


def ease_out(t: float) -> float:
    """cubic-bezier(0.23, 1, 0.32, 1): the UI ease-out.

    Covers most of the distance immediately, so a control answers the moment
    it is touched. Tk has no bezier timing, so this is the curve sampled
    directly -- the built-in cubic is noticeably too weak for deliberate motion.
    """
    return 1 - (1 - t) ** 3.6


def ease_out_expo(t: float) -> float:
    """Confident arrival: most of the distance is covered immediately."""
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def ease_in_out(t: float) -> float:
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


_reduced: tuple[float, bool] | None = None
_REDUCED_TTL = 2.0


def reduced_motion() -> bool:
    """Windows' own animation switch (Settings → Accessibility → Visual effects).

    The desktop equivalent of prefers-reduced-motion: when the user has turned
    animations off system-wide, tweens jump straight to their final value and
    the meaning still lands, because nothing is conveyed by movement alone.

    Cached for a couple of seconds: this is read at the start of every tween,
    and a settings round-trip per hover is not worth paying for.
    """
    global _reduced
    if sys.platform != "win32":
        return False
    now = time.monotonic()
    if _reduced is not None and now - _reduced[0] < _REDUCED_TTL:
        return _reduced[1]
    try:
        enabled = ctypes.c_int()
        ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
        value = bool(ok) and not enabled.value
    except Exception:  # noqa: BLE001 - motion must never be the thing that breaks
        value = False
    _reduced = (now, value)
    return value


def _rgb(colour) -> tuple[int, int, int]:
    colour = theme.now(colour)
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def mix(start, end, t: float) -> str:
    """Blend two colours. Takes a design token or a plain #rrggbb; Tk's only real fade."""
    a, b = _rgb(start), _rgb(end)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class Tween:
    """One running animation, owned by the widget it draws into.

    Starting a second tween on the same widget and key cancels the first, so a
    value that changes twice in quick succession never has two writers.
    """

    _running: dict[tuple[int, str], "Tween"] = {}

    def __init__(self, widget, duration: int, step, *, key: str = "", ease=ease_out, done=None):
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


def tween(widget, duration: int, step, *, key: str = "", ease=ease_out, done=None) -> Tween:
    return Tween(widget, duration, step, key=key, ease=ease, done=done).start()


def fade(widget, option: str, start, end, duration: int = STATE, *, ease=ease_out) -> Tween:
    """Tween one colour option of a CustomTkinter widget.

    The start is read off the widget rather than taken on trust: a drag that
    leaves while the highlight is still arriving has to turn around from the
    colour on screen, not jump to the end first and fade back from there.

    A tween has to write a single resolved colour on every frame, which would
    leave the widget pinned to one palette; the last write puts the token back
    so a later theme change still reaches it.
    """
    current = _colour_of(widget, option) or start

    def step(t: float) -> None:
        widget.configure(**{option: mix(current, end, t)})

    def settle() -> None:
        widget.configure(**{option: end})

    return tween(widget, duration, step, key=option, ease=ease, done=settle)


def _colour_of(widget, option: str = "text_color") -> str | None:
    try:
        value = widget.cget(option)
    except Exception:  # noqa: BLE001 - not every widget carries one
        return None
    if isinstance(value, (list, tuple)):  # CustomTkinter keeps (light, dark)
        value = theme.now(tuple(value)) if len(value) > 1 else value[0]
    return value if isinstance(value, str) and value.startswith("#") else None


def reveal(container, duration: int = FEEDBACK, *, floor: float = 0.72, exclude=()) -> None:
    """Settle a screen's text in from the ink behind it.

    Short, and it starts from legible rather than from nothing: switching
    screens in a tool should read as the content arriving, not as a load.
    Only labels: a button's colour says what state it is in, and that belongs
    to the code that owns the state, not to a transition. `exclude` keeps a
    scrolling list out of it -- a screen's chrome is a handful of labels, but a
    file list is hundreds, and re-colouring all of them every frame stutters.
    """
    import customtkinter as ctk

    targets: list[tuple[object, str]] = []

    def walk(widget) -> None:
        for child in widget.winfo_children():
            if child in exclude:
                continue
            if isinstance(child, ctk.CTkLabel):
                colour = _colour_of(child)
                if colour:
                    targets.append((child, colour))
            walk(child)

    walk(container)
    if not targets:
        return

    def step(t: float) -> None:
        for widget, colour in targets:
            widget.configure(text_color=mix(mix(colour, theme.now(theme.BG), floor), colour, t))

    tween(container, duration, step, key="reveal", ease=ease_out)


def press(button, depth: float = 0.2, duration: int = FEEDBACK) -> None:
    """Acknowledge a press on a button, and release it gently.

    Asymmetric on purpose: the press lands instantly because that is the moment
    the user is waiting on, and the colour eases back on release. Both the rest
    and hover colours move, since CustomTkinter paints the hovered button with
    the hover colour and the pointer is always on the button when it is pressed.
    """
    held: dict[str, str] = {}

    def down(_event=None) -> None:
        if str(button.cget("state")) == "disabled":
            return
        held.clear()
        for option in ("fg_color", "hover_color"):
            token = button.cget(option)  # the pair, so the release restores a token
            if token:
                held[option] = tuple(token) if isinstance(token, (list, tuple)) else token
        if held:
            button.configure(**{k: mix(v, theme.now(theme.BG), depth) for k, v in held.items()})

    def up(_event=None) -> None:
        if not held:
            return
        start = {k: _colour_of(button, k) or v for k, v in held.items()}

        def step(t: float) -> None:
            button.configure(**{k: mix(start[k], v, t) for k, v in held.items()})

        def settle() -> None:
            button.configure(**held)

        tween(button, duration, step, key="press", done=settle)

    # a CustomTkinter button is a frame around a canvas and a label, and the
    # click lands on those; Tk does not pass it up to the parent widget
    for target in (button, getattr(button, "_canvas", None), getattr(button, "_text_label", None)):
        if target is not None:
            target.bind("<ButtonPress-1>", down, add="+")
            target.bind("<ButtonRelease-1>", up, add="+")
