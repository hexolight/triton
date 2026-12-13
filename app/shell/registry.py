"""Writes (and removes) the two Windows hooks Triton can install for itself:
the Explorer right-click verb and the "start with Windows" entry.

Everything lives under HKEY_CURRENT_USER, so nothing here needs administrator
rights and nothing touches another account. The right-click verb is registered
per file extension under SystemFileAssociations, which adds a menu entry
without taking over the file type -- double-clicking an mp4 still opens the
user's own player.
"""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from app.core import formats
from app.i18n import t

VERB = "Triton.Convert"
_ASSOC = r"Software\Classes\SystemFileAssociations"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "Triton"


def launch_argv(*args: str) -> list[str]:
    """How to start Triton again.

    Frozen, that is the exe itself. From a source checkout it is pythonw.exe
    plus main.py, so the integration can be tried without building first.
    """
    if getattr(sys, "frozen", False):
        parts = [sys.executable]
    else:
        exe = Path(sys.executable)
        pythonw = exe.with_name("pythonw.exe")
        root = Path(__file__).resolve().parent.parent.parent
        parts = [str(pythonw if pythonw.exists() else exe), str(root / "main.py")]
    return [*parts, *args]


def launch_command(*args: str) -> str:
    """The same thing quoted the way the registry wants it."""
    return " ".join(f'"{part}"' for part in launch_argv(*args))


def _icon_source() -> str:
    if getattr(sys, "frozen", False):
        return f"{sys.executable},0"
    ico = Path(__file__).resolve().parent.parent.parent / "assets" / "app.ico"
    return str(ico)


def _delete_tree(root, path: str) -> None:
    try:
        with winreg.OpenKey(root, path) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, f"{path}\\{child}")
    except FileNotFoundError:
        return
    try:
        winreg.DeleteKey(root, path)
    except OSError:
        pass


# ----------------------------------------------------------- context menu
def _verb_path(ext: str) -> str:
    return rf"{_ASSOC}\.{ext}\shell\{VERB}"


def write_verb(ext: str) -> None:
    """Register the right-click entry for one extension."""
    path = _verb_path(ext)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, t("ctx_menu_label"))
        winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, _icon_source())
        # one invocation for the whole selection instead of one per file
        winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path + r"\command") as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, launch_command("--quick", "%1"))


def delete_verb(ext: str) -> None:
    _delete_tree(winreg.HKEY_CURRENT_USER, _verb_path(ext))


def install_context_menu() -> None:
    for ext in formats.all_extensions():
        write_verb(ext)


def remove_context_menu() -> None:
    for ext in formats.all_extensions():
        delete_verb(ext)


def context_menu_installed() -> bool:
    """True only when the verb points at *this* copy of Triton, so a stale
    entry left by a moved or deleted exe reads as 'off' and can be rewritten."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _verb_path("pdf") + r"\command") as key:
            current = winreg.QueryValueEx(key, None)[0]
    except OSError:
        return False
    return current == launch_command("--quick", "%1")


# -------------------------------------------------------------- autostart
def set_run_at_startup(enabled: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
        if enabled:
            winreg.SetValueEx(key, _RUN_NAME, 0, winreg.REG_SZ, launch_command("--agent"))
        else:
            try:
                winreg.DeleteValue(key, _RUN_NAME)
            except FileNotFoundError:
                pass


def run_at_startup() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
            return winreg.QueryValueEx(key, _RUN_NAME)[0] == launch_command("--agent")
    except OSError:
        return False
