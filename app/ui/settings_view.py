"""Settings: how the app looks, how Windows reaches it, and what engines it has.

The engine indicators used to sit in the header of every screen, where they
reported a state nobody was acting on. They live here now, next to the button
that installs them, which is the only place the information is of any use.

The registry, the running agent and the installed engines are the real state,
not this screen, so everything is re-read while it is open rather than
remembered -- an entry removed by hand shows up as what it is.
"""

from __future__ import annotations

import queue
import sys
import threading

import customtkinter as ctk
from tkinter import messagebox

from app.core import ffmpeg_manager, libreoffice_manager
from app.converters import docs
from app.i18n import t
from app.ui import icons, theme, views

if sys.platform == "win32":
    from app.shell import agent, hotkeys, registry, settings

_KEYSYMS = {
    "Prior": "pageup", "Next": "pagedown", "Return": "enter", "BackSpace": "backspace",
    "Tab": "tab", "space": "space", "Insert": "insert", "Delete": "delete",
    "Home": "home", "End": "end", "Left": "left", "Right": "right", "Up": "up", "Down": "down",
}
_MODIFIER_KEYS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                  "Win_L", "Win_R", "Super_L", "Super_R", "Caps_Lock", "Num_Lock"}
_STATE_CONTROL, _STATE_SHIFT = 0x0004, 0x0001
_STATE_ALT = 0x20000 | 0x0008  # Windows reports Alt as Mod1; X11 uses a different bit


def _switch(master, command) -> ctk.CTkSwitch:
    return ctk.CTkSwitch(
        master, text="", width=44, command=command,
        progress_color=theme.ACTION, fg_color=theme.RULE,
        button_color=theme.TEXT_MUTED, button_hover_color=theme.TEXT,
    )


def _ghost() -> dict:
    return dict(fg_color="transparent", hover_color=theme.SURFACE_HOVER, text_color=theme.TEXT,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


class SettingsView(ctk.CTkFrame):
    def __init__(self, master, on_back, on_engine_change=None):
        super().__init__(master, fg_color="transparent")
        self._on_back = on_back
        self._on_engine_change = on_engine_change
        self._updating = False
        self._poll_job = None
        self._capturing = False
        self._capture_binding = None
        self._message = ""
        self._message_colour = theme.TEXT_MUTED
        self._queue: queue.Queue = queue.Queue()
        self._ticks = 0

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        views.screen_header(self, t("nav_settings"), on_back)

        # three sections do not fit a window this size, and a settings screen
        # that hides its last section is worse than one that scrolls
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                           scrollbar_button_color=theme.RULE,
                                           scrollbar_button_hover_color=theme.MARK)
        self.body.grid(row=2, column=0, sticky="nsew", pady=(2, 0))
        self.body.grid_columnconfigure(0, weight=1)

        row = self._build_appearance(0)
        if sys.platform == "win32":
            row = self._build_windows(row)
        self._build_engines(row)

    # --------------------------------------------------------------- layout
    def _section(self, row: int, title: str) -> int:
        label = ctk.CTkLabel(self.body, text=title, text_color=theme.TEXT_MUTED, anchor="w",
                             font=(theme.FONT_FAMILY, theme.SIZE_CAPTION))
        label.grid(row=row, column=0, sticky="ew", padx=4, pady=(26, 8))
        return row + 1

    def _build_appearance(self, row: int) -> int:
        row = self._section(row, t("section_appearance"))
        entry = views.LedgerRow(self.body, t("theme_name"), t("theme_desc"))
        entry.grid(row=row, column=0, sticky="ew")
        holder = entry.trailing()
        self.theme_buttons = {}
        for name, label in (("dark", t("theme_dark")), ("light", t("theme_light"))):
            button = ctk.CTkButton(holder, text=label, width=72, height=30, corner_radius=2,
                                   border_width=0, font=(theme.FONT_FAMILY, theme.SIZE_LABEL),
                                   command=lambda n=name: self._set_theme(n))
            button.pack(side="left", padx=(0, 6))
            self.theme_buttons[name] = button
        self._sync_theme_buttons()
        return row + 1

    def _sync_theme_buttons(self) -> None:
        """The chosen ground is the filled one; the other is an outline."""
        for name, button in self.theme_buttons.items():
            chosen = name == theme.mode()
            button.configure(
                fg_color=theme.ACTION if chosen else "transparent",
                hover_color=theme.ACTION_HOVER if chosen else theme.SURFACE_HOVER,
                text_color=theme.ON_ACTION if chosen else theme.TEXT,
                border_width=0 if chosen else 1, border_color=theme.RULE,
            )

    def _build_windows(self, row: int) -> int:
        row = self._section(row, t("section_windows"))
        _, self.ctx_switch = self._toggle_row(row, t("ctx_menu_name"), t("ctx_menu_desc"),
                                              self._toggle_context)
        hotkey_row, self.hotkey_switch = self._toggle_row(row + 1, t("hotkey_name"), t("hotkey_desc"),
                                                          self._toggle_hotkey)
        hotkey_row.show_body()
        self.combo_lbl = ctk.CTkLabel(hotkey_row.body, text="", text_color=theme.TEXT, anchor="w",
                                      font=(theme.FONT_MEDIUM, theme.SIZE_LABEL))
        self.combo_lbl.pack(side="left")
        self.change_btn = ctk.CTkButton(hotkey_row.body, text=t("hotkey_change"), width=82, height=26,
                                        corner_radius=2, font=(theme.FONT_FAMILY, theme.SIZE_LABEL),
                                        command=self._begin_capture, **_ghost())
        self.change_btn.pack(side="left", padx=(14, 0))
        _, self.startup_switch = self._toggle_row(row + 2, t("startup_name"), t("startup_desc"),
                                                  self._toggle_startup)
        self.status_lbl = ctk.CTkLabel(self.body, text="", text_color=theme.TEXT_MUTED, anchor="w",
                                       font=(theme.FONT_FAMILY, theme.SIZE_META))
        self.status_lbl.grid(row=row + 3, column=0, sticky="w", padx=4, pady=(14, 0))
        return row + 4

    def _toggle_row(self, row: int, title: str, description: str, command):
        entry = views.LedgerRow(self.body, title, description)
        entry.grid(row=row, column=0, sticky="ew")
        toggle = _switch(entry.trailing(), command)
        toggle.pack(side="left")
        return entry, toggle

    def _build_engines(self, row: int) -> int:
        row = self._section(row, t("section_engines"))
        self.ffmpeg_status_lbl, self.ffmpeg_btn = self._engine_row(
            row, t("engine_ffmpeg_name"), t("engine_ffmpeg_meta"), self._install_ffmpeg)
        self.docs_status_lbl, _ = self._engine_row(
            row + 1, t("engine_docs_name"), t("engine_docs_meta"), None)
        self.lo_status_lbl, self.lo_btn = self._engine_row(
            row + 2, t("engine_libreoffice_name"), t("engine_libreoffice_meta"),
            self._install_libreoffice, last=True)
        self._refresh_engines()
        return row + 3

    def _engine_row(self, row: int, title: str, meta: str, command, last: bool = False):
        entry = views.LedgerRow(self.body, title, meta, last=last)
        entry.grid(row=row, column=0, sticky="ew")
        holder = entry.trailing()
        status = views.status_label(holder)
        status.pack(side="left", padx=(0, 20))
        button = None
        if command is not None:  # the built-in engine has nothing to install
            button = views.action_button(holder, command)
            button.pack(side="left")
        return status, button

    # ------------------------------------------------------------ lifecycle
    def on_show(self) -> None:
        self.refresh()
        self._schedule()

    def on_hide(self) -> None:
        self._cancel_capture()
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None

    def _schedule(self) -> None:
        self._poll_job = self.after(200, self._tick)

    def _tick(self) -> None:
        while True:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            if kind == "status":
                self.ffmpeg_status_lbl.configure(text="  " + payload, image=None)
            elif kind == "engines":
                self._refresh_engines()
                if self._on_engine_change:
                    self._on_engine_change()
            elif kind == "error":
                messagebox.showerror(t("ffmpeg_download_failed_title"), payload)
        self._ticks += 1
        if self._ticks % 6 == 0:  # the agent is a separate process; re-read it now and then
            self.refresh()
        self._schedule()

    # --------------------------------------------------------------- state
    def refresh(self) -> None:
        if self._capturing:
            return
        self._refresh_engines()
        if sys.platform != "win32":
            return
        config = settings.load()
        self._updating = True
        try:
            self._set(self.ctx_switch, registry.context_menu_installed())
            self._set(self.hotkey_switch, config["hotkey_enabled"])
            self._set(self.startup_switch, registry.run_at_startup())
        finally:
            self._updating = False
        self.combo_lbl.configure(text=hotkeys.label(config["hotkey"]))
        self._refresh_status(config)

    def _refresh_engines(self) -> None:
        self._set_engine(self.ffmpeg_status_lbl, self.ffmpeg_btn, ffmpeg_manager.is_ready(),
                         t("engine_not_ready"), t("engine_download"))
        self._set_engine(self.lo_status_lbl, self.lo_btn, libreoffice_manager.is_ready(),
                         t("engine_optional_missing"), t("engine_install"))
        has_browser = docs.find_browser() is not None
        self.docs_status_lbl.configure(
            text="  " + t("engine_docs_status" if has_browser else "engine_docs_status_nobrowser"),
            image=icons.dot(theme.TEXT if has_browser else theme.MARK), compound="left")

    @staticmethod
    def _set_engine(status, button, ready: bool, missing: str, install: str) -> None:
        status.configure(text="  " + (t("engine_ready") if ready else missing),
                         image=icons.dot(theme.TEXT if ready else theme.MARK), compound="left")
        if button is not None:
            button.configure(text=t("engine_recheck") if ready else install)

    def _refresh_status(self, config) -> None:
        if self._message:
            self.status_lbl.configure(text=self._message, text_color=self._message_colour, image=None)
            return
        running = agent.is_running()
        state = settings.read_state()
        if running and config["hotkey_enabled"] and not state.get("hotkey_ok", True):
            text = t("hotkey_taken", combo=hotkeys.label(config["hotkey"]))
        elif running:
            text = t("agent_running")
        else:
            text = t("agent_stopped")
        self.status_lbl.configure(text="  " + text, compound="left",
                                  image=icons.dot(theme.TEXT if running else theme.MARK))

    @staticmethod
    def _set(toggle: ctk.CTkSwitch, on: bool) -> None:
        if bool(toggle.get()) != on:
            toggle.select() if on else toggle.deselect()

    def _note(self, text: str, colour=None) -> None:
        self._message, self._message_colour = text, colour or theme.TEXT_MUTED
        self.status_lbl.configure(text=text, text_color=self._message_colour, image=None)

    # ------------------------------------------------------------- actions
    def _set_theme(self, name: str) -> None:
        if name == theme.mode():
            return
        theme.set_mode(name)
        self._sync_theme_buttons()
        if sys.platform == "win32":
            settings.save(theme=name)

    def _toggle_context(self) -> None:
        if self._updating:
            return
        wanted = bool(self.ctx_switch.get())
        try:
            registry.install_context_menu() if wanted else registry.remove_context_menu()
        except OSError as exc:
            self._note(str(exc))
            return
        self._message = ""
        settings.save(context_menu=wanted)
        self.refresh()

    def _toggle_hotkey(self) -> None:
        if self._updating:
            return
        wanted = bool(self.hotkey_switch.get())
        self._message = ""
        settings.save(hotkey_enabled=wanted)
        self._apply_to_agent(wanted)

    def _toggle_startup(self) -> None:
        if self._updating:
            return
        wanted = bool(self.startup_switch.get())
        self._message = ""
        try:
            registry.set_run_at_startup(wanted)
        except OSError as exc:
            self._note(str(exc))
            return
        settings.save(run_at_startup=wanted)
        self._apply_to_agent(wanted)

    def _apply_to_agent(self, wanted_running: bool) -> None:
        """Start the agent if something now needs it, otherwise just let it know."""
        if wanted_running and not agent.is_running():
            agent.launch()
        else:
            agent.reload_settings()
        self.refresh()

    # ------------------------------------------------------------- engines
    def _install_ffmpeg(self) -> None:
        self.ffmpeg_btn.configure(state="disabled")

        def worker() -> None:
            try:
                ffmpeg_manager.ensure_ffmpeg(lambda text: self._queue.put(("status", text)))
            except Exception as exc:  # noqa: BLE001
                self._queue.put(("error", str(exc)))
            self._queue.put(("engines", None))
            try:
                self.ffmpeg_btn.configure(state="normal")
            except Exception:  # noqa: BLE001 - the screen may be gone
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _install_libreoffice(self) -> None:
        if libreoffice_manager.is_ready():
            self._refresh_engines()
            messagebox.showinfo(t("app_title"), t("libreoffice_already_ready"))
            return
        libreoffice_manager.open_download_page()
        self.lo_btn.configure(text=t("engine_recheck"))
        messagebox.showinfo(t("libreoffice_setup_title"), t("libreoffice_setup_body"))

    # -------------------------------------------------------- hotkey capture
    def _begin_capture(self) -> None:
        if self._capturing:
            return
        self._capturing = True
        self._message = ""
        self.combo_lbl.configure(text=f'{t("hotkey_prompt")} · {t("hotkey_cancel_hint")}',
                                 text_color=theme.TEXT_MUTED)
        self.change_btn.configure(state="disabled")
        window = self.winfo_toplevel()
        self._capture_binding = window.bind("<KeyPress>", self._on_capture_key, add="+")
        window.focus_force()

    def _cancel_capture(self) -> None:
        if not self._capturing:
            return
        self._capturing = False
        if self._capture_binding is not None:
            self.winfo_toplevel().unbind("<KeyPress>", self._capture_binding)
            self._capture_binding = None
        self.change_btn.configure(state="normal")
        self.combo_lbl.configure(text_color=theme.TEXT)

    def _on_capture_key(self, event) -> str:
        if event.keysym in _MODIFIER_KEYS:
            return "break"
        if event.keysym == "Escape":
            self._cancel_capture()
            self.refresh()
            return "break"

        mods = []
        if event.state & _STATE_CONTROL:
            mods.append("ctrl")
        if event.state & _STATE_ALT:
            mods.append("alt")
        if event.state & _STATE_SHIFT:
            mods.append("shift")

        key = _KEYSYMS.get(event.keysym)
        if key is None:
            name = event.keysym
            key = name.lower() if (len(name) == 1 and name.isalnum()) or name[:1].upper() == "F" else None
        self._cancel_capture()

        combo = "+".join(mods + [key]) if (mods and key) else ""
        if not combo or hotkeys.parse(combo) is None:
            self.refresh()
            self._note(t("hotkey_need_modifier"))
            return "break"

        settings.save(hotkey=combo)
        self.refresh()
        self._apply_to_agent(bool(self.hotkey_switch.get()))
        return "break"
