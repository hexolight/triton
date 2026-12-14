"""The vocabulary the secondary screens share with the file list.

Engines, settings and the downloader are all the same shape as the ledger on
the main screen: a name, one line that says what it is, a state on the right,
and at most one action. Keeping them literally the same component is what
makes the app feel like one instrument rather than four screens.
"""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from app.i18n import t
from app.ui import icons, theme


def _ghost() -> dict:
    return dict(fg_color="transparent", hover_color=theme.INK_HOVER, text_color=theme.TEXT,
                text_color_disabled=theme.TEXT_MUTED, border_width=0)


def screen_header(parent, title: str, on_back, row: int = 0) -> None:
    """Back, the screen's name, and the cut that separates it from its content."""
    top = ctk.CTkFrame(parent, fg_color="transparent")
    top.grid(row=row, column=0, sticky="ew")
    ctk.CTkButton(
        top, text=t("back"), image=icons.icon("chevron_left", theme.TEXT_MUTED, 15), compound="left",
        width=78, height=30, corner_radius=6, font=(theme.FONT_FAMILY, theme.SIZE_LABEL),
        command=on_back, **_ghost(),
    ).pack(side="left")
    ctk.CTkLabel(top, text=title, text_color=theme.TEXT,
                 font=(theme.FONT_STRONG, theme.SIZE_TITLE)).pack(side="left", padx=(12, 0))
    tk.Frame(parent, height=1, bg=theme.RULE, bd=0, highlightthickness=0).grid(
        row=row + 1, column=0, sticky="ew", pady=(14, 0))


class LedgerRow(ctk.CTkFrame):
    """One entry: what it is, what it is for, where it stands, what to do about it.

    `body` is an empty frame under the meta line for the rare row that needs
    more than a sentence; it stays collapsed when nothing is put in it.
    """

    def __init__(self, master, title: str, meta: str = "", *, last: bool = False):
        super().__init__(master, fg_color="transparent", corner_radius=0)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text=title, text_color=theme.TEXT, anchor="w",
                     font=(theme.FONT_STRONG, theme.SIZE_BODY)
                     ).grid(row=0, column=0, sticky="ew", padx=(4, 16), pady=(15, 0))
        self.meta_lbl = ctk.CTkLabel(self, text=meta, text_color=theme.TEXT_MUTED, anchor="w",
                                     justify="left", font=(theme.FONT_FAMILY, theme.SIZE_META))
        self.meta_lbl.grid(row=1, column=0, sticky="ew", padx=(4, 16), pady=(3, 15))

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(4, 4))
        self.body.grid_remove()

        if not last:
            tk.Frame(self, height=1, bg=theme.RULE, bd=0, highlightthickness=0).grid(
                row=3, column=0, columnspan=2, sticky="ew")

    def trailing(self) -> ctk.CTkFrame:
        """The right-hand cell: a state, an action, or both."""
        holder = ctk.CTkFrame(self, fg_color="transparent")
        holder.grid(row=0, column=1, rowspan=2, padx=(0, 4), sticky="e")
        return holder

    def show_body(self) -> None:
        """Pull the meta line up so the extra content reads as part of the row."""
        self.meta_lbl.grid_configure(pady=(3, 9))
        self.body.grid(pady=(0, 15))


def status_label(master) -> ctk.CTkLabel:
    """The dot-and-word pair that says where something stands."""
    return ctk.CTkLabel(master, text="", compound="left", anchor="e", width=116,
                        text_color=theme.TEXT_MUTED, font=(theme.FONT_FAMILY, theme.SIZE_META))


def action_button(master, command) -> ctk.CTkButton:
    return ctk.CTkButton(master, text="", width=140, height=30, corner_radius=6,
                         font=(theme.FONT_FAMILY, theme.SIZE_LABEL), command=command,
                         fg_color=theme.INK_RAISED, hover_color=theme.INK_HOVER,
                         text_color=theme.TEXT, text_color_disabled=theme.TEXT_MUTED, border_width=0)


def theme_entry(entry: ctk.CTkEntry) -> None:
    """The caret and the selection are drawn by Tk, not by us.

    Left alone they ship in the platform's blue, which belongs to no design
    system; this is the cheapest tell that a window was assembled rather than
    built, so they are taken too.
    """
    try:
        entry._entry.configure(
            insertbackground=theme.CHAMPAGNE,
            selectbackground=theme.EMERALD_SOFT,
            selectforeground=theme.TEXT,
            insertwidth=1,
        )
    except Exception:  # noqa: BLE001 - a cosmetic detail, never a failure
        pass
