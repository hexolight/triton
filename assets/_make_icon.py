"""One-off script: build the monochrome app.ico from the original artwork.

The interface has no colour in it, and the icon sits inside the tinted title
bar, so the mark is re-inked rather than left in its original green. A paper
tile with an ink bolt is the one combination that still reads on both a dark
and a light Windows taskbar. Not part of the shipped app.

    .venv\\Scripts\\python assets\\_make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

# the source is a two-colour mark: a dark field (red channel 62) and a white bolt
FIELD_R, BOLT_R = 62, 255
PAPER = (244, 243, 239)
INK = (18, 18, 17)
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

here = Path(__file__).parent
art = Image.open(here / "logo_source.png").convert("RGBA")
art = art.crop(art.split()[-1].getbbox())

# pad to a square with the field colour, so the tile stays centred
width, height = art.size
side = max(width, height)
square = Image.new("RGBA", (side, side), art.getpixel((2, 2)))
square.paste(art, ((side - width) // 2, (side - height) // 2))

# re-ink: interpolate between paper and ink along the source's own gradient,
# which keeps the bolt's antialiased edges instead of hard-thresholding them
pixels = square.load()
mono = Image.new("RGBA", (side, side))
out = mono.load()
span = BOLT_R - FIELD_R
for y in range(side):
    for x in range(side):
        r, _g, _b, alpha = pixels[x, y]
        t = min(1.0, max(0.0, (r - FIELD_R) / span))
        out[x, y] = (*(round(p + (i - p) * t) for p, i in zip(PAPER, INK)), alpha)

radius = int(side * 0.22)
mask = Image.new("L", (side, side), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, side - 1, side - 1], radius=radius, fill=255)
rounded = Image.new("RGBA", (side, side), (0, 0, 0, 0))
rounded.paste(mono, (0, 0), mask)

rounded.save(here / "app.ico", format="ICO", sizes=SIZES)
rounded.resize((256, 256), Image.LANCZOS).save(here / "icon_preview.png")
print("app.ico written", SIZES)
