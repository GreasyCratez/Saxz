"""panel_paint.py - the print on Saxz's panel, one picture per page (3 x screen pixels).

    python tools/panel_paint.py          writes tools/chassis/print_<page>.png

Dark ink on satin brass: a name board of black wood across the top with the Greasy.wtf mark (gc_mark.stamp, never the name in a
font), the SAXZ wordmark and a double rule, all in silver; a groove with a title tab round every Q-Link column, scale marks
round every knob, the names, the notes, and hand engraving like a sax bell's. Original lettering and ornament; no maker's
marks but our own.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gc_mark  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

S = 3
OUT = G.CHASSIS


def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf", "italic": "Barlow-BlackItalic.ttf"}[kind]
    return ImageFont.truetype(os.path.join(HERE, "fonts", name), int(round(size * S)))


def width(s, size, track=0.0, kind="semi"):
    f = font(size, kind)
    return sum(f.getlength(c) for c in s) / S + track * (len(s) - 1) if track else f.getlength(s) / S


def text(d, x, y, s, size, fill=G.INK, anchor="lm", track=0.0, kind="semi"):
    """Text at screen pixel x, y. Returns its width in screen pixels."""
    f = font(size, kind)
    if not track:
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
        return f.getlength(s) / S
    w = width(s, size, track, kind)
    cx = x - w / 2.0 if anchor[0] == "m" else x - w if anchor[0] == "r" else x
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="l" + anchor[1])
        cx += f.getlength(c) / S + track
    return w


def wrap(s, size, room, track, kind):
    lines, line = [], ""
    for word in s.split():
        t = (line + " " + word).strip()
        if line and width(t, size, track, kind) > room:
            lines.append(line)
            line = word
        else:
            line = t
    return lines + [line]


def frame(d, box, title, tint=G.TAB):
    """A thin rounded frame; its title sits in a dark tab at the top left, pale letters."""
    x0, y0, x1, y1 = box
    lit = tuple(int(c + (255 - c) * 0.55) for c in G.CREAM)                    # the groove: its lower lip catches the light
    d.rounded_rectangle([(x0 + 1.3) * S, (y0 + 1.3) * S, (x1 + 1.3) * S, (y1 + 1.3) * S], radius=9 * S, outline=lit, width=int(1.4 * S))
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=9 * S, outline=G.SOFT, width=int(1.4 * S))
    w = width(title, 19, 1.8)
    assert x0 + w + 30 < x1, "tab too wide: " + title
    d.rounded_rectangle([x0 * S, y0 * S, (x0 + w + 30) * S, (y0 + G.TAB_H) * S], radius=9 * S, fill=tint)
    d.rectangle([x0 * S, (y0 + 12) * S, (x0 + 12) * S, (y0 + G.TAB_H) * S], fill=tint)          # square where it meets the frame
    d.rectangle([(x0 + w + 18) * S, y0 * S, (x0 + w + 30) * S, (y0 + 12) * S], fill=tint)
    text(d, x0 + 15, y0 + G.TAB_H / 2.0 - 0.5, title, 19, G.TAB_TEXT, "lm", 1.8)


def scale(d, x, y, bipolar, steps=0):
    """Scale marks round a knob: eleven (the ends and the middle longer), or one per choice of a short list. A knob
    that goes both ways has its zero in red."""
    r = G.KNOB[0] * G.PPU
    n = steps if 2 <= steps <= 12 else 11
    for i in range(n):
        a = math.radians(-G.SWEEP / 2.0 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or 2 <= steps <= 12
        centre = bipolar and n % 2 == 1 and i == n // 2
        p = [(x + q * math.sin(a), y - q * math.cos(a)) for q in (r + 5, r + (13.5 if centre else 12 if major else 9.5))]
        d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], fill=G.CORAL_INK if centre else G.INK if major else G.SOFT,
               width=int((3.4 if centre else 2.2 if major else 1.5) * S))


def brass():
    """Satin brass: brushed from side to side, so faintly that print stays easy to read on it."""
    rng = np.random.default_rng(12)
    h, w = G.H * S, G.W * S
    lines = Image.fromarray((rng.random((h, w // 60)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    cloud = Image.fromarray((rng.random((h // 200 + 2, w // 300 + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    v = (np.asarray(lines, np.float32) - 127) * 0.050 + (np.asarray(cloud, np.float32) - 127) * 0.040
    im = np.array(G.CREAM, np.float32)[None, None] + v[..., None] * np.array([1, .96, .80], np.float32)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def name_board(im):
    """black wood with a silver double line inside its edge"""
    x0, y0, x1, y1 = (int(v * S) for v in G.PLATE_BOX)
    d = ImageDraw.Draw(im)
    d.rectangle([x0, y0, x1, y1], fill=G.PLATE)
    d.rounded_rectangle([x0 + 3 * S, y0 + 3 * S, x1 - 3 * S, y1 - 3 * S], radius=4 * S, outline=G.SILVER, width=int(1.5 * S))
    d.rounded_rectangle([x0 + 6 * S, y0 + 6 * S, x1 - 6 * S, y1 - 6 * S], radius=2 * S, outline=G.SILVER_SOFT, width=int(0.7 * S))


def header(im, d, page):
    name_board(im)
    y = G.HEADER_Y - 1
    gc_mark.stamp(im, 72 * S, int((y - 92 / gc_mark.ASPECT / 2) * S), 92 * S, G.SILVER)
    x = 184 + text(d, 184, y - 0.5, "SAXZ", 33, G.SILVER, "lm", 6.5, "italic") + 20
    d.line([x * S, (y - 14) * S, x * S, (y + 14) * S], fill=G.SILVER_SOFT, width=int(1.4 * S))
    end = x + 18 + text(d, x + 18, y + 0.5, G.SUBTITLE[page], 22, G.SILVER_SOFT, "lm", 0.4, "medium")
    right = G.JEWEL[0] - 22
    w = text(d, right, y, page, 22, G.SILVER, "rm", 3.2)
    a, b = end + 22, right - w - 20                                  # a double rule with a lozenge fills the board between them
    assert a < b - 40, "header text collides on " + page
    m = (a + b) / 2
    for dy, wd in ((-2.4, 1.3), (2.4, 0.8)):
        for p, q in ((a, m - 12), (m + 12, b)):
            d.line([p * S, (y + dy) * S, q * S, (y + dy) * S], fill=G.SILVER_SOFT, width=int(wd * S))
    d.polygon([((m - 7) * S, y * S), (m * S, (y - 6) * S), ((m + 7) * S, y * S), (m * S, (y + 6) * S)], fill=G.SILVER)

def engraving(d, cx, cy, r):
    """A sax bell's engraving: a flower of cut petals with scrolls and leaves round it, every stroke swelling like a graver's."""
    cut, lit = (112, 80, 34), tuple(int(c + (255 - c) * 0.62) for c in G.CREAM)

    def stroke(pts, wide):
        n = len(pts)
        for colour, off in ((lit, .55), (cut, 0)):
            for i in range(n):
                q = wide * (.25 + .75 * math.sin(math.pi * (i + .5) / n)) / 2
                x, y = pts[i][0] + off, pts[i][1] + off
                d.ellipse([(x - q) * S, (y - q) * S, (x + q) * S, (y + q) * S], fill=colour)

    def at(rad, deg):
        a = math.radians(deg)
        return cx + r * rad * math.cos(a), cy + r * rad * math.sin(a)

    def curve(p0, p1, p2, wide, n=70):
        stroke([((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * p1[0] + t * t * p2[0], (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * p1[1] + t * t * p2[1])
                for t in (i / (n - 1.0) for i in range(n))], wide)

    k = r / 100.0
    for i in range(8):                                                 # the flower
        a = 45 * i + 22.5
        curve(at(.09, a), at(.26, a - 34), at(.42, a), 2.6 * k)
        curve(at(.09, a), at(.26, a + 34), at(.42, a), 2.6 * k)
        for q in (-9, 0, 9):
            curve(at(.12, a + q * .6), at(.20, a + q), at(.30 - abs(q) * .004, a + q * .9), 1.2 * k, 30)
    for q in (.035, .075):
        stroke([at(q, v * 6) for v in range(61)], 1.8 * k)
    for i in range(4):                                                 # four pairs of scrolls, each with leaves on its back
        for m in (1, -1):
            a0 = 90 * i + 45
            ox, oy = at(.67, a0 + m * 22)
            turn = []
            for v in range(150):
                t = v / 149.0
                rad = r * .19 * (1 - t) ** .85 + .8
                ang = math.radians(a0 + 180 + m * (20 - 560 * t))
                turn.append((ox + rad * math.cos(ang), oy + rad * math.sin(ang)))
            curve(at(.44, a0), at(.46, a0 + m * 12), turn[0], 2.4 * k, 40)
            stroke(turn, 2.8 * k)
            for b, tip, wd in ((8, 1.0, 2.2), (24, .98, 2.0), (38, .90, 1.7)):
                curve(at(.80 - .001 * b, a0 + m * b * .8), at(.92, a0 + m * (b - 6)), at(tip, a0 + m * (b + 3)), wd * k, 36)
                curve(at(.80 - .001 * b, a0 + m * b * .8), at(.88, a0 + m * (b + 9)), at(tip, a0 + m * (b + 3)), wd * k, 36)


def paint(page, ground):
    im = ground.copy()
    d = ImageDraw.Draw(im)
    header(im, d, page)
    for caption, box, _ in G.columns(page):
        frame(d, box, caption, G.TAB)
    if page == "PLAY":
        frame(d, G.LIVE_FRAME, "THE HORN")
        x, y, pitch, lines = G.LEGEND
        for line in lines:
            assert x + text(d, x, y, line, 22, G.SOFT, "lm", 0.2, "medium") < G.MPE_BUTTON[0] - 8, line
            y += pitch
    for i, cell, name in G.cells(page):
        p = G.parts(cell)
        par = panel.params[i]
        steps = len(par[7]) if par[6] == "choice" else par[4] - par[3] + 1 if par[6] == "int" else 0      # one mark per choice or whole step
        if not panel.rocker(i):
            scale(d, p["knob"][0], p["knob"][1], par[3] == -par[4], steps)
        assert p["name"][0] + text(d, p["name"][0], p["name"][1], name, 22, G.INK, "lm", 1.4) <= cell[2] - 2, "name too wide: " + name
    for box, title, x, y, room, paragraphs in G.notes(page):
        frame(d, box, title, G.TAB)
        for n, para in enumerate(paragraphs):
            y += G.NOTE_GAP if n else 0
            for line in wrap(para, G.NOTE_SIZE, room, 0.2, "medium"):
                text(d, x, y, line, G.NOTE_SIZE, G.SOFT, "lm", 0.2, "medium")
                y += G.NOTE_PITCH
        assert y - G.NOTE_PITCH + 12 < G.SCROLL_Y, "notes too long on " + page
    for r in G.scrolls(page):
        engraving(d, *r)
    im.save(os.path.join(OUT, G.plate(page, "print")))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    ground = brass()
    for page in G.PAGES:
        paint(page, ground)
    print("print: %d pages" % len(G.PAGES))
