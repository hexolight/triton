"""The "Download video" screen: paste a link, pick a quality, download.

One download at a time. The worker thread only talks to the UI through a
queue polled from the Tk loop, the same pattern as the main window.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.core import video_download
from app.i18n import t
from app.ui import icons, theme
from app.ui.textfit import fit_text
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
        master, values=values, width=width, height=36, corner_radius=8,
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
        self._out_dir_w = -1

        self._quality_labels = [t(key) for key, _ in video_download.QUALITIES]
        self._browser_labels = [t("dl_cookies_none")] + [b.capitalize() for b in video_download.BROWSERS]

        self.grid_columnconfigure(0, weight=1)
        self._build()
        self._poll()

    # --------------------------------------------------------------- layout
    def _build(self) -> None:
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(
            top, text=t("back"), image=icons.icon("chevron_left", theme.TEXT_MUTED, 16), compound="left",
            width=84, height=34, corner_radius=8, font=(theme.FONT_FAMILY, 13),
            command=self._on_back, **_ghost(),
        ).pack(side="left")
        ctk.CTkLabel(top, text=t("dl_title"), text_color=theme.TEXT,
                     font=(theme.FONT_STRONG, 18)).pack(side="left", padx=(12, 0))
        ctk.CTkLabel(self, text=t("dl_intro"), text_color=theme.TEXT_MUTED, anchor="w", justify="left",
                     wraplength=760, font=(theme.FONT_FAMILY, 12)
                     ).grid(row=1, column=0, sticky="ew", pady=(14, 18), padx=2)

        card = ctk.CTkFrame(self, fg_color=theme.INK_RAISED, corner_radius=14)
        card.grid(row=2, column=0, sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        # link
        ctk.CTkLabel(card, text=t("dl_link_label"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, 12)).grid(row=0, column=0, sticky="w", padx=(20, 12), pady=(20, 6))
        self.url_entry = ctk.CTkEntry(
            card, height=40, corner_radius=10, placeholder_text=t("dl_link_placeholder"),
            fg_color=theme.INK, border_color=theme.INK_LINE, border_width=1, text_color=theme.TEXT,
            placeholder_text_color=theme.TEXT_MUTED, font=(theme.FONT_FAMILY, 13),
        )
        self.url_entry.grid(row=0, column=1, sticky="ew", pady=(20, 6))
        self.url_entry.bind("<Return>", lambda _e: self._start())
        ctk.CTkButton(
            card, text=t("dl_paste"), width=92, height=40, corner_radius=10, font=(theme.FONT_FAMILY, 13),
            fg_color=theme.INK_HOVER, hover_color=theme.INK_LINE, text_color=theme.TEXT, border_width=0,
            command=self._paste,
        ).grid(row=0, column=2, padx=(8, 20), pady=(20, 6))

        # quality + cookies
        ctk.CTkLabel(card, text=t("dl_quality_label"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, 12)).grid(row=1, column=0, sticky="w", padx=(20, 12), pady=6)
        opts = ctk.CTkFrame(card, fg_color="transparent")
        opts.grid(row=1, column=1, columnspan=2, sticky="w", pady=6)
        self.quality_menu = _menu(opts, self._quality_labels, 210)
        self.quality_menu.pack(side="left")
        ctk.CTkLabel(opts, text=t("dl_cookies_label"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, 12)).pack(side="left", padx=(20, 8))
        self.browser_menu = _menu(opts, self._browser_labels, 130)
        self.browser_menu.pack(side="left")
        ctk.CTkLabel(card, text=t("dl_cookies_hint"), text_color=theme.TEXT_MUTED, anchor="w", justify="left",
                     wraplength=620, font=(theme.FONT_FAMILY, 11)
                     ).grid(row=2, column=1, columnspan=2, sticky="w", pady=(2, 8))

        # folder
        ctk.CTkLabel(card, text=t("save_folder_label"), text_color=theme.TEXT_MUTED,
                     font=(theme.FONT_FAMILY, 12)).grid(row=3, column=0, sticky="w", padx=(20, 12), pady=(6, 20))
        self.out_cell = ctk.CTkFrame(card, fg_color="transparent", height=30)
        self.out_cell.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(6, 20), padx=(0, 20))
        self.out_lbl = ctk.CTkLabel(self.out_cell, text=str(self.out_dir), text_color=theme.TEXT, anchor="w",
                                    font=(theme.FONT_FAMILY, 12))
        self.out_lbl.pack(side="left")
        self.change_btn = ctk.CTkButton(self.out_cell, text=t("change"), width=70, height=30, corner_radius=8,
                                        font=(theme.FONT_FAMILY, 12), command=self._choose_dir, **_ghost())
        self.change_btn.pack(side="left", padx=(6, 0))
        self.out_cell.bind("<Configure>", lambda _e: self._refit_out())
        Tooltip(self.out_lbl, lambda: str(self.out_dir))

        # action + progress
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=3, column=0, sticky="ew", pady=(18, 0))
        bottom.grid_columnconfigure(0, weight=1)
        self.status_lbl = ctk.CTkLabel(bottom, text=t("dl_status_idle"), text_color=theme.TEXT_MUTED, anchor="w",
                                       justify="left", wraplength=560, font=(theme.FONT_FAMILY, 12))
        self.status_lbl.grid(row=0, column=0, sticky="w", padx=2)
        self.open_btn = ctk.CTkButton(bottom, text=t("quick_open_folder"), width=130, height=42, corner_radius=10,
                                      font=(theme.FONT_FAMILY, 13), command=self._reveal,
                                      fg_color=theme.INK_HOVER, hover_color=theme.INK_LINE, text_color=theme.TEXT,
                                      border_width=0)
        self.dl_btn = ctk.CTkButton(bottom, text=t("dl_button"), width=190, height=42, corner_radius=10,
                                    image=icons.icon("save", theme.INK, 16), compound="left",
                                    font=(theme.FONT_STRONG, 14), command=self._start, **_primary())
        self.dl_btn.grid(row=0, column=2)
        self.progress = ctk.CTkProgressBar(bottom, height=4, progress_color=theme.CHAMPAGNE, fg_color=theme.INK_LINE)
        self.progress.set(0)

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
            self._out_dir_w = -1
            self._refit_out()

    def _refit_out(self) -> None:
        w = self.out_cell.winfo_width()
        if w == self._out_dir_w:
            return
        self._out_dir_w = w
        room = w - self.change_btn.winfo_reqwidth() - 14
        self.out_lbl.configure(text=fit_text(self.out_lbl, str(self.out_dir), room, head_ratio=0.3))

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
