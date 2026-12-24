"""panel_geom.py - where everything sits on Saxz's nine pages, in final screen pixels (1280 x 628).

The print painter (panel_paint.py), the Blender bakes (render_plates.py, render_horn.py) and the skin (make_skin.py) all
read this one file, so the art, the hardware and the touch areas cannot drift apart. It needs only panel.py.

The bake's camera is orthographic and tilted TILT degrees, so a rectangle on the panel stays a rectangle on the screen
and a point of the panel's top lands exactly where it is written here. Only things that stand up shift upwards, by
height * sin(TILT) * PPU pixels (a knob's cap: about 9 px).

The instrument: a satin brass case with dark ink and hand engraving, like a sax's bell; cheeks and a name board of black
wood with silver rings, like a clarinet; black knobs with mother-of-pearl tops in silver collars; dark glass.
PLAY adds the live block on the left: the horn behind glass, bending as the pad's spot moves, the nine pearl keys under the
fingers, and the pad. Teal always means a straight pipe, gold a flared one; coral means the double reed.
Same route as Contourz and Strataz (handbook references/synth-panel.md).
"""
import math
import os

import panel

W, H = 1280, 628
PPU = 100.0
TILT = 15.0
CT = math.cos(math.radians(TILT))    # a circle on the panel is this much flatter on the screen
PANEL_Z = 0.42                    # top of the panel over the chassis
CHEEK = 36                        # each vinyl cheek, in screen pixels
KNOB = (0.33, 0.37)               # skirt radius and height, in units (1 unit = PPU pixels)
CAP = 0.56                        # the cap's radius, in skirt radii
SWEEP = 270.0                     # a knob's travel in degrees, centred on 12 o'clock

HEADER_Y = 32                     # centre line of the header print
PLATE_BOX = (43, 7, W - 43, 55)    # the name board
JEWEL = (W - 84, HEADER_Y)        # a pearl key on it
COL_TOP, COL_BOT = 64, 620        # a column's printed frame
TAB_H = 26                        # its title tab
ROW0, PITCH, CELL_H = 98, 129, 124
WIN_H = 42                        # a read-out's glass

# ---- the colours every tool shares (RGB) -----------------------------------------------------------------------------
CREAM = (222, 200, 150)           # the case: satin brass
INK = (34, 24, 14)                # print
SOFT = (74, 54, 28)               # notes
RULE = (150, 124, 78)             # small scale marks
TAB = (30, 25, 23)                # a column's title tab
TAB_TEXT = (246, 238, 222)
PLATE = (20, 17, 17)              # the name board: black wood
SILVER = (222, 224, 226)          # its print
SILVER_SOFT = (162, 164, 168)     # small print on it
CORAL, CORAL_INK = (240, 96, 70), (150, 34, 22)         # the focus outline; the bipolar zeros
WARM = (250, 242, 224)            # live text on dark glass
# the pad's four corners, as light: straight single, flared single, straight double, flared double
CORNER = [(104, 204, 206), (246, 196, 84), (232, 142, 104), (246, 92, 74)]


def columns_x(page):
    """(x of the first column, column width, gap)."""
    return (470, 250, 8) if page == "PLAY" else (44, 292, 8)


def cell_rect(page, c, r):
    x0, w, gap = columns_x(page)
    x = x0 + (w + gap) * c
    return (x + 5, ROW0 + PITCH * r, x + w - 5, ROW0 + PITCH * r + CELL_H)


def parts(cell):
    """Where a cell's parts are: knob centre on the panel, the name's left-middle point, the read-out's glass."""
    x0, y0, x1, y1 = cell
    return dict(knob=(x0 + 50, y0 + 66), name=(x0 + 104, y0 + 36), window=(x0 + 100, y0 + 56, x1 - 9, y0 + 56 + WIN_H))


# ---- PLAY's left side: the live block -------------------------------------------------------------------------------
LIVE_FRAME = (44, COL_TOP, 462, COL_BOT)
HORN_GLASS = (56, 98, 450, 318)
HORN_BOX = (58, 100, 390, 216)            # x, y, width, height of the horn's film
MOUTH_BOX = (60, 104, 92, 100)            # the reed's film, on the horn's mouthpiece
AIR_BOX = (58, 143, 62, 100)              # the breath, going in
PEARL_STRIP = (56, 328, 450, 372)         # the nine pearl keys, on their own piece of black wood
PEARL_Y, PEARL_R = 350, 15
PEARL_X = [80, 128, 168, 208, 254, 300, 340, 380, 428]     # octave, three, G sharp, three, low C
PEARL_PATCH = (-19, -22, 38, 44)          # from a pearl's centre: what the two pictures of it cover
PAD_GLASS = (56, 384, 450, 572)           # left to right Pipe, up and down Reed
PAD_XY, PAD_W, PAD_H = (58, 386), 390, 184
PAD_IN = (30, 40)                         # the touch pad starts this far in: its puck stays on the glass, on a wave
LEGEND = (60, 597, 26, ["Across: pipe.  Up: reed."])
MPE_BUTTON = (330, 581, 120, 32)          # the SDK's MPE button (mpe_ui.json)

# ---- rocker switches: a parameter with two choices ------------------------------------------------------------------
ROCKER_SIZE = (54, 76)
ROCKER_TILT = 17.0
ROCKER_PATCH = (-42, -52, 84, 104)        # from the switch's centre: what the two pictures of it cover


def glasses(page):
    return [HORN_GLASS, PAD_GLASS] if page == "PLAY" else []


def rockers(page):
    return [i for _, ids in panel.pages[page] for i in ids if panel.rocker(i)]


# ---- what is on each page -------------------------------------------------------------------------------------------
PAGES = [t[0] for t in panel.TABS]
SUBTITLE = {
    "PLAY": "one pipe, one reed, four families of woodwind",
    "REED": "the cane, the lip and the breath",
    "HORN": "the pipe, the bell and the keys",
    "PLAYER": "tongue, shape, vibrato and growl",
    "KEYS": "touch, players, tuning and control",
    "AMP": "amplifier, grit, wah and talk",
    "MOTION": "tremolo, chorus, phaser and control",
    "LO-FI": "tape, record and sampler",
    "SPACE": "echo, room and output",
}
# Notes: (column, title, paragraphs). They fill the columns a page does not use; panel_paint breaks the lines.
NOTES = {
    "HORN": [(3, "THE SIZES", ["Size is the horn, not the pitch. Bass and Transpose -24 is a bass sax.",
                               "Pop and Clack alone: turn Breath to 0.",
                               "Crooked splits the registers."])],
    "SPACE": [(3, "ON THE KEYS", ["Pressing a held key blows harder. The mod wheel adds vibrato.",
                                  "Voices on Legato: tied notes only move the fingers.",
                                  "Slap needs no breath."])],
}
NOTE_SIZE, NOTE_PITCH, NOTE_GAP = 23, 30, 17

# A cell's printed name drops its column's own word. PREFIX is tried in order; NAMES overrides by parameter id.
PREFIX = ("Wah ", "Grit ", "Tremolo ", "Chorus ", "Phaser ", "Echo ", "Room ", "Talk ", "Vibrato ", "Growl ", "Air ")
NAMES = {"wheel": "MOD WHEEL", "tsync": "TREMOLO SYNC", "psync": "PHASER SYNC", "order": "WAH ORDER", "air": "AIR"}
OWN = {"Tremolo": "AMOUNT", "Chorus": "AMOUNT", "Phaser": "AMOUNT", "Lo-Fi": "AMOUNT", "Echo": "AMOUNT", "Room": "AMOUNT",
       "Amp": "MODEL", "Wah": "MODE", "Talk": "AMOUNT", "Air": "AMOUNT", "Growl": "AMOUNT", "Lip": "GRIP"}      # a column's own amount

def short(i, caption=""):
    pid, name = panel.params[i][:2]
    if pid in NAMES:
        return NAMES[pid]
    if name.upper() == caption and name in OWN:
        return OWN[name]
    for pre in PREFIX:
        if name.startswith(pre) and len(name) > len(pre):
            name = name[len(pre):]
            break
    return name.upper()


def columns(page):
    """[(caption, frame rectangle, [(parameter index, cell rectangle)])] for a page's Q-Link columns."""
    x0, w, gap = columns_x(page)
    out = []
    for c, (caption, ids) in enumerate(panel.pages[page]):
        x = x0 + (w + gap) * c
        out.append((caption, (x, COL_TOP, x + w, COL_BOT), [(i, cell_rect(page, c, r)) for r, i in enumerate(ids)]))
    return out


def cells(page):
    """Every knob cell of a page: (parameter index, cell rectangle, printed name)."""
    return [(i, q, short(i, caption)) for caption, _, col in columns(page) for i, q in col]


def notes(page):
    """(frame rectangle, title, x, first line's centre y, text width, paragraphs) for each block of notes."""
    x0, w, gap = columns_x(page)
    out = []
    for c, title, paragraphs in NOTES.get(page, []):
        assert c >= len(panel.pages[page]), "notes go in a spare column"
        x = x0 + (w + gap) * c
        out.append(((x, COL_TOP, x + w, COL_BOT), title, x + 18, COL_TOP + 62, w - 34, paragraphs))
    return out


SCROLL_Y = 452                      # notes stop above this


def scrolls(page):
    """(centre x, centre y, radius) of the hand engraving: under the notes, and in the empty half of SPACE's OUT column."""
    x0, w, gap = columns_x(page)
    out = [(x0 + (w + gap) * c + w / 2.0, 536, 72) for c, _, _ in NOTES.get(page, [])]
    return out + ([(x0 + (w + gap) * 2 + w / 2.0, ROW0 + 2 * PITCH + 128, 108)] if page == "SPACE" else [])

def plate(page, kind="plate"):
    return "%s_%s.png" % (kind, page.lower().replace("-", ""))


CHASSIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chassis")
