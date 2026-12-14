"""Drawn icons: one 24-unit grid, one stroke weight, round caps and joins.

Drawn at runtime with PIL (supersampled) so any palette colour works and
there is no Unicode glyph standing in for an icon.
"""

from __future__ import annotations

import math
from functools import lru_cache

import customtkinter as ctk
from PIL import Image, ImageDraw

from app.ui import fonts, theme
from app.utils.paths import assets_dir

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
    # the two things the app does, drawn on the same grid as everything else:
    # one format becoming another, and a frame with something playing in it
    "convert": [
        [(3.5, 9), (20.5, 9)], [(16.2, 5.2), (20.5, 9), (16.2, 12.8)],
        [(20.5, 15), (3.5, 15)], [(7.8, 11.2), (3.5, 15), (7.8, 18.8)],
    ],
    "video": [
        [(3.6, 5.4), (20.4, 5.4), (20.4, 18.6), (3.6, 18.6), (3.6, 5.4)],
        [(10.2, 9.3), (15.6, 12), (10.2, 14.7), (10.2, 9.3)],
    ],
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


def _pair(token) -> tuple[str, str]:
    """A design token is a (light, dark) pair; a bare colour is both."""
    return (token, token) if isinstance(token, str) else (token[0], token[1])


@lru_cache(maxsize=None)
def icon(name: str, token, size: int = 16) -> ctk.CTkImage:
    """Drawn once per theme, so switching themes needs no re-render."""
    light, dark = _pair(token)
    return ctk.CTkImage(light_image=_render(name, light, size * 2),  # 2x for high-DPI
                        dark_image=_render(name, dark, size * 2), size=(size, size))


def _disc(colour: str, px: int) -> Image.Image:
    big = px * _SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([0, 0, big - 1, big - 1], fill=_rgb(colour) + (255,))
    return img.resize((px, px), Image.LANCZOS)


@lru_cache(maxsize=None)
def dot(token, size: int = 8) -> ctk.CTkImage:
    light, dark = _pair(token)
    return ctk.CTkImage(light_image=_disc(light, size * 2), dark_image=_disc(dark, size * 2),
                        size=(size, size))


def _hero(colour: str, size: int) -> Image.Image:
    """The empty state, drawn in line rather than filled.

    A disc behind the glyph is a button shape where there is no button; the
    stroke on its own keeps the surface unbroken.
    """
    px = size * 2
    big = px * _SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    unit = big / 24
    fill = _rgb(colour) + (255,)
    for pts in _SHAPES["drop"]:
        _stroke(draw, pts, unit, 1.4 * unit, fill)
    return img.resize((px, px), Image.LANCZOS)


@lru_cache(maxsize=None)
def drop_hero(size: int = 56) -> ctk.CTkImage:
    light, dark = _pair(theme.MARK)
    return ctk.CTkImage(light_image=_hero(light, size), dark_image=_hero(dark, size), size=(size, size))





def _display_font(px: int, weight: str = "Medium"):
    """The bundled face at a chosen weight, or nothing if it is missing."""
    from PIL import ImageFont

    path = fonts.file()
    if not path.exists():
        return None
    try:
        face = ImageFont.truetype(str(path), px)
        face.set_variation_by_name(weight)
        return face
    except OSError:
        return None


def _set_text(text: str, colour: str, size: int, weight: str, tracking: float):
    """Draw a line of display type letter by letter, so the spacing is ours."""
    font = _display_font(size * _SS, weight)
    if font is None:
        return None
    gap = size * _SS * tracking
    widths = [font.getbbox(ch)[2] - font.getbbox(ch)[0] if ch != " " else font.getlength(" ")
              for ch in text]
    ascent, descent = font.getmetrics()
    width = round(sum(widths) + gap * max(0, len(text) - 1)) + 4 * _SS
    img = Image.new("RGBA", (max(width, 1), ascent + descent), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x = float(2 * _SS)
    for ch, advance in zip(text, widths):
        if ch != " ":
            draw.text((x - font.getbbox(ch)[0], 0), ch, font=font, fill=_rgb(colour) + (255,))
        x += advance + gap
    return img


@lru_cache(maxsize=None)
def lettering(text: str, token, size: int = 18, weight: str = "Medium",
              tracking: float = 0.0) -> ctk.CTkImage | None:
    """Display type as an image.

    Tk has no letter-spacing and no variable-font axes, and this world is built
    on both. Headings are therefore drawn rather than set in a label; body text
    stays in real labels, where it can be measured, wrapped and read.
    Returns None without the bundled face, and the caller falls back to a label.
    """
    light, dark = _pair(token)
    a = _set_text(text, light, size, weight, tracking)
    b = _set_text(text, dark, size, weight, tracking)
    if a is None or b is None:
        return None
    # trim the sides to the ink, but keep the full ascent and descent: cropping
    # vertically would sit a line with a descender on a different baseline from
    # one without, and two headings side by side would not line up
    ink = a.getbbox()
    box = (ink[0], 0, ink[2], a.height) if ink else (0, 0, a.width, a.height)
    a, b = a.crop(box), b.crop(box)
    final = (max(1, round(a.width / _SS)), max(1, round(a.height / _SS)))
    return ctk.CTkImage(light_image=a.resize(final, Image.LANCZOS),
                        dark_image=b.resize(final, Image.LANCZOS), size=final)


def wordmark(text: str, token, size: int = 18, tracking: float = 0.2) -> ctk.CTkImage | None:
    """The product name: upper case, widely spaced, the plate on the machine."""
    return lettering(text.upper(), token, size, "Medium", tracking)


def _bolt(colour: str, size: int) -> Image.Image | None:
    """The logo's own bolt, taken out of the artwork and re-inked.

    The mark stays the one the product already had; only its colour joins this
    world, because the world has no colour in it.
    """
    source = assets_dir() / "logo.png"
    if not source.exists():
        return None
    big = size * _SS
    art = Image.open(source).convert("RGBA").resize((big, big), Image.LANCZOS)
    pixels = art.load()
    mask = Image.new("L", (big, big), 0)
    mask_px = mask.load()
    for y in range(big):
        for x in range(big):
            r, g, b, alpha = pixels[x, y]
            # the bolt is the light shape inside the tile
            value = (r + g + b) / 3
            mask_px[x, y] = int(alpha * max(0.0, min(1.0, (value - 120) / 90)))
    out = Image.new("RGBA", (big, big), _rgb(colour) + (0,))
    out.putalpha(mask)
    return out.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=None)
def logo_mark(token, size: int = 26) -> ctk.CTkImage | None:
    light, dark = _pair(token)
    a, b = _bolt(light, size * 2), _bolt(dark, size * 2)
    if a is None or b is None:
        return None
    return ctk.CTkImage(light_image=a, dark_image=b, size=(size, size))
