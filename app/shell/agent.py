"""The background process: notification-area icon, global hotkey, one quick window.

It exists so the hotkey is instant. Starting the app from scratch takes a
couple of seconds, which is too slow for something you press mid-task, so the
window is built once, kept hidden and shown again on demand.

Only one agent runs at a time; a second launch finds the first through
`ipc` and hands its request over.
"""

from __future__ import annotations

import queue
import subprocess
import sys
import threading


from app.i18n import t
from app.shell import explorer, hotkeys, ipc, registry, settings
from app.shell.winmsg import TrayAgent
from app.ui import quick_window, theme
from app.ui.quick_window import QuickWindow
from app.utils.paths import assets_dir

# a detached, window-less child: closing the window that started it must not
# take the agent down with it
_DETACHED = 0x00000008 | 0x08000000 if sys.platform == "win32" else 0


def is_running() -> bool:
    return ipc.send("ping")


def launch() -> bool:
    """Start the agent unless it is already up. False if it could not start."""
    if is_running():
        return True
    try:
        subprocess.Popen(registry.launch_argv("--agent"), creationflags=_DETACHED, close_fds=True)
    except OSError:
        return False
    return True


def stop() -> bool:
    return ipc.send("quit")


def reload_settings() -> bool:
    """Tell a running agent that settings.json changed."""
    return ipc.send("reload")


class Agent:
    def __init__(self) -> None:
        self._requests: queue.Queue = queue.Queue()
        self._config = settings.load()
        theme.init()
        theme.set_mode(quick_window.saved_theme())
        self.window = QuickWindow(
            on_hidden=lambda: None,  # hidden, not destroyed: the next hotkey reuses it
            hotkey_label=self._hotkey_label(),
            on_open_main=self._open_main_window,
        )
        self.window.withdraw()
        self.window.protocol("WM_DELETE_WINDOW", self.window.hide)

        self.tray = TrayAgent(
            icon=assets_dir() / "app.ico",
            tip=f'{t("app_title")} — {t("quick_title")}',
            menu=[("quick", t("tray_quick")), ("main", t("tray_open_main")),
                  ("-", None), ("quit", t("tray_quit"))],
            on_command=self._on_tray_command,
            on_hotkey=self._on_hotkey,
        )
        self.server: ipc.Server | None = None

    # ------------------------------------------------------------- helpers
    def _hotkey_label(self) -> str:
        if not self._config["hotkey_enabled"]:
            return ""
        return hotkeys.label(self._config["hotkey"])

    def _open_main_window(self) -> None:
        try:
            subprocess.Popen(registry.launch_argv(), creationflags=_DETACHED, close_fds=True)
        except OSError:
            pass

    # --------------------------------------- callbacks from other threads
    def _post(self, action: str, payload: dict | None = None) -> None:
        self._requests.put((action, payload or {}))

    def _on_tray_command(self, command: str) -> None:
        if command == "quick":
            self._post("open")
        elif command == "main":
            self._open_main_window()
        elif command == "quit":
            self._post("quit")

    def _on_hotkey(self) -> None:
        # reading Explorer's selection goes through COM and can block for a
        # moment, which must not stall the tray icon's message loop
        threading.Thread(
            target=lambda: self._post("open", {"paths": [str(p) for p in explorer.selected_paths()]}),
            daemon=True,
        ).start()

    def _on_ipc(self, action: str, payload: dict) -> None:
        self._post(action, payload)

    # ------------------------------------------------------- the Tk thread
    def _pump(self) -> None:
        try:
            while True:
                try:
                    action, payload = self._requests.get_nowait()
                except queue.Empty:
                    break
                if action == "open":
                    paths = [p for p in payload.get("paths", []) if isinstance(p, str)]
                    self.window.add_paths(paths)
                    self.window.show()
                elif action == "reload":
                    self._apply_settings()
                elif action == "quit":
                    self.window.destroy()
                    return
        finally:
            try:
                self.window.after(100, self._pump)
            except Exception:  # noqa: BLE001 - the window is already gone
                pass

    def _apply_settings(self) -> None:
        self._config = settings.load()
        if not (self._config["hotkey_enabled"] or self._config["run_at_startup"]):
            self.window.destroy()  # nothing left for it to do
            return
        self._register_hotkey()
        self.window.set_hotkey_label(self._hotkey_label())

    def _register_hotkey(self) -> None:
        wanted = self._config["hotkey"] if self._config["hotkey_enabled"] else None
        accepted = self.tray.set_hotkey(wanted)
        # the settings screen has no other way to learn that Windows refused the
        # combination because another app already owns it
        settings.write_state(hotkey=wanted or "", hotkey_ok=bool(accepted) if wanted else True)

    def run(self) -> int:
        if not self.tray.start():
            return 1
        self._register_hotkey()
        self.server = ipc.Server(self._on_ipc)
        self.window.after(100, self._pump)
        try:
            self.window.mainloop()
        finally:
            self.tray.stop()
            if self.server:
                self.server.close()
            settings.write_state()  # nothing is holding a hotkey any more
        return 0


def run() -> int:
    if is_running():
        return 0  # one agent is enough
    return Agent().run()
