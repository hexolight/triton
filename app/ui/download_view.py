"""The "Download video" screen: paste a link, pick a quality, download.

One download at a time. The worker thread only talks to the UI through a
queue polled from the Tk loop, the same pattern as the main window.
"""

from __future__ import annotations

import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.core import video_download
from app.i18n import t
from app.ui import icons, motion, theme, views
from app.ui.tooltip import Tooltip

URL_PREFIXES = ("http://", "https://")


def _ghost() -> dict:
    return dict(fg_color="transparent", hover_color=theme.INK_HOVER, text_color=theme.TEXT_MUTED,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _primary() -> dict:
    return dict(fg_color=theme.CHAMPAGNE, hover_color=theme.CHAMPAGNE_HOVER, text_color=theme.INK,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _disabled_primary() -> dict:
    return dict(fg_color=theme.INK_HOVER, hover_color=theme.INK_HOVER, text_color=theme.TEXT_MUTED,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _menu(master, values, width) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(
        master, values=values, width=width, height=32, corner_radius=6,
        fg_color=theme.INK_HOVER, button_color=theme.INK_HOVER, button_hover_color=theme.INK_LINE,
        text_color=theme.TEXT, dropdown_fg_color=theme.INK_RAISED, dropdown_hover_color=theme.INK_HOVER,
        dropdown_text_color=theme.TEXT, font=(theme.FONT_FAMILY, 13), dropdown_font=(theme.FONT_FAMILY, 13),
    )


class DownloadView(ctk.CTkFrame):
    def __init__(self, master, on_back, on_engine_change=None):
        super().__init__(master, fg_color="transparent")
        self._on_back = on_back
        self._on_engine_change = on_engine_change  # FFmpeg may get installed by a download
        self._queue: queue.Queue = queue.Queue()
        self._busy = False
        self._last_file: Path | None = None
        self.out_dir = Path.home() / "Downloads"

        self._quality_labels = [t(key) for key, _ in video_download.QUALITIES]
        self._browser_labels = [t("dl_cookies_none")] + [b.capitalize() for b in video_download.BROWSERS]

        self.grid_columnconfigure(0, weight=1)
        self._build()
        self._poll()

    # --------------------------------------------------------------- layout
    def _build(self) -> None:
        views.screen_header(self, t("dl_title"), self._on_back)

        # the link is the whole job: it gets the width, and no label above it
        link = ctk.CTkFrame(self, fg_color="transparent")
        link.grid(row=2, column=0, sticky="ew", pady=(18, 0))
        link.grid_columnconfigure(0, weight=1)
        self.url_entry = ctk.CTkEntry(
            link, height=42, corner_radius=8, placeholder_text=t("dl_link_placeholder"),
            fg_color=theme.INK_RAISED, border_color=theme.RULE, border_width=1, text_color=theme.TEXT,
            placeholder_text_color=theme.TEXT_MUTED, font=(theme.FONT_FAMILY, theme.SIZE_BODY),
        )
        self.url_entry.grid(row=0, column=0, sticky="ew")
        self.url_entry.bind("<Return>", lambda _e: self._start())
        views.theme_entry(self.url_entry)
        ctk.CTkButton(
            link, text=t("dl_paste"), width=88, height=42, corner_radius=8,
            font=(theme.FONT_FAMILY, theme.SIZE_BODY), command=self._paste,
            fg_color=theme.INK_RAISED, hover_color=theme.INK_HOVER, text_color=theme.TEXT, border_width=0,
        ).grid(row=0, column=1, padx=(8, 0))
        ctk.CTkLabel(self, text=t("dl_intro"), text_color=theme.TEXT_MUTED, anchor="w",
                     font=(theme.FONT_FAMILY, theme.SIZE_META)
                     ).grid(row=3, column=0, sticky="w", padx=4, pady=(8, 16))

        tk.Frame(self, height=1, bg=theme.RULE, bd=0, highlightthickness=0).grid(row=4, column=0, sticky="ew")

        # the menus carry their own labels, so only the session picker needs one
        opts = ctk.CTkFrame(self, fg_color="transparent")
        opts.grid(row=5, column=0, sticky="ew", pady=(16, 0))
        self.quality_menu = _menu(opts, self._quality_labels, 200)
        self.quality_menu.pack(side="left")
        ctk.CTkLabel(opts, text=t("dl_cookies_label"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, theme.SIZE_LABEL)).pack(side="left", padx=(22, 8))
        self.browser_menu = _menu(opts, self._browser_labels, 132)
        self.browser_menu.pack(side="left")
        ctk.CTkLabel(opts, text=t("dl_cookies_hint"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, theme.SIZE_META)).pack(side="left", padx=(12, 0))

        self.out_btn = ctk.CTkButton(
            self, text="", height=30, corner_radius=6, anchor="w", compound="left",
            image=icons.icon("folder", theme.TEXT_MUTED, 15),
            font=(theme.FONT_FAMILY, theme.SIZE_LABEL), command=self._choose_dir, **_ghost(),
        )
        self.out_btn.grid(row=6, column=0, sticky="w", pady=(16, 0))
        Tooltip(self.out_btn, lambda: str(self.out_dir))
        self._sync_out_dir()

        # an empty row that takes the slack, so the action sits at the foot of
        # the screen instead of floating in the middle of it
        self.grid_rowconfigure(7, weight=1)

        # action + progress
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=8, column=0, sticky="sew", pady=(20, 0))
        bottom.grid_columnconfigure(0, weight=1)
        self.status_lbl = ctk.CTkLabel(bottom, text=t("dl_status_idle"), text_color=theme.TEXT_MUTED, anchor="w",
                                       justify="left", wraplength=560,
                                       font=(theme.FONT_FAMILY, theme.SIZE_LABEL))
        self.status_lbl.grid(row=0, column=0, sticky="w", padx=2)
        self.open_btn = ctk.CTkButton(bottom, text=t("quick_open_folder"), width=130, height=42, corner_radius=10,
                                      font=(theme.FONT_FAMILY, theme.SIZE_BODY), command=self._reveal,
                                      fg_color=theme.INK_RAISED, hover_color=theme.INK_HOVER,
                                      text_color=theme.TEXT, border_width=0)
        self.dl_btn = ctk.CTkButton(bottom, text=t("dl_button"), width=190, height=42, corner_radius=10,
                                    font=(theme.FONT_STRONG, theme.SIZE_BODY), command=self._start, **_primary())
        self.dl_btn.grid(row=0, column=2)
        motion.press(self.dl_btn)
        self.progress = ctk.CTkProgressBar(bottom, height=3, progress_color=theme.CHAMPAGNE, fg_color=theme.RULE)
        self.progress.set(0)

    def _sync_out_dir(self) -> None:
        self.out_btn.configure(text="  " + (self.out_dir.name or str(self.out_dir)))

    # --------------------------------------------------------------- actions
    def on_show(self) -> None:
        self.url_entry.focus_set()
        if not self.url_entry.get().strip():
            try:
                clip = self.clipboard_get().strip()
            except Exception:  # noqa: BLE001 - empty or non-text clipboard
                clip = ""
            if clip.startswith(URL_PREFIXES) and "\n" not in clip:
                self.url_entry.insert(0, clip)

    def _paste(self) -> None:
        try:
            clip = self.clipboard_get().strip()
        except Exception:  # noqa: BLE001
            return
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, clip)

    def _choose_dir(self) -> None:
        folder = filedialog.askdirectory(title=t("dialog_select_folder"), initialdir=str(self.out_dir))
        if folder:
            self.out_dir = Path(folder)
            self._sync_out_dir()

    def _reveal(self) -> None:
        try:
            if self._last_file and self._last_file.exists():
                subprocess.Popen(["explorer", "/select,", str(self._last_file)])
            else:
                subprocess.Popen(["explorer", str(self.out_dir)])
        except OSError:
            pass

    def _start(self) -> None:
        if self._busy:
            return
        url = self.url_entry.get().strip()
        if not url.startswith(URL_PREFIXES):
            messagebox.showwarning(t("dl_title"), t("dl_err_no_link"))
            return
        fmt = video_download.QUALITIES[self._quality_labels.index(self.quality_menu.get())][1]
        b = self._browser_labels.index(self.browser_menu.get())
        browser = video_download.BROWSERS[b - 1] if b else None

        self._busy = True
        self._last_file = None
        self.open_btn.grid_forget()
        self.dl_btn.configure(state="disabled", text=t("dl_button_busy"), **_disabled_primary())
        self.progress.set(0)
        self.progress.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        self.status_lbl.configure(text=t("dl_status_fetching"), text_color=theme.TEXT_MUTED)
        out_dir = self.out_dir

        def worker():
            try:
                res = video_download.download(url, out_dir, fmt, browser,
                                              lambda f, s: self._queue.put(("progress", f, s)))
                self._queue.put(("done", res))
            except Exception as exc:  # noqa: BLE001
                self._queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll(self) -> None:
        latest = None
        try:
            while True:
                try:
                    item = self._queue.get_nowait()
                except queue.Empty:
                    break
                if item[0] == "progress":
                    latest = item
                else:
                    self._finish(item)
            if latest and self._busy:
                self.progress.set(max(0.0, min(1.0, latest[1])))
                self.status_lbl.configure(text=latest[2])
        finally:
            self.after(120, self._poll)

    def _finish(self, item) -> None:
        self._busy = False
        self.progress.grid_forget()
        self.dl_btn.configure(state="normal", text=t("dl_button"), **_primary())
        if self._on_engine_change:
            self._on_engine_change()
        if item[0] == "done":
            res = item[1]
            self._last_file = res.path
            self.status_lbl.configure(text=t("dl_status_done", title=res.title), text_color=theme.EMERALD_TEXT)
            self.open_btn.grid(row=0, column=1, padx=(0, 10))
            self.url_entry.delete(0, "end")
        else:
            self.status_lbl.configure(text=t("dl_status_failed"), text_color=theme.ERROR)
            messagebox.showerror(t("dl_err_title"), item[1])
