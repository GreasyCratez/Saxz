"""Saxz artwork that is not part of the rendered panel, drawn from code (Pillow + NumPy).

What shows behind PLAY's two panes of glass: the ground behind the horn (the horn itself is rendered: tools/render_horn.py), the
breath going into it, and the pad, a field of small waves. Each little wave is one cycle of the pressure at the reed, worked out from
the engine's own laws at that place of the pad: left to right the cut of the pipe (half way = a square, near the end = a long and a short
part), up the double reed (a sharper corner, and the pipe's own ring on it). Teal is straight, gold flared, coral the double reed. Then
the pad's puck and the Sounds mode tile's background. The panel itself is tools/panel_paint.py + tools/render_plates.py.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import panel
import panel_geom as G

HERE = Path(__file__).resolve().parent


@lru_cache(None)
def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), size)


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def film(name, frames, box):
    im = Image.open(HERE / "chassis" / (name + ".png")).convert("RGBA")
    assert im.size == (box[2], box[3] * frames)
    return im


def ground():
    """behind the horn: dark red cloth, lighter where the horn lies so that black wood shows"""
    w, h = G.HORN_BOX[2:]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((x - w * .46) / (w * .62)) ** 2 + ((y - h * .46) / (h * .78)) ** 2)
    v = np.clip(1 - d, 0, 1)[..., None] ** 1.2
    a = np.array((20, 9, 9), np.float32) + v * np.array((78, 36, 28), np.float32)
    rng = np.random.default_rng(5)                            # a little grain, so the fade has no steps
    return Image.fromarray(np.clip(a + rng.normal(0, 1.1, (h, w, 1)), 0, 255).astype("u1")).convert("RGBA")


def breath():
    """the air going in at the reed: panel.AIRS strengths"""
    w, h = G.AIR_BOX[2:]
    s, out = 2, Image.new("RGBA", (w, h * panel.AIRS))
    tip = (6, 50)
    y, x = np.mgrid[0:h * s, 0:w * s].astype(np.float32) / s
    for f in range(1, panel.AIRS):
        q = f / (panel.AIRS - 1.0)
        dx, dy = x - tip[0], y - tip[1]
        glow = np.exp(-(dx / (10 + 26 * q)) ** 2 - (dy / (7 + 17 * q)) ** 2) * (.25 + .6 * q)
        a = np.clip(glow, 0, 1)
        im = np.dstack([np.full_like(a, 255), 214 - 40 * q + 0 * a, 150 - 60 * q + 0 * a, a * 255]).astype("u1")
        out.paste(Image.fromarray(im, "RGBA").resize((w, h), Image.LANCZOS), (0, h * f))
    return out


def wave(pipe, reed, n=240):
    """one cycle of the pressure at the reed, pipe and reed 0..1"""
    cut = .5 * (((.142 + (.115 - .142) * reed) * 1.15) / .5) ** pipe
    t = np.arange(n) / float(n)
    y = np.where(t < 1 - cut, cut, -(1 - cut))                      # above for the long part, below for the short one: no steady pressure left
    k = np.arange(n // 2 + 1)
    F = np.fft.rfft(y) * np.exp(-(k / (9 + 11 * reed)) ** 2)
    F = F * (1 + 1.5 * reed * np.exp(-((k - 9 - 4 * pipe) / 2.2) ** 2))      # the cane rings
    y = np.fft.irfft(F, n)
    y -= (y.max() + y.min()) / 2
    return np.roll(y / np.abs(y).max(), int(n * (.5 * cut - .5)))


COLS, ROWS = 7, 4
CORNERS = [("CLARINET", 0, 0), ("SAX", 1, 0), ("DUDUK", 0, 1), ("OBOE", 1, 1)]


def tint(a, b):
    return mix(mix(G.CORNER[0], G.CORNER[1], a), mix(G.CORNER[2], G.CORNER[3], a), b)


def pad_bed():
    w, h, s = G.PAD_W, G.PAD_H, 3
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ix, iy = G.PAD_IN
    cw, ch = (w - 2.0 * ix) / (COLS - 1), (h - 2.0 * iy) / (ROWS - 1)      # the first and last wave sit on the pad's edges
    for c in range(COLS):
        for r in range(ROWS):
            a, b = c / (COLS - 1.0), 1 - r / (ROWS - 1.0)
            colour = tint(a, b)
            x0, yc = ix + (c - .5) * cw + 6, iy + r * ch
            y = wave(a, b)
            y = np.concatenate([y, y[:1]])
            pts = [((x0 + i / (len(y) - 1.0) * (cw - 12)) * s, (yc - q * (ch / 2 - 9)) * s) for i, q in enumerate(y)]
            d.line([(x0 * s, yc * s), ((x0 + cw - 12) * s, yc * s)], fill=colour + (40,), width=s)
            d.line(pts, fill=colour + (205,), width=int(1.8 * s), joint="curve")
    glow = im.filter(ImageFilter.GaussianBlur(3.0 * s))
    glow.alpha_composite(im)
    im = glow.resize((w, h), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for name, a, b in CORNERS:
        d.text((8 if a == 0 else w - 8, h - 9 if b == 0 else 9), name, font=font(16), fill=mix(tint(a, b), (255, 255, 255), .45) + (255,),
               anchor="lm" if a == 0 else "rm")
    return im


def puck():
    """where the player put the horn: a pale ring with a dot, about 38 px"""
    z, s = 46, 6
    im = Image.new("RGBA", (z * s, z * s))
    c = z * s / 2.0

    def ring(d, col, wd):
        d.ellipse([c - 18 * s, c - 18 * s, c + 18 * s, c + 18 * s], outline=col, width=int(wd * s))
        d.ellipse([c - 4 * s, c - 4 * s, c + 4 * s, c + 4 * s], fill=col)

    d = ImageDraw.Draw(im)
    d.ellipse([c - 19 * s, c - 19 * s, c + 19 * s, c + 19 * s], fill=(14, 8, 6, 150))
    ring(d, (8, 4, 4, 220), 5.5)
    im = im.filter(ImageFilter.GaussianBlur(1.0 * s))
    ring(ImageDraw.Draw(im), G.WARM + (255,), 2.6)
    return im.resize((z, z), Image.LANCZOS)


def tile_art(w=1080, h=440):
    """Background for the Sounds mode tile: the sax itself on its red cloth."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    v = np.clip(1.15 - np.sqrt(((x - w * .5) / (w * .72)) ** 2 + ((y - h * .45) / (h * .95)) ** 2), 0, 1)[..., None]
    im = Image.fromarray(np.clip(np.array((40, 12, 14)) + v * np.array((150, 44, 30)), 0, 255).astype("u1")).convert("RGBA")
    im.alpha_composite(Image.open(HERE / "chassis/tile_horn.png").convert("RGBA"))
    return im.convert("RGB")
