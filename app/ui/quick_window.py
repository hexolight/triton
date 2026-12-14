"""The small window the hotkey and the right-click menu open.

Same engines and the same visual language as the main window, with the list
trimmed to what fits a window you only keep open for a few seconds: a file, a
target format, one button. Output is written next to the original file, which
is where someone converting from Explorer expects it to appear.
"""

from __future__ import annotations

import queue
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path

import customtkinter as ctk
from app.core import formats
from app.core.converter_registry import convert_file
from app.core.job import Job, STATUS_PENDING, STATUS_CONVERTING, STATUS_DONE, STATUS_ERROR
from app.i18n import t
from app.shell import winmsg
from app.ui import chrome, dnd, icons, motion, theme
from app.ui.surface import Hairline
from app.ui.textfit import fit_text
from app.ui.tooltip import Tooltip
from app.utils.paths import assets_dir, staging_dir

WIDTH, HEIGHT = 400, 504
MAX_ROWS = 6  # beyond this the list summarises instead of growing the window


def _primary() -> dict:
    return dict(fg_color=theme.ACTION, hover_color=theme.ACTION_HOVER, text_color=theme.BG,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _dimmed() -> dict:
    """A primary button with nothing to do: present, but not inviting a click."""
    return dict(fg_color=theme.SURFACE_HOVER, hover_color=theme.SURFACE_HOVER, text_color=theme.TEXT_MUTED,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _ghost() -> dict:
    return dict(fg_color="transparent", hover_color=theme.SURFACE_HOVER, text_color=theme.TEXT_MUTED,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def _menu_colours() -> dict:
    return dict(fg_color=theme.SURFACE_HOVER, button_color=theme.SURFACE_HOVER, button_hover_color=theme.RULE,
                text_color=theme.TEXT, dropdown_fg_color=theme.SURFACE,
                dropdown_hover_color=theme.SURFACE_HOVER, dropdown_text_color=theme.TEXT,
                font=(theme.FONT_FAMILY, 11), dropdown_font=(theme.FONT_FAMILY, 11))


def _unique(folder: Path, name: str) -> Path:
    """Never overwrite something the user already has."""
    dest = folder / name
    n = 2
    while dest.exists():
        dest = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return dest


class QuickRow(ctk.CTkFrame):
    """The main window's ledger line, narrowed to fit a 400 pixel window."""

    def __init__(self, master, job: Job, on_remove, on_retarget):
        super().__init__(master, fg_color="transparent", corner_radius=0)
        self.job = job
        self._on_remove = on_remove
        self._full_name = job.src.name
        self._shown = ""
        self._width = -1
        self.grid_columnconfigure(0, weight=1)

        self.name_lbl = ctk.CTkLabel(self, text=self._full_name, anchor="w", text_color=theme.TEXT,
                                     font=(theme.FONT_MEDIUM, theme.SIZE_LABEL))
        self.name_lbl.grid(row=0, column=0, sticky="ew", padx=(2, 8), pady=(7, 0))
        self.status_lbl = ctk.CTkLabel(self, text="", anchor="w", text_color=theme.TEXT_MUTED,
                                       font=(theme.FONT_FAMILY, theme.SIZE_META))
        self.status_lbl.grid(row=1, column=0, sticky="ew", padx=(2, 8), pady=(0, 7))

        targets = formats.targets_for(job.src_ext)
        self.target_menu = ctk.CTkOptionMenu(
            self, values=targets or ["-"], width=70, height=26, corner_radius=2,
            command=lambda value: on_retarget(job, value), **_menu_colours())
        if job.target_ext in targets:
            self.target_menu.set(job.target_ext)
        self.target_menu.grid(row=0, column=1, rowspan=2, padx=(0, 4))

        self.remove_btn = ctk.CTkButton(self, text="", image=icons.icon("close", theme.MARK, 12),
                                        width=24, height=24, corner_radius=2, **_ghost(),
                                        command=lambda: on_remove(self))
        self.remove_btn.grid(row=0, column=2, rowspan=2, padx=(0, 2))

        Hairline(self).grid(
            row=2, column=0, columnspan=3, sticky="ew")

        self.name_lbl.bind("<Configure>", lambda _e: self._refit())
        Tooltip(self.name_lbl, lambda: str(self.job.src))
        self.refresh()

    def _refit(self) -> None:
        width = self.name_lbl.winfo_width()
        if width == self._width:
            return
        self._width = width
        shown = fit_text(self.name_lbl, self._full_name, width - 6, head_ratio=0.6,
                         min_tail=len(self.job.src.suffix) + 3)
        if shown != self._shown:
            self._shown = shown
            self.name_lbl.configure(text=shown)

    def refresh(self) -> None:
        job = self.job
        if job.status == STATUS_CONVERTING:
            text, colour = t("status_converting"), theme.MARK
        elif job.status == STATUS_DONE:
            text, colour = f"→ {job.target_ext.upper()}", theme.TEXT
        elif job.status == STATUS_ERROR:
            first = (job.error or "").strip().splitlines()
            text, colour = (first[0][:60] if first else t("status_error")), theme.ALERT
        else:
            text, colour = job.src_ext.upper(), theme.TEXT_MUTED
        self.status_lbl.configure(text=text, text_color=colour)
        self.target_menu.configure(state="disabled" if job.status == STATUS_CONVERTING else "normal")


class QuickWindow(dnd.DndWindow):
    """One window, reused: the agent hides it instead of destroying it."""

    def __init__(self, *, on_hidden=None, hotkey_label: str = "", on_open_main=None):
        super().__init__()
        self._on_hidden = on_hidden
        self._on_open_main = on_open_main
        self._hotkey_label = hotkey_label

        self.title(t("quick_title"))
        self.geometry(f"{WIDTH}x{HEIGHT}")
        self.minsize(360, 380)
        self.configure(fg_color=theme.BG)
        self._set_icon()

        self.jobs: list[Job] = []
        self.rows: list[QuickRow] = []
        self._paths: set[str] = set()
        self._converting = False
        self._saved_dirs: list[Path] = []
        self._saved_count = 0
        self._queue: queue.Queue = queue.Queue()

        self._build()
        chrome.apply(self)
        self._refresh()
        self._poll()

        self.protocol("WM_DELETE_WINDOW", self.hide)
        self.bind("<Escape>", lambda _e: self.hide())
        dnd.register(self, lambda: self._highlight(True), lambda: self._highlight(False), self.add_paths)

    # --------------------------------------------------------------- chrome
    def _set_icon(self) -> None:
        ico = assets_dir() / "app.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except tk.TclError:
                pass

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(13, 9))
        bolt = icons.logo_mark(theme.TEXT, 19)
        if bolt is not None:
            ctk.CTkLabel(header, image=bolt, text="").pack(side="left", padx=(0, 9))
        mark = icons.wordmark(t("app_title"), theme.TEXT, 15)
        if mark is not None:
            ctk.CTkLabel(header, text="", image=mark).pack(side="left")
        else:
            ctk.CTkLabel(header, text=t("app_title"), text_color=theme.TEXT,
                         font=(theme.FONT_DISPLAY, 16)).pack(side="left")
        if self._on_open_main is not None:
            open_btn = ctk.CTkButton(header, text=t("quick_open_main"), width=92, height=26,
                                     corner_radius=2, font=(theme.FONT_FAMILY, 11), **_ghost(),
                                     command=self._open_main)
            open_btn.pack(side="right")

        Hairline(self).grid(
            row=0, column=0, sticky="sew", padx=0)
        self.drop_zone = ctk.CTkFrame(self, fg_color="transparent", border_width=2,
                                      border_color=theme.BG, corner_radius=2)
        self.drop_zone.grid(row=1, column=0, sticky="nsew", padx=14, pady=(4, 0))
        self.scroll = ctk.CTkScrollableFrame(self.drop_zone, fg_color="transparent",
                                             scrollbar_button_color=theme.RULE,
                                             scrollbar_button_hover_color=theme.MARK)
        self.scroll.pack(fill="both", expand=True, padx=2, pady=2)
        self.scroll.grid_columnconfigure(0, weight=1)

        self.empty = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctk.CTkLabel(self.empty, text="", image=icons.drop_hero(50)).pack(pady=(0, 14))
        ctk.CTkLabel(self.empty, text=t("quick_empty"), text_color=theme.TEXT,
                     font=(theme.FONT_MEDIUM, theme.SIZE_BODY)).pack()
        self.hint_lbl = ctk.CTkLabel(self.empty, text=self._hint_text(), text_color=theme.TEXT_MUTED,
                                     wraplength=250, justify="center", font=(theme.FONT_FAMILY, 11))
        self.hint_lbl.pack(pady=(5, 0))
        self.more_lbl = ctk.CTkLabel(self.scroll, text="", text_color=theme.TEXT_MUTED,
                                     font=(theme.FONT_FAMILY, 11))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=16, pady=(10, 14))
        footer.grid_columnconfigure(0, weight=1)

        self.bulk_row = ctk.CTkFrame(footer, fg_color="transparent")
        self.bulk_menu = ctk.CTkOptionMenu(self.bulk_row, values=["-"], width=128, height=26,
                                           corner_radius=2, command=self._apply_bulk, **_menu_colours())
        self.bulk_menu.pack(side="left", padx=(2, 0))

        self.primary_btn = ctk.CTkButton(footer, text="", height=40, corner_radius=2,
                                         font=(theme.FONT_MEDIUM, 13), command=self._primary_action)
        self.primary_btn.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        motion.press(self.primary_btn)
        self.note_lbl = ctk.CTkLabel(footer, text="", text_color=theme.TEXT_MUTED,
                                     font=(theme.FONT_FAMILY, 10))
        self.note_lbl.grid(row=2, column=0, pady=(6, 0))

    def _hint_text(self) -> str:
        return (t("quick_hint_hotkey", combo=self._hotkey_label) if self._hotkey_label
                else t("quick_hint_plain"))

    def set_hotkey_label(self, label: str) -> None:
        self._hotkey_label = label
        self.hint_lbl.configure(text=self._hint_text())

    def _highlight(self, on: bool) -> None:
        start, end = (theme.BG, theme.ACTION) if on else (theme.ACTION, theme.BG)
        motion.fade(self.drop_zone, "border_color", start, end,
                    motion.FEEDBACK if on else motion.STATE)

    # ----------------------------------------------------------- visibility
    def show(self) -> None:
        left, top, right, bottom = winmsg.work_area_at_cursor()
        x = left + (right - left - WIDTH) // 2
        y = top + (bottom - top - HEIGHT) // 2
        self.geometry(f"{WIDTH}x{HEIGHT}+{max(left, x)}+{max(top, y)}")
        self.deiconify()
        self.lift()
        # briefly topmost: the window is opened from another app, and Windows
        # otherwise only flashes it in the taskbar
        self.attributes("-topmost", True)
        self.after(400, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def hide(self) -> None:
        if self._on_hidden is None:
            self.destroy()
            return
        self.withdraw()
        self._on_hidden()

    def _open_main(self) -> None:
        if self._on_open_main:
            self._on_open_main()
        self.hide()

    # ------------------------------------------------------------ the list
    def add_paths(self, paths) -> None:
        added = 0
        for raw in paths:
            path = Path(str(raw).strip().strip('"'))
            if path.is_dir():
                children = sorted(p for p in path.iterdir() if p.is_file())
            else:
                children = [path]
            for child in children:
                key = str(child)
                if key in self._paths or not child.is_file():
                    continue
                targets = formats.targets_for(child.suffix.lower().lstrip("."))
                if not targets:
                    continue
                job = Job(src=child, target_ext=targets[0])
                self.jobs.append(job)
                self._paths.add(key)
                added += 1
        if added:
            self._saved_dirs = []
            self._rebuild_rows()
            self._refresh()

    def _rebuild_rows(self) -> None:
        for row in self.rows:
            row.destroy()
        self.rows = []
        for index, job in enumerate(self.jobs[:MAX_ROWS]):
            row = QuickRow(self.scroll, job, self._remove_row, self._retarget)
            row.grid(row=index, column=0, sticky="ew", pady=3, padx=2)
            self.rows.append(row)
        hidden = len(self.jobs) - len(self.rows)
        if hidden > 0:
            self.more_lbl.configure(text=t("quick_more_files", count=hidden))
            self.more_lbl.grid(row=MAX_ROWS, column=0, pady=(6, 2))
        else:
            self.more_lbl.grid_forget()

    def _row_for(self, job: Job) -> QuickRow | None:
        for row in self.rows:
            if row.job is job and row.winfo_exists():
                return row
        return None

    def _remove_row(self, row: QuickRow) -> None:
        if self._converting:
            return
        row.job.removed = True
        self._paths.discard(str(row.job.src))
        self.jobs.remove(row.job)
        self._rebuild_rows()
        self._refresh()

    def _retarget(self, job: Job, value: str) -> None:
        job.target_ext = value
        if job.status in (STATUS_DONE, STATUS_ERROR):
            job.status, job.error, job.dst = STATUS_PENDING, None, None
        row = self._row_for(job)
        if row:
            row.refresh()
        self._saved_dirs = []
        self._refresh()

    def _apply_bulk(self, value: str) -> None:
        for job in self.jobs:
            if value in formats.targets_for(job.src_ext):
                self._retarget(job, value)
        self._rebuild_rows()
        self._refresh()

    # --------------------------------------------------------------- states
    def _refresh(self) -> None:
        has = bool(self.jobs)
        if has:
            self.empty.grid_forget()
        else:
            self.empty.grid(row=0, column=0, pady=(42, 0))

        shared: list[str] = []
        for ext in dict.fromkeys(job.src_ext for job in self.jobs):
            for target in formats.targets_for(ext):
                if target not in shared:
                    shared.append(target)
        if len(self.jobs) > 1 and shared:
            self.bulk_menu.configure(values=shared)
            self.bulk_menu.set(t("bulk_placeholder"))
            self.bulk_row.grid(row=0, column=0, sticky="w")
        else:
            self.bulk_row.grid_forget()

        runnable = [j for j in self.jobs if j.status in (STATUS_PENDING, STATUS_ERROR)]
        done = [j for j in self.jobs if j.status == STATUS_DONE and j.dst and j.dst.exists()]
        failed = [j for j in self.jobs if j.status == STATUS_ERROR]

        if self._converting:
            total = len(self.jobs)
            finished = sum(1 for j in self.jobs if j.status in (STATUS_DONE, STATUS_ERROR))
            self.primary_btn.configure(state="disabled", text=t("converting_progress", done=finished, total=total),
                                       **_dimmed())
        elif self._saved_dirs:
            self.primary_btn.configure(state="normal", text=t("quick_open_folder"), **_primary())
        elif done and not runnable:
            self.primary_btn.configure(state="normal", text=t("quick_save", count=len(done)), **_primary())
        else:
            self.primary_btn.configure(state="normal" if runnable else "disabled",
                                       text=t("quick_convert", count=len(runnable)),
                                       **(_primary() if runnable else _dimmed()))

        if self._saved_dirs:
            note = t("quick_saved", count=self._saved_count)
        elif failed and not self._converting:
            note = t("quick_failed", count=len(failed))
        elif has:
            note = t("quick_dest_source")
        else:
            note = ""
        self.note_lbl.configure(text=note, text_color=theme.ALERT if (failed and not self._converting
                                                                     and not self._saved_dirs)
                                else theme.TEXT_MUTED)

    def _primary_action(self) -> None:
        if self._converting:
            return
        if self._saved_dirs:
            self._reveal(self._saved_dirs[0])
            return
        runnable = [j for j in self.jobs if j.status in (STATUS_PENDING, STATUS_ERROR)]
        if runnable:
            self._convert(runnable)
        else:
            self._save()

    # ----------------------------------------------------------- conversion
    def _convert(self, runnable: list[Job]) -> None:
        self._converting = True
        self._saved_dirs = []
        for job in runnable:
            job.status, job.error = STATUS_PENDING, None
        self._refresh()
        stage = staging_dir()

        def worker() -> None:
            seen: dict[str, int] = {}
            for job in runnable:
                if job.removed:
                    continue
                self._queue.put(("status", job, STATUS_CONVERTING, None))
                try:
                    dst = job.output_path(stage)
                    count = seen.get(dst.name.lower(), 0)
                    seen[dst.name.lower()] = count + 1
                    if count:
                        dst = dst.with_stem(f"{dst.stem} ({count + 1})")
                    if dst.exists():
                        dst.unlink()
                    convert_file(job.src, dst)
                    job.dst = dst
                    self._queue.put(("status", job, STATUS_DONE, None))
                except Exception as exc:  # noqa: BLE001 - shown on the row
                    self._queue.put(("status", job, STATUS_ERROR, str(exc)))
            self._queue.put(("finished",))

        threading.Thread(target=worker, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                try:
                    item = self._queue.get_nowait()
                except queue.Empty:
                    break
                if item[0] == "status":
                    _, job, status, error = item
                    job.status, job.error = status, error
                    row = self._row_for(job)
                    if row:
                        row.refresh()
                    self._refresh()
                elif item[0] == "finished":
                    self._converting = False
                    self._refresh()
        except tk.TclError:
            return  # the window is going away
        finally:
            self.after(120, self._poll)

    # --------------------------------------------------------------- saving
    def _save(self) -> None:
        saved = 0
        folders: list[Path] = []
        for job in self.jobs:
            if job.status != STATUS_DONE or not job.dst or not job.dst.exists():
                continue
            folder = job.src.parent
            try:
                shutil.copy2(job.dst, _unique(folder, job.dst.name))
            except OSError as exc:
                job.status, job.error = STATUS_ERROR, str(exc)
                row = self._row_for(job)
                if row:
                    row.refresh()
                continue
            saved += 1
            if folder not in folders:
                folders.append(folder)
        self._saved_count = saved
        self._saved_dirs = folders
        self._refresh()

    def _reveal(self, folder: Path) -> None:
        try:
            subprocess.Popen(["explorer", str(folder)])
        except OSError:
            pass


def saved_theme() -> str:
    """The palette the user chose in the main window, so every surface agrees."""
    try:
        from app.shell import settings

        return "light" if settings.load().get("theme") == "light" else "dark"
    except Exception:  # noqa: BLE001 - not Windows, or nothing saved yet
        return "dark"


def run(paths: list[str]) -> None:
    """`--quick` with no agent behind it: one window, and closing it ends the process."""
    from app.shell import registry

    def open_main() -> None:
        try:
            subprocess.Popen(registry.launch_argv(), close_fds=True)
        except OSError:
            pass

    theme.init()
    theme.set_mode(saved_theme())
    window = QuickWindow(on_open_main=open_main)
    window.add_paths(paths)
    window.show()
    window.mainloop()
