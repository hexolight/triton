"""User settings for the shell integration, stored next to the downloaded binaries.

Kept deliberately small: three switches and a hotkey. The registry and the
Startup folder are the real state (Explorer reads those, not this file), so
these values are a cache of what we last wrote, re-checked on the settings
screen rather than trusted blindly.
"""

from __future__ import annotations

import json
from typing import Any

from app.utils.paths import app_data_dir

DEFAULTS: dict[str, Any] = {
    "theme": "dark",
    "context_menu": False,
    "hotkey_enabled": False,
    "hotkey": "ctrl+alt+t",
    "run_at_startup": False,
}


def _file():
    return app_data_dir() / "settings.json"


def load() -> dict[str, Any]:
    data = dict(DEFAULTS)
    try:
        stored = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    if isinstance(stored, dict):
        for key in DEFAULTS:
            if key in stored and isinstance(stored[key], type(DEFAULTS[key])):
                data[key] = stored[key]
    return data


def save(**changes: Any) -> dict[str, Any]:
    data = load()
    data.update({k: v for k, v in changes.items() if k in DEFAULTS})
    try:
        _file().write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass  # a read-only profile shouldn't break the feature, only its memory
    return data


# --- what the running agent reports back ---------------------------------
# The settings screen cannot see inside the background process, so the agent
# writes down what actually happened (above all whether Windows accepted the
# hotkey) and the screen reads it while it is open.
def _state_file():
    return app_data_dir() / "agent.state"


def read_state() -> dict[str, Any]:
    try:
        state = json.loads(_state_file().read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(**values: Any) -> None:
    try:
        _state_file().write_text(json.dumps(values), encoding="utf-8")
    except OSError:
        pass
