"""Hotkey names <-> the modifier/virtual-key pair Windows wants.

One text form ("ctrl+alt+t") is used everywhere: in settings.json, on the
settings screen and in the quick window's hint, so what the user reads is what
is stored.
"""

from __future__ import annotations

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x1, 0x2, 0x4, 0x8
MOD_NOREPEAT = 0x4000

_MODS = {"ctrl": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "win": MOD_WIN}
_MOD_LABELS = [("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("win", "Win")]

# keys worth allowing beyond letters, digits and F1-F24
_NAMED_KEYS = {
    "space": 0x20, "insert": 0x2D, "delete": 0x2E, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "enter": 0x0D, "tab": 0x09, "backspace": 0x08,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
}
_KEY_LABELS = {name: name.capitalize() for name in _NAMED_KEYS}
_KEY_LABELS.update({"pageup": "PageUp", "pagedown": "PageDown"})


def parse(combo: str) -> tuple[int, int] | None:
    """('ctrl+alt+t') -> (modifiers, virtual-key). None if it isn't usable."""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    if len(parts) < 2:
        return None
    *mod_names, key = parts
    mods = 0
    for name in mod_names:
        if name not in _MODS:
            return None
        mods |= _MODS[name]
    if not mods:
        return None  # a bare key would swallow that key system-wide

    # only A-Z and 0-9 map straight onto a virtual-key code; "ü" would land on an
    # unrelated OEM key that differs per keyboard layout
    if len(key) == 1 and key in "abcdefghijklmnopqrstuvwxyz0123456789":
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x6F + int(key[1:])
    elif key in _NAMED_KEYS:
        vk = _NAMED_KEYS[key]
    else:
        return None
    return mods | MOD_NOREPEAT, vk


def label(combo: str) -> str:
    """Display form: 'ctrl+alt+t' -> 'Ctrl+Alt+T'."""
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    if not parts:
        return ""
    *mod_names, key = parts
    shown = [text for name, text in _MOD_LABELS if name in mod_names]
    shown.append(_KEY_LABELS.get(key, key.upper()))
    return "+".join(shown)
