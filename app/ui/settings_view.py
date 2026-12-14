"""The "Windows integration" screen: three switches and the hotkey picker.

The registry and the running agent are the real state, not this screen, so
everything shown here is re-read while the screen is open rather than
remembered -- an entry removed by hand, or a hotkey Windows refused, shows up
as what it is.
"""

from __future__ import annotations

import sys

import customtkinter as ctk

from app.i18n import t
from app.ui import icons, theme, views

if sys.platform == "win32":
    from app.shell import agent, hotkeys, registry, settings

# Tk keysyms that are not simply the character they produce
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
        master, text="", width=46, command=command,
        progress_color=theme.CHAMPAGNE, fg_color=theme.INK_LINE,
        button_color=theme.TEXT_MUTED, button_hover_color=theme.TEXT,
    )


def _ghost() -> dict:
    # full-strength text: beside the champagne shortcut this button was reading
    # as a caption rather than as something to click
    return dict(fg_color="transparent", hover_color=theme.INK_HOVER, text_color=theme.TEXT,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


class SettingsView(ctk.CTkFrame):
    def __init__(self, master, on_back):
        super().__init__(master, fg_color="transparent")
        self._on_back = on_back
        self._updating = False
        self._poll_job = None
        self._capturing = False
        self._capture_binding = None
        self._message = ""
        self._message_colour = theme.TEXT_MUTED

        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        if sys.platform != "win32":
            ctk.CTkLabel(self, text=t("settings_windows_only"), text_color=theme.TEXT_MUTED,
                         font=(theme.FONT_FAMILY, theme.SIZE_BODY)).grid(row=2, column=0, pady=40)
            return
        self._build_cards()

    # --------------------------------------------------------------- layout
    def _build_header(self) -> None:
        views.screen_header(self, t("settings_title"), self._on_back)

    def _card(self, row: int, title: str, description: str, command) -> tuple[views.LedgerRow, ctk.CTkSwitch]:
        entry = views.LedgerRow(self, title, description, last=row == 4)
        entry.grid(row=row, column=0, sticky="ew")
        toggle = _switch(entry.trailing(), command)
        toggle.pack(side="left")
        return entry, toggle

    def _build_cards(self) -> None:
        _, self.ctx_switch = self._card(2, t("ctx_menu_name"), t("ctx_menu_desc"), self._toggle_context)

        hotkey_row, self.hotkey_switch = self._card(
            3, t("hotkey_name"), t("hotkey_desc"), self._toggle_hotkey)
        hotkey_row.show_body()
        self.combo_lbl = ctk.CTkLabel(hotkey_row.body, text="", text_color=theme.CHAMPAGNE, anchor="w",
                                      font=(theme.FONT_STRONG, theme.SIZE_LABEL))
        self.combo_lbl.pack(side="left")
        self.change_btn = ctk.CTkButton(hotkey_row.body, text=t("hotkey_change"), width=82, height=26,
                                        corner_radius=6, font=(theme.FONT_FAMILY, theme.SIZE_LABEL),
                                        command=self._begin_capture, **_ghost())
        self.change_btn.pack(side="left", padx=(14, 0))

        _, self.startup_switch = self._card(4, t("startup_name"), t("startup_desc"), self._toggle_startup)

        # stands on its own: it reports the background process, which both the
        # shortcut and the startup switch depend on, not either one of them
        self.status_lbl = ctk.CTkLabel(self, text="", text_color=theme.TEXT_MUTED, anchor="w",
                                       font=(theme.FONT_FAMILY, theme.SIZE_META))
        self.status_lbl.grid(row=5, column=0, sticky="w", padx=4, pady=(16, 0))

    # ------------------------------------------------------------ lifecycle
    def on_show(self) -> None:
        if sys.platform != "win32":
            return
        self.refresh()
        self._schedule()

    def on_hide(self) -> None:
        self._cancel_capture()
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None

    def _schedule(self) -> None:
        # the agent is a separate process: its state can change without us
        self._poll_job = self.after(1200, self._tick)

    def _tick(self) -> None:
        self.refresh()
        self._schedule()

    # --------------------------------------------------------------- state
    def refresh(self) -> None:
        if sys.platform != "win32" or self._capturing:
            return
        config = settings.load()
        self._updating = True
        try:
            self._set(self.ctx_switch, registry.context_menu_installed())
            self._set(self.hotkey_switch, config["hotkey_enabled"])
            self._set(self.startup_switch, registry.run_at_startup())
        finally:
            self._updating = False
        self.combo_lbl.configure(text=hotkeys.label(config["hotkey"]), text_color=theme.CHAMPAGNE)
        self._refresh_status(config)

    def _refresh_status(self, config) -> None:
        if self._message:
            self.status_lbl.configure(text=self._message, text_color=self._message_colour)
            return
        running = agent.is_running()
        state = settings.read_state()
        if running and config["hotkey_enabled"] and not state.get("hotkey_ok", True):
            text, colour = t("hotkey_taken", combo=hotkeys.label(config["hotkey"])), theme.ERROR
        elif running:
            text, colour = t("agent_running"), theme.EMERALD_TEXT
        else:
            text, colour = t("agent_stopped"), theme.TEXT_MUTED
        self.status_lbl.configure(text="  " + text, image=icons.dot(colour), compound="left",
                                  text_color=colour)

    @staticmethod
    def _set(toggle: ctk.CTkSwitch, on: bool) -> None:
        if bool(toggle.get()) != on:
            toggle.select() if on else toggle.deselect()

    def _note(self, text: str, colour: str = theme.TEXT_MUTED) -> None:
        self._message, self._message_colour = text, colour
        self.status_lbl.configure(text=text, text_color=colour, image=None, compound="left")

    # ------------------------------------------------------------- actions
    def _toggle_context(self) -> None:
        if self._updating:
            return
        wanted = bool(self.ctx_switch.get())
        try:
            registry.install_context_menu() if wanted else registry.remove_context_menu()
        except OSError as exc:
            self._note(str(exc), theme.ERROR)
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
            self._note(str(exc), theme.ERROR)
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
            self._note(t("hotkey_need_modifier"), theme.WARNING)
            return "break"

        settings.save(hotkey=combo)
        self.refresh()
        self._apply_to_agent(bool(self.hotkey_switch.get()))
        return "break"
