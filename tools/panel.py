"""One ordered contract for Saxz: the parameter list (order and ids are permanent once released), the page and Q-Link
column of each parameter, and src/sx_params.h for the engine. tools/make_skin.py imports it to draw the skin.

    python tools/panel.py        writes src/sx_params.h and refreshes plugin.json
"""
import json, pathlib

VERSION = "0.1.0"
UID = "Saxz"
DESCRIPTION = ("Saxophone, clarinet, oboe and duduk from one pipe. Every note is a modelled reed on a modelled pipe, and a pad turns the pipe from "
               "straight to flared and the reed from single to double, so the four corners are four families of woodwind and everything between "
               "is an instrument nobody has built. Soprano to bass sizes, lip, subtone, growl, flutter, slap tongue, scoops and falls, overblowing, "
               "one to four players, solo, legato or chords, MPE (press is breath, slide is lip), amps, wah, phaser, chorus, tape and record lo-fi, "
               "echo and room.")
root = pathlib.Path(__file__).resolve().parents[1]

AMPS = ["Direct", "Combo", "Small Combo", "Bass Cab", "Pocket Radio"]
WAHS = ["Off", "Touch Up", "Touch Down", "Sweep", "Wheel"]
TREMS = ["Amp", "Pan", "Each Note", "Harmonic"]
CHORUSES = ["Quad", "Ensemble", "Tri", "Swarm", "Vibrato"]
SYNC = ["Free", "1 Bar", "1/2", "1/4", "1/8 D", "1/8", "1/8 T", "1/16"]
ETIMES = ["1/16", "1/8 T", "1/8", "1/8 D", "1/4", "1/4 D", "1/2", "Slap", "Tape"]
WHEELS = ["Vibrato", "Growl", "Breath", "Pipe", "Reed", "Wah", "Tremolo", "Off"]
ON = ["Off", "On"]

pages = {}      # page -> list of columns, each (caption, [parameter indices])
params = []     # (id, name, default, lo, hi, unit, kind, choices, decimals)
slots = []


def page(label):
    global cols
    cols = pages.setdefault(label, [])


def col(caption):
    global slots
    slots = []
    cols.append((caption, slots))


def add(id, name, val, lo=0, hi=100, unit="%", kind="float", choices=None, dec=0):
    slots.append(len(params))
    params.append((id, name, val, lo, hi, unit, kind, choices, dec))


def again(*ids):
    """parameters shown in a second place"""
    for id in ids:
        slots.append(("ref", id))


def both(id, name, val=0):
    add(id, name, val, -100, 100, "")


def choice(id, name, opts, index=0):
    add(id, name, index, 0, len(opts) - 1, "", "choice", opts)


def whole(id, name, val, lo, hi, unit=""):
    add(id, name, val, lo, hi, unit, "int")


# Parameter 0 is the master volume: the MPC nudges parameter 0 on every load. It is drawn on SPACE (OUT).
add("volume", "Volume", -5.7, -40, 6, "dB", dec=1)

page("PLAY")
col("HORN")
add("pipe", "Pipe", 100)                             # 0 = straight pipe (clarinet), 100 = flared (sax, oboe). The pad, left to right
add("reed", "Reed", 0)                               # 0 = single reed on a mouthpiece, 100 = double reed. The pad, up and down
add("size", "Size", 28)                              # soprano to bass: the body's voice, not the pitch
both("lip", "Lip")                                   # loose and dark to tight and bright
col("BREATH")
add("breath", "Breath", 70)
add("wind", "Air", 18)                                # the noise in the breath
add("vib", "Vibrato", 22)
add("growl", "Growl", 0)                             # humming into the horn
col("FINISH")
again("drive", "cmix", "emix", "rmix")

page("REED")
col("REED")
add("strength", "Strength", 45)                      # soft reed: buzzy and quick; hard reed: round, wants more air
add("opening", "Opening", 50)                        # how much air the slit lets through
add("edge", "Edge", 35)                              # how freely the reed rings by itself
add("buzz", "Buzz", 0)                               # the tip slaps shut
col("LIP")
again("lip")
add("subtone", "Subtone", 0)                         # dropped jaw: dark, soft, airy
add("over", "Overblow", 0)                           # more breath than the pipe can take: it jumps, splits and squeals
add("shine", "Blow Bright", 55)                      # how much harder blowing brightens
col("AIR")
again("wind")
add("airtone", "Air Tone", 50)
add("spit", "Spit", 0)                               # water in the horn
add("leak", "Leak", 10)                              # air before and after the note
col("MOVING")
both("bytouch", "By Touch")                          # + : hard notes lean to the flared pipe
both("bykey", "By Key")                              # + : high keys lean to the flared pipe
add("wander", "Wander", 0)                           # the spot on the pad strolls about
add("wrate", "Wander Rate", 0.25, 0.02, 4, "Hz", "log", dec=2)

page("HORN")
col("PIPE")
add("ring", "Bore Ring", 60)                         # how little the walls eat
add("bright", "Tone Holes", 50)                      # small holes: dark; big holes: bright
add("crook", "Crooked", 0)                            # a badly made pipe: its registers disagree
add("taper", "Taper Track", 40)                      # high notes sit nearer the straight pipe, as on a real cone
col("BELL")
add("body", "Body", 55)                              # the horn's own voice
both("shift", "Body Shift")
add("bell", "Bell", 50)                              # small and closed to wide and open
add("mic", "Mic", 65)                                # inside the mouthpiece to out in front
col("KEYWORK")
add("keynoise", "Key Clack", 18)
add("pop", "Pad Pop", 12)                            # the pads closing make the pipe speak by itself
add("sizekey", "Size By Key", 35)                    # low keys use a bigger horn

page("PLAYER")
col("ATTACK")
add("atk", "Attack", 14, 1, 2000, "ms", "log")
add("tongue", "Tongue", 45)
add("slap", "Slap", 0)                               # slap tonguing. With Breath at 0: only the slap
both("scoop", "Scoop")                               # - from below, + from above
col("SHAPE")
add("dec", "Decay", 400, 5, 6000, "ms", "log")
add("sus", "Hold", 82)
add("rel", "Release", 90, 5, 4000, "ms", "log")
both("fall", "Fall")                                 # - the note falls off at the end, + it flicks up
col("VIBRATO")
add("vrate", "Vibrato Rate", 5.2, 0.5, 9, "Hz", dec=1)
add("vdelay", "Vibrato Wait", 320, 0, 2000, "ms")
choice("vstyle", "Vibrato By", ["Jaw", "Air", "Throat"], 0)
add("roll", "Tongue Roll", 0)                       # rolled r
col("GROWL")
again("growl")
choice("gpitch", "Growl Note", ["Low Hum", "Octave Low", "4th Low", "Off Key", "5th Up"], 0)
add("human", "Human", 30)
both("swell", "Swell")                               # held notes grow or fade

page("KEYS")
col("TOUCH")
both("curve", "Touch Curve")                         # - soft hands, + heavy hands
add("dyn", "Dynamics", 60)
add("vtongue", "Touch Tongue", 50)
add("glide", "Glide", 0, 0, 1000, "ms")
col("PLAYERS")
choice("voices", "Voices", ["Solo", "Legato", "Poly"], 2)
choice("players", "Players", ["One", "Two", "Three", "Four"], 0)
add("detune", "Detune", 9, 0, 50, "ct", dec=1)
add("apart", "Apart", 40)                            # in time, in taste and from left to right
col("TUNING")
whole("trans", "Transpose", 0, -24, 24, "st")
add("tune", "Fine Tune", 0, -100, 100, "ct")
whole("bend", "Bend", 2, 0, 24, "st")
add("spread", "Key Spread", 15)
col("CONTROL")
add("pbreath", "Press Breath", 60)                   # aftertouch, or each finger's own pressure with MPE
add("slip", "Slide Lip", 70)                         # each finger's slide with MPE
choice("wheel", "Mod Wheel", WHEELS, 0)

page("AMP")
col("AMP")
choice("amp", "Amp", AMPS, 0)
add("drive", "Drive", 0)
add("bass", "Bass", 0, -12, 12, "dB", dec=1)
add("hitone", "High", 0, -12, 12, "dB", dec=1)
col("GRIT")
add("gritlo", "Grit Low", 0)
add("gritmid", "Grit Mid", 0)
add("grithi", "Grit High", 0)
add("squeeze", "Squeeze", 12)
col("WAH")
choice("wah", "Wah", WAHS, 0)
add("wfreq", "Wah Tone", 35)
add("wdepth", "Wah Depth", 60)
add("wreso", "Wah Peak", 50)
col("TALK")
add("talk", "Talk", 0)                               # a filter shaped like a mouth
add("vowel", "Vowel", 0)                             # A E I O U
both("vtouch", "Talk Touch", 60)                     # your touch moves the mouth
add("vsweep", "Talk Sweep", 0)                       # it moves by itself, at the tremolo's rate

page("MOTION")
col("TREMOLO")
choice("ttype", "Tremolo Type", TREMS, 1)
add("trate", "Tremolo Rate", 4.6, 0.1, 14, "Hz", "log", dec=2)
add("tdepth", "Tremolo", 0)
add("tshape", "Tremolo Shape", 20)
col("CHORUS")
choice("ctype", "Chorus Type", CHORUSES, 0)
add("crate", "Chorus Rate", 0.5, 0.05, 8, "Hz", "log", dec=2)
add("cdepth", "Chorus Depth", 55)
add("cmix", "Chorus", 0)
col("PHASER")
add("prate", "Phaser Rate", 0.35, 0.03, 8, "Hz", "log", dec=2)
add("pdepth", "Phaser Depth", 65)
add("pfb", "Phaser Peak", 35)
add("pmix", "Phaser", 0)
col("CONTROL")
choice("tsync", "Tremolo Sync", SYNC, 0)
choice("psync", "Phaser Sync", SYNC, 0)
choice("order", "Wah Order", ["Wah First", "Amp First"], 0)

page("LO-FI")
col("LO-FI")
add("lofi", "Lo-Fi", 0)
add("lcut", "Low Cut", 90, 20, 800, "Hz", "log")
add("hcut", "High Cut", 5200, 900, 18000, "Hz", "log")
add("mono", "Narrow", 60)
col("TAPE")
add("wow", "Wow", 45)
add("flutter", "Flutter", 30)
add("tape", "Tape Drive", 40)
add("drops", "Dropouts", 20)
col("RECORD")
add("dust", "Dust", 35)
add("hiss", "Hiss", 25)
add("hum", "Hum", 8)
add("warp", "Warp", 20)
col("SAMPLER")
add("bits", "Bit Crush", 25)
add("srate", "Rate Crush", 25)
add("alias", "Alias", 30)
add("pump", "Pump", 0)

page("SPACE")
col("ECHO")
add("emix", "Echo", 0)
choice("etime", "Echo Time", ETIMES, 3)
add("efb", "Echo Repeat", 35, 0, 95)
add("etone", "Echo Tone", 45)
col("ROOM")
add("rmix", "Room", 22)
add("rsize", "Room Size", 45)
add("rdamp", "Room Damp", 45)
add("air", "Room Air", 30)
col("OUT")
again("volume")
add("width", "Width", 100, 0, 200)

# Display parameters, appended after the sound. Not on a Q-Link, not automatable, no text. The engine sets them: where the pad's
# spot really is (touch, keys, wheel and Wander move it), the breath, and the nine pearl keys under the fingers.
BENDS, BLADES, AIRS, PEARLS = 12, 6, 14, 9
page("LIVE")
col("LIVE")
add("npipe", "Pipe Now", 1, 0, 1, "")
add("nreed", "Reed Now", 0, 0, 1, "")
add("nair", "Air Now", 0, 0, 1, "")
for _i in range(PEARLS):
    add("pearl%d" % _i, "Key %d" % (_i + 1), 0, 0, 1, "")

ID = {p[0]: i for i, p in enumerate(params)}
assert len(ID) == len(params), "two parameters share an id"
assert len({p[1] for p in params}) == len(params), "two parameters share a name"
for _cols in pages.values():
    for _, s in _cols:
        s[:] = [ID[x[1]] if isinstance(x, tuple) else x for x in s]
SOUND = ID["npipe"]
TABS = [("PLAY", 0, 0), ("REED", 1, 0), ("HORN", 1, 1), ("PLAYER", 2, 0), ("KEYS", 2, 1), ("AMP", 3, 0), ("MOTION", 4, 0),
        ("LO-FI", 5, 0), ("SPACE", 5, 1)]


def rocker(i):
    """two choices = a rocker switch"""
    return params[i][6] == "choice" and len(params[i][7]) == 2


def generate():
    p = {"name": "Saxz", "manufacturer": "GreasyCratez", "author": "GreasyCratez", "version": VERSION, "sdk-version": "1.2", "format": "vst2",
         "kind": "instrument", "uid": UID, "numInputs": 0, "numOutputs": 2, "category": "Synth", "supportsMPE": True,
         "file32": "VST/saxz-arm32.so", "file64": "VST/saxz-arm64.so", "description": DESCRIPTION,
         "url": "https://greasy.wtf/cratez", "license": "MIT"}
    (root / "plugin.json").write_text(json.dumps(p, indent=2) + "\n")
    src = ["// Written by tools/panel.py: do not edit. The order and the ids are permanent.", "#pragma once",
           '#include "mpc_plugin.h"', "namespace sx {", "enum Param { " + ", ".join("k" + a[0] for a in params) + ", Count };",
           "constexpr int kSound = k%s, kBends = %d, kBlades = %d, kAirs = %d, kPearls = %d;" % (params[SOUND][0], BENDS, BLADES, AIRS, PEARLS),
           "inline mpc::Param descriptor(int i) {", "    switch (i) {"]
    for i, (id, name, v, lo, hi, u, k, c, dec) in enumerate(params):
        a = '%s,%s,%s,""' % (lo, hi, v)              # the unit is part of the value's text, so no host shows it twice
        if k in ("float", "log"):
            a += ",%d" % dec
        if k == "choice":
            a = "{" + ",".join(json.dumps(t) for t in c) + "}," + str(v)
        src.append('    case %d: return mpc::%sParam("%s","%s",%s);' % (i, k, id, name, a))
    (root / "src/sx_params.h").write_text("\n".join(src + ["    default: return {};", "    }", "}",
        "constexpr const char* unitOf[] = {" + ",".join('"%s"' % p[5] for p in params) + "};", "}"]) + "\n")
    print("panel: %d parameters (%d sound), %d pages" % (len(params), SOUND, len(TABS)))


if __name__ == "__main__":
    generate()
