"""Saxz's skin: the live parts on top of the rendered instrument.

    python tools/make_skin.py build/params.json skins --preview docs/skin-preview

The pages are 3D plates baked once with Blender (tools/panel_paint.py, then tools/render_plates.py -> tools/chassis/,
checked in). This script needs only Pillow + NumPy and writes skins/ (TUI.json, Q-Links.json, PNGs):

  knobs      the plate holds the knob; one film strip holds its engraved pointer (handbook
             shared/knob_indent_line.py, copied into tools/)
  read-outs  the plate holds the dark glass; the live value is a warm white Label on it
  rockers    a parameter with two choices is a rocker switch: two pictures, cut from the page baked with every switch
             off and with every switch on
  the horn   PLAY's upper glass: film strips driven by the display parameters the engine sets. The horn bends with where the pad's
             spot really is (Pipe Now), the reed turns from single to double (Reed Now), and the breath glows at its tip (Air Now)
  pearls     the nine keys under it go down with the fingering of the note played (Key 1..9)
  the pad    PLAY's lower glass: left to right Pipe, up and down Reed

Six function keys (the SDK adds the MPE page as PLAY's second, from mpe_ui.json), every page in vertical Q-Link columns (top knob = top control); the page lists and the parameter
order come from tools/panel.py, every position from tools/panel_geom.py.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path
from PIL import Image, ImageDraw

here = Path(__file__).resolve().parent
sdk = Path(os.getenv("MPC_SDK", here.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
from gen_ui import (  # noqa: E402
    Obj, obj, entry, component_definition as comp, action,
    button_data, knob_filmstrip_data, overlay_component, knob_overlay_data, dump_json,
)
import art, gc_mark, panel  # noqa: E402  # gc_mark prints the Greasy.wtf mark via panel_paint.py
import panel_geom as G  # noqa: E402
from knob_indent_line import indent_line_strip  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("params", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--preview", type=Path, required=True)
args = ap.parse_args()
for path in (args.out, args.preview):
    path.mkdir(parents=True, exist_ok=True)

P = json.loads(args.params.read_text(encoding="utf-8"))["params"]
assert len(P) == len(panel.params) + 8 and all(p["name"] == q[1] for p, q in zip(P, panel.params)), \
    "tools/panel.py and %s disagree" % args.params

ID = panel.ID
CHASSIS = here / "chassis"
PTR = json.loads((CHASSIS / "pointer.json").read_text(encoding="utf-8"))

WARM = G.WARM
FOCUS = G.CORAL
KNOB_BOX = 72                     # the pointer strip's frame: the whole knob is the drag area
POINTER_FRAMES = 101
VALUE_SIZE = 28

# ---- what the previews show in the place the engine fills in while it plays: a written G held ---------------------------
SHOW = {ID["npipe"]: 1.0, ID["nreed"]: 0.0, ID["nair"]: .75, **{ID["pearl%d" % k]: 1.0 for k in (1, 2, 3)}}


def handle(i): return "Parameter %d" % i
def rect(*v): return " ".join(str(int(round(x))) for x in v)
def argb(c): return "ff%02x%02x%02x" % tuple(c[:3])
def norm(i): return SHOW.get(i, P[i]["default"])


assets = {}
defs = {"knob overlay": overlay_component("KnobOverlay", knob_overlay_data(False), "ff1a1c1c")}
tabs, links, touch = [], [], []
ACTS = [
    action("Mouse Down", "Q-Link", "Data", ""),
    action("Double Click", "Show Overlay", "Data", "knob overlay"),
    action("Enter Pressed", "Show Overlay", "Data", "knob overlay"),
]


def asset(name, make):
    if name not in assets:
        assets[name] = make()
    return name


def frame_of(name, frames, v):
    im = assets[name]
    h = im.height // frames
    f = min(frames - 1, max(0, int(round(v * (frames - 1)))))
    return im.crop((0, f * h, im.width, (f + 1) * h))


def shown(i):
    """Preview only: what the MPC's value label shows. That is the engine's value text alone; the MPC does not add
    the parameter's unit field (SDK docs/host-contract.md), so a unit has to be in the text itself."""
    return P[i]["display"]


def value_label(col, size, just="left"):
    return obj(
        ("version", 1),
        ("textStyle", obj(
            ("version", 1),
            ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(size)))),
            ("colour", argb(col)),
            ("justification", just + " verticallyCentred"),
            ("case", "Original"),
        )),
        ("type", "Value"),
        ("handleName", "Data"),
    )


def focus(w, h, col):
    return entry(
        "focus", "Focus",
        obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", argb(col)),
            ("backgroundInset", 1.0), ("outlineThickness", 2.0)),
        rect(0, 0, w, h), "No", "Show", "WhenFocussed",
    )


def strip_data(file, frames):
    return Obj([("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", file), ("numFrames", frames), ("handleName", "Data")])


def picture(name, file, frames, i, x, y):
    """A film strip that shows a parameter (no touch)."""
    im = assets[file]
    w, h = im.width, im.height // frames
    kids.append(entry(name, "Image", strip_data(file, frames), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
    fg.alpha_composite(frame_of(file, frames, norm(i)), (int(x), int(y)))


def pointer_strip(paint=(34, 22, 18)):
    """The cap's dark line, turning in the plate's own tilt. One strip serves every knob: the camera is orthographic."""
    c = KNOB_BOX / 2.0
    return indent_line_strip(
        KNOB_BOX, POINTER_FRAMES, (c, c + PTR["dy"]), (PTR["rx"], 0), (0, -PTR["ry"]),
        sweep=G.SWEEP, rho=(0.16, 0.95), width=0.19, depth=1.0, paint=paint,
    )


def live_text(x, y, w, h, s, size, col):
    """Preview only: roughly what the MPC's own value label will show."""
    ImageDraw.Draw(fg).text((x, y + h / 2.0), s, font=art.font(int(round(size * 0.72)), "bold"), fill=col, anchor="lm")


def cell(i, q):
    """One knob with its live value: the whole cell selects its Q-Link column, the knob's own box turns it."""
    x0, y0, x1, y1 = q
    w, h = x1 - x0, y1 - y0
    p = G.parts(q)
    kx, ky = p["knob"]
    wx0, wy0, wx1, wy1 = p["window"]
    switch = panel.rocker(i)
    text_w = wx1 - wx0 - 12
    if switch:                                                  # tap to tip it over
        px, py, pw, ph = G.ROCKER_PATCH
        bx, by = kx + px, ky + py
        pid = panel.params[i][0]
        off = asset("%s_off.png" % pid, lambda: rocker_cut((bx, by, bx + pw, by + ph), False))
        on = asset("%s_on.png" % pid, lambda: rocker_cut((bx, by, bx + pw, by + ph), True))
        control = entry("switch", "Button", button_data(on, off, 1, 1), rect(bx - x0, by - y0, pw, ph), "No", "Show", "Always")
        key = "cell " + pid
    else:
        file = asset("pointer.png", pointer_strip)
        control = entry("knob", "Knob", knob_filmstrip_data(file, POINTER_FRAMES),
                        rect(kx - x0 - KNOB_BOX / 2, ky - y0 - KNOB_BOX / 2, KNOB_BOX, KNOB_BOX), "No", "Show", "Always")
        key = "cell %d %d" % (w, text_w)
    if key not in defs:
        defs[key] = comp(
            ACTS,
            [
                focus(w, h, FOCUS),
                control,
                entry("value", "Label", value_label(WARM, VALUE_SIZE), rect(wx0 - x0 + 9, wy0 - y0, text_w, wy1 - wy0), "No", "Show", "Always"),
            ],
            "00000000",
        )
    kids.append(entry(P[i]["name"], key, obj(("version", 1), ("handleName", "Data")),
                      rect(x0, y0, w, h), "Yes", "Hide", "Always", remap=[("Data", handle(i))]))
    touch.append((len(tabs), P[i]["name"], x0, y0, w, h))
    s = shown(i)
    assert art.font(int(round(VALUE_SIZE * 0.72)), "bold").getlength(s) <= text_w, "value too wide: %s" % s
    live_text(wx0 + 9, wy0, text_w, wy1 - wy0, s, VALUE_SIZE, WARM)
    if switch:
        fg.alpha_composite(assets[on if norm(i) > .5 else off].convert("RGBA"), (int(bx), int(by)))
    else:
        fg.alpha_composite(frame_of(file, POINTER_FRAMES, norm(i)), (int(kx - KNOB_BOX / 2), int(ky - KNOB_BOX / 2)))


def rocker_cut(box, on):
    """A switch from the page's own bake; the lit one runs into the plate over 3 px, so its shadow has no edge."""
    box = tuple(int(v) for v in box)
    off = Image.open(CHASSIS / G.plate(PAGE)).convert("RGB").crop(box)
    if not on:
        return off
    lit = Image.open(CHASSIS / G.plate(PAGE, "on")).convert("RGB").crop(box)
    mask = Image.new("L", lit.size, 0)
    for k, v in enumerate((60, 130, 200, 255)):
        ImageDraw.Draw(mask).rectangle([k, k, lit.width - 1 - k, lit.height - 1 - k], fill=v)
    return Image.composite(lit, off, mask)


def pearl_cut(k):
    """a pearl key from PLAY's two bakes: up, then down"""
    px, py, w, h = G.PEARL_PATCH
    box = (G.PEARL_X[k] + px, G.PEARL_Y + py, G.PEARL_X[k] + px + w, G.PEARL_Y + py + h)
    out = Image.new("RGBA", (w, h * 2))
    for f, kind in enumerate(("plate", "on")):
        im = Image.open(CHASSIS / G.plate("PLAY", kind)).convert("RGB").crop(box)
        if f:                                               # down: lit from below, so it can be seen from where you play
            px_ = im.load()
            for yy in range(h):
                for xx in range(w):
                    q = min(1.0, max(0.0, G.PEARL_R + 1.5 - math.hypot(xx + px, yy + py + 2)))
                    px_[xx, yy] = tuple(int(v * (1 - q + q * k)) for v, k in zip(px_[xx, yy], (1.0, .70, .30)))
        out.paste(im, (0, h * f))
    return out


def the_horn():
    bg.alpha_composite(art.ground(), G.HORN_BOX[:2])
    picture("breath", asset("breath.png", art.breath), panel.AIRS, ID["nair"], *G.AIR_BOX[:2])
    picture("horn", asset("horn.png", lambda: art.film("horn", panel.BENDS, G.HORN_BOX)), panel.BENDS, ID["npipe"], *G.HORN_BOX[:2])
    picture("reed", asset("mouth.png", lambda: art.film("mouth", panel.BLADES, G.MOUTH_BOX)), panel.BLADES, ID["nreed"], *G.MOUTH_BOX[:2])
    for k in range(panel.PEARLS):
        picture("pearl %d" % (k + 1), asset("pearl_%d.png" % k, lambda: pearl_cut(k)), 2, ID["pearl%d" % k],
                G.PEARL_X[k] + G.PEARL_PATCH[0], G.PEARL_Y + G.PEARL_PATCH[1])
    (x, y), w, h = G.PAD_XY, G.PAD_W, G.PAD_H
    bg.alpha_composite(art.pad_bed(), (x, y))
    x, y, w, h = x + G.PAD_IN[0], y + G.PAD_IN[1], w - 2 * G.PAD_IN[0], h - 2 * G.PAD_IN[1]
    im = assets[asset("puck.png", art.puck)]
    ix, iy = ID["pipe"], ID["reed"]
    kids.append(entry("horn pad", "XYPad", obj(("version", 1), ("xPositionHandle", handle(ix)), ("yPositionHandle", handle(iy)), ("image", "puck.png")),
                      rect(x, y, w, h), "No", "Show", "Always"))
    touch.append((len(tabs), "horn pad", x, y, w, h))
    px, py = x + norm(ix) * w - im.width / 2.0, y + (1 - norm(iy)) * h - im.height / 2.0
    fg.alpha_composite(im, (int(round(px)), int(round(py))))


# ---- page plumbing -------------------------------------------------------------------------------------------
def begin(name):
    global bg, fg, kids, PAGE
    PAGE = name
    bg = Image.open(CHASSIS / G.plate(name)).convert("RGBA")
    assert bg.size == (G.W, G.H)
    fg = Image.new("RGBA", bg.size)
    kids = []


def qmap(groups):
    q = {13 + c - 4 * r: v for c, col in enumerate(groups) for r, v in enumerate(col)}
    return Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))


def finish(name, groups, boxes):
    num = len(tabs)
    _, key, sub = panel.TABS[num]
    assert panel.TABS[num][0] == name
    file = "page_%d.png" % num
    assets[file] = bg.convert("RGB")
    tabs.append(obj(
        ("version", 1),
        ("tabName", name),
        ("fnKeyIndex", key),
        ("fnKeySubIndex", sub),
        ("componentDefinition", comp([], kids, argb(G.CREAM), bg_image=file)),
        ("qlinkBoundsData", boxes),
    ))
    links.append(obj(("Tab", key + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
    im = bg.copy()
    im.alpha_composite(fg)
    im.convert("RGB").save(args.preview / ("%d-%s.png" % (num + 1, name)))
    d = ImageDraw.Draw(im)
    for b in boxes:
        x, y, w, h = map(int, b.split())
        d.rounded_rectangle((x, y, x + w, y + h), 6, outline=(220, 60, 30), width=2)
    im.convert("RGB").save(args.preview / ("%d-%s (Q-Link frames).png" % (num + 1, name)))


def build_page(name):
    begin(name)
    if name == "PLAY":
        the_horn()
    groups, boxes = [], []
    for caption, (fx0, fy0, fx1, fy1), col in G.columns(name):
        for i, q in col:
            cell(i, q)
        groups.append([i for i, _ in col])
        boxes.append(rect(fx0 + 3, G.ROW0 - 3, fx1 - fx0 - 6, G.PITCH * (len(col) - 1) + G.CELL_H + 6))
    finish(name, groups, boxes)


for name in G.PAGES:
    build_page(name)
art.tile_art().save(args.params.parent / "tile_art.png")

# The 16 knobs in the MPC's Program mode: PLAY's three columns as they stand, then tone holes, tongue, players and volume.
PROGRAM_MODE = [[panel.params[i][0] for i in ids] for _, ids in panel.pages["PLAY"]] + [["bright", "tongue", "players", "volume"]]

# ---- checks ---------------------------------------------------------------------------------------------------
for a in range(len(touch)):
    for b in range(a + 1, len(touch)):
        ta, na, ax, ay, aw, ah = touch[a]
        tb, nb, bx, by, bw, bh = touch[b]
        if ta == tb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            sys.exit("touch areas overlap on page %d: %s / %s" % (ta + 1, na, nb))
placed = {n for _, n, *_ in touch}
assert "horn pad" in placed
missing = [p[1] for p in panel.params[:panel.SOUND] if p[1] not in placed]
assert not missing, "not on any page: %s" % missing
assert len(tabs) == len(panel.TABS)

total = 0
for name, im in assets.items():
    im.save(args.out / name, optimize=True)
    if not name.startswith("page_"):
        total += im.width * im.height * 4
        print("  %-16s %4d x %-6d %5.2f MB" % (name, im.width, im.height, im.width * im.height * 4 / 1e6))
print("skin: %d images, film strips and pictures unpack to %.1f MB (pages %.1f MB)" %
      (len(assets), total / 1e6, len(tabs) * G.W * G.H * 4 / 1e6))

strings = [obj(("key", handle(p["index"])), ("value", p["choices"]))
           for p in P if p["choices"] and p["index"] < len(panel.params) and panel.params[p["index"]][6] == "choice"]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(
    ("version", 1),
    ("componentDefinitions", obj(
        ("version", 2),
        ("importFiles", []),
        ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs.items()]),
    )),
    ("replacementStrings", strings),
    ("info", info),
    ("tabs", tabs),
)
q = obj(
    ("version", 4),
    ("info", info),
    ("Screen Mode Q-Links", obj(("version", 4), ("map", links))),
    ("Program Mode Q-Links", qmap([[ID[k] for k in col] for col in PROGRAM_MODE])),
)
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (args.out / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf-8")
