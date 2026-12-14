"""Drawn icons: one 24-unit grid, one stroke weight, round caps and joins.

Drawn at runtime with PIL (supersampled) so any palette colour works and
there is no Unicode glyph standing in for an icon.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw

from app.ui import theme

_SS = 4          # supersampling factor
_STROKE = 2.2    # in 24-unit grid space


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _arc(cx: float, cy: float, r: float, a0: float, a1: float, n: int = 10) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
         cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
        for i in range(n + 1)
    ]


# name -> list of polylines in 24-unit space
_SHAPES: dict[str, list[list[tuple[float, float]]]] = {
    "close": [[(6, 6), (18, 18)], [(18, 6), (6, 18)]],
    "arrow_right": [[(4, 12), (20, 12)], [(14, 6), (20, 12), (14, 18)]],
    "chevron_left": [[(15, 5), (8, 12), (15, 19)]],
    "save": [
        [(12, 3), (12, 14)],
        [(7, 9.5), (12, 14.5), (17, 9.5)],
        [(4, 16), (4, 18)] + _arc(7, 18, 3, 180, 90, 5) + _arc(17, 18, 3, 90, 0, 5) + [(20, 18), (20, 16)],
    ],
    "alert": [_arc(12, 12, 9, 0, 360, 36), [(12, 7.5), (12, 13)], [(12, 16.6), (12, 16.7)]],
    "check": [[(5, 12.5), (10, 17.5), (19, 7)]],
    "folder": [[(3.6, 18.6), (3.6, 6.4), (9.2, 6.4), (11.2, 9.1), (20.4, 9.1),
                (20.4, 18.6), (3.6, 18.6)]],
    # a field to drop into, marked at its corners: the save glyph already means
    # "save this", and one mark cannot stand for two different things
    "drop": [
        [(4, 8.5), (4, 5), (7.5, 5)], [(16.5, 5), (20, 5), (20, 8.5)],
        [(20, 15.5), (20, 19), (16.5, 19)], [(7.5, 19), (4, 19), (4, 15.5)],
        [(12, 7.5), (12, 14.8)], [(8.8, 11.6), (12, 14.8), (15.2, 11.6)],
    ],
    # two tracks with a handle each: settings, without borrowing a gear glyph
    "sliders": [
        [(4, 8.5), (20, 8.5)], _arc(15, 8.5, 2.7, 0, 360, 20),
        [(4, 15.5), (20, 15.5)], _arc(9, 15.5, 2.7, 0, 360, 20),
    ],
}


def _stroke(draw: ImageDraw.ImageDraw, pts, unit: float, width: float, fill) -> None:
    px = [(x * unit, y * unit) for x, y in pts]
    draw.line(px, fill=fill, width=round(width), joint="curve")
    r = width / 2
    for x, y in (px[0], px[-1]):
        draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _render(name: str, colour: str, px: int) -> Image.Image:
    big = px * _SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    unit = big / 24
    fill = _rgb(colour) + (255,)
    for pts in _SHAPES[name]:
        _stroke(draw, pts, unit, _STROKE * unit, fill)
    return img.resize((px, px), Image.LANCZOS)


@lru_cache(maxsize=None)
def icon(name: str, colour: str, size: int = 16) -> ctk.CTkImage:
    img = _render(name, colour, size * 2)  # 2x for high-DPI
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


@lru_cache(maxsize=None)
def dot(colour: str, size: int = 10) -> ctk.CTkImage:
    px = size * 2
    big = px * _SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([0, 0, big - 1, big - 1], fill=_rgb(colour) + (255,))
    img = img.resize((px, px), Image.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


@lru_cache(maxsize=None)
def drop_hero(size: int = 62) -> ctk.CTkImage:
    """The empty state, drawn in line rather than filled.

    A disc behind the glyph is a button shape where there is no button; the
    stroke on its own keeps the surface unbroken.
    """
    px = size * 2
    big = px * _SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    unit = big / 24
    fill = _rgb(theme.CHAMPAGNE_DIM) + (255,)
    for pts in _SHAPES["drop"]:
        _stroke(draw, pts, unit, 1.5 * unit, fill)
    img = img.resize((px, px), Image.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


_BRAND_FONTS = ("georgia.ttf", "Georgia.ttf", "times.ttf")


def _brand_font(px: int):
    from PIL import ImageFont

    for name in _BRAND_FONTS:
        for folder in (Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",):
            path = folder / name
            if path.exists():
                try:
                    return ImageFont.truetype(str(path), px)
                except OSError:
                    continue
    return None


@lru_cache(maxsize=None)
def wordmark(text: str, colour: str, size: int = 18, tracking: float = 0.16) -> ctk.CTkImage | None:
    """The product name drawn letter by letter, so the spacing is ours.

    Tk fonts have no tracking, and the name carries the whole identity in a
    window with no other display type, so it is set here instead: small caps
    height, wide even spacing, the look of a plate rather than a heading.
    Returns None where the brand face is unavailable, and the caller falls
    back to an ordinary label.
    """
    font = _brand_font(size * _SS)
    if font is None:
        return None
    letters = list(text.upper())
    gap = size * _SS * tracking
    widths = [font.getbbox(ch)[2] - font.getbbox(ch)[0] for ch in letters]
    ascent, descent = font.getmetrics()
    width = round(sum(widths) + gap * (len(letters) - 1)) + 2 * _SS
    height = ascent + descent

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x = float(_SS)
    for ch, advance in zip(letters, widths):
        draw.text((x - font.getbbox(ch)[0], 0), ch, font=font, fill=_rgb(colour) + (255,))
        x += advance + gap

    box = img.getbbox() or (0, 0, width, height)
    img = img.crop(box)
    final = (max(1, round(img.width / _SS)), max(1, round(img.height / _SS)))
    img = img.resize(final, Image.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=final)
