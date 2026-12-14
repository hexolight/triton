"""The rule under the header: Triton's one structural line, and its one
authored moment.

At rest it is the hairline that separates the header from the work, the same
cut that runs between file rows. While a batch converts it carries the
progress of the whole run, so the thing the user is waiting on is drawn by the
architecture rather than by a widget parked somewhere. When the run finishes a
single champagne pass travels along it and settles back to a hairline.

Nothing here is the only carrier of meaning: each row still shows its own
state, so with animations turned off the line simply snaps between values.
"""

from __future__ import annotations

import tkinter as tk

from app.ui import motion, theme

HEIGHT = 2  # a 1px rule with a pixel of air beneath it


class Spine(tk.Canvas):
    def __init__(self, master):
        super().__init__(master, height=HEIGHT, highlightthickness=0, bd=0, bg=theme.now(theme.BG))
        theme.on_change(self._repaint)
        self._progress = 0.0
        self._pulse_at: float | None = None
        self._glow = 0.0
        self.bind("<Configure>", lambda _e: self._draw())

    def _repaint(self) -> None:
        try:
            self.configure(bg=theme.now(theme.BG))
            self._draw()
        except tk.TclError:
            theme.forget(self._repaint)

    # ------------------------------------------------------------- drawing
    def _draw(self) -> None:
        self.delete("all")
        width = max(1, self.winfo_width())
        self.create_line(0, 1, width, 1, fill=theme.now(theme.RULE), width=1)

        if self._progress > 0:
            colour = motion.mix(theme.now(theme.MARK), theme.now(theme.TEXT), self._glow)
            self.create_line(0, 1, max(1, width * self._progress), 1, fill=colour, width=1)

        if self._pulse_at is not None:
            # a short comet rather than a moving dot: each segment is mixed
            # further back towards the rule, which reads as a trail
            head = width * self._pulse_at
            segments = 14
            length = width * 0.22
            for i in range(segments):
                near = i / segments
                x1 = head - length * near
                x2 = head - length * (near + 1 / segments)
                if x1 < 0:
                    break
                under = theme.now(theme.TEXT if self._progress > 0 else theme.RULE)
                self.create_line(max(0, x2), 1, x1, 1, width=1,
                                 fill=motion.mix(theme.now(theme.TEXT), under, near))

    # -------------------------------------------------------------- states
    def set_progress(self, value: float, *, animate: bool = True) -> None:
        """How far the current batch has got, 0 to 1. 0 puts the line at rest."""
        target = max(0.0, min(1.0, value))
        start = self._progress
        if not animate or abs(target - start) < 0.01:
            self._progress = target
            self._glow = 1.0 if target else 0.0
            self._draw()
            return

        def step(t: float) -> None:
            self._progress = start + (target - start) * t
            self._glow = 1.0
            self._draw()

        motion.tween(self, motion.STATE, step, key="spine")

    def finish(self) -> None:
        """One pass along the line, then back to a hairline."""
        def step(t: float) -> None:
            self._pulse_at = t
            self._glow = 1.0 - t
            self._draw()

        def done() -> None:
            self._pulse_at = None
            self._progress = 0.0
            self._glow = 0.0
            self._draw()

        motion.tween(self, motion.AUTHORED, step, key="spine",
                     ease=motion.ease_in_out, done=done)

    def reset(self) -> None:
        self._progress = 0.0
        self._pulse_at = None
        self._glow = 0.0
        self._draw()
