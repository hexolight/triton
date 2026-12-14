"""Design tokens.

Triton is drawn as a Swiss poster: one grid, one typeface, no colour. Hierarchy
comes from size, weight and the space between things; the single action on a
screen is the only filled shape, and it is filled with the ink itself. Nothing
is a card -- structure is cut with hairlines.

Every surface token is a (light, dark) pair, which is the form CustomTkinter
takes directly, so the two themes are one system rather than two stylesheets.
Code that needs a plain colour -- a drawn icon, a canvas, a Tk hairline -- calls
`now()` and re-reads it from `on_change`.
"""

from __future__ import annotations

import customtkinter as ctk

from app.ui import fonts

Pair = tuple[str, str]  # (light, dark)

# --- surfaces -------------------------------------------------------------
BG: Pair = ("#F4F3EF", "#0C0C0C")          # the window itself: paper, or none
SURFACE: Pair = ("#FFFFFF", "#171716")     # a field raised off it
SURFACE_HOVER: Pair = ("#E9E7E1", "#222221")
RULE: Pair = ("#D8D6D0", "#2C2C2A")        # the cut between things
MARK: Pair = ("#9A9892", "#5E5C57")        # quiet marks that are still controls

# --- ink ------------------------------------------------------------------
TEXT: Pair = ("#121211", "#F4F3EF")
TEXT_MUTED: Pair = ("#6B6964", "#8F8D87")

# --- the one action -------------------------------------------------------
# No accent hue: the action is the ink, inverted. Monochrome is the brief, and
# it also means state never rests on colour alone.
ACTION: Pair = ("#121211", "#F4F3EF")
ACTION_HOVER: Pair = ("#2E2D2B", "#DEDCD6")
ON_ACTION: Pair = ("#F4F3EF", "#0C0C0C")

# States are carried by words and marks, never by hue; these exist so the
# intent is named in one place rather than spelled out at each call site.
ALERT: Pair = TEXT
READY: Pair = TEXT


# --- type -----------------------------------------------------------------
def display(weight: str = "regular") -> str:
    return fonts.family(weight)


FONT_FAMILY = fonts.FALLBACK      # set properly at startup by `init()`
FONT_DISPLAY = fonts.FALLBACK
FONT_MEDIUM = fonts.FALLBACK

# A poster scale: a long jump to the display size, tight steps below it.
SIZE_DISPLAY = 30   # the two things the app does
SIZE_TITLE = 19     # the name of a screen
SIZE_BODY = 13      # a file name, a control that carries the action
SIZE_LABEL = 12     # ordinary controls and labels
SIZE_META = 11      # format, size, status
SIZE_CAPTION = 10   # the small upper-case label over a group

_listeners: list = []


def init() -> None:
    """Bind the bundled face once Tk exists."""
    global FONT_FAMILY, FONT_DISPLAY, FONT_MEDIUM
    fonts.load()
    FONT_FAMILY = fonts.family()
    FONT_DISPLAY = fonts.family()
    FONT_MEDIUM = fonts.family("medium")


def mode() -> str:
    return "light" if ctk.get_appearance_mode().lower() == "light" else "dark"


def now(token: Pair | str) -> str:
    """One colour out of a pair, for anything CustomTkinter does not paint."""
    if isinstance(token, str):
        return token
    return token[0] if mode() == "light" else token[1]


def set_mode(name: str) -> None:
    ctk.set_appearance_mode("light" if name == "light" else "dark")
    for callback in list(_listeners):
        try:
            callback()
        except Exception:  # noqa: BLE001 - one stale widget must not block the rest
            pass


def on_change(callback) -> None:
    """Register something that paints its own colours and must repaint."""
    _listeners.append(callback)


def forget(callback) -> None:
    if callback in _listeners:
        _listeners.remove(callback)
