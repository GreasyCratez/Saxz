"""Saxz factory programs: the source of truth. Writes src/sx_bank.h.

    python tools/bank.py            write the header (uses tools/bank_levels.json when it is there)
    python tools/bank.py --level    read build/levels*.txt (written by the probe) and store a Volume for every program
                                    so they all play at about the same loudness, then write the header

A program is a name plus the parameters that differ from the defaults (ids from tools/panel.py; a choice may be given
by its name). Names are moods and places, never brands or artists.
"""
import json, sys, pathlib
import panel

root = pathlib.Path(__file__).resolve().parents[1]
TARGET_DB = -17.0       # the loudest fifth of a second of the probe's chord
PEAK_MAX = 0.75         # ... but never a peak above this: the output stage starts to round off there
FLOOR_DB = -23.0        # ... unless that makes a program quieter than this: then its first milliseconds are rounded off a little


def prog(name, **kw):
    v = {}
    for k, x in kw.items():
        assert k in panel.ID, (name, k)
        p = panel.params[panel.ID[k]]
        if isinstance(x, str):
            assert p[6] == "choice" and x in p[7], (name, k, x)
            x = p[7].index(x)
        v[k] = x
    return name, v


C = dict(pipe=0, reed=0)                        # the four corners. The defaults are the flared single one: a sax
D = dict(pipe=0, reed=100)
O = dict(pipe=100, reed=100)
SOLO = dict(voices="Legato")

PROGRAMS = [
    # ---- flared, single reed: the saxes, from small to large ----
    prog("Last Train Tenor"),                                                                   # the defaults
    prog("Corner Booth", subtone=62, wind=44, breath=52, lip=-26, vib=34, vrate=4.6, size=46, tongue=22, atk=30, scoop=-18, rmix=26, leak=26, **SOLO),
    prog("Bright Alto", size=18, lip=22, strength=36, bright=62, breath=78, vib=26, edge=52, shine=66, rmix=18),
    prog("Straight Soprano", size=2, pipe=92, bright=58, breath=68, vib=30, vrate=5.6, wind=12, rmix=34, rsize=58, **SOLO),
    prog("Baritone Basement", size=66, trans=-12, bright=46, breath=78, buzz=22, edge=48, keynoise=34, tongue=62, vib=8, rmix=12, squeeze=26),
    prog("Bass Horn Footsteps", size=90, trans=-24, breath=74, keynoise=48, pop=30, vib=0, tongue=70, buzz=16, rmix=10, squeeze=34, spread=0, voices="Solo"),
    prog("Honk and Holler", growl=48, breath=88, buzz=38, lip=18, shine=80, scoop=-46, fall=-40, rel=240, tongue=72, drive=14, squeeze=30, rmix=14, **SOLO),
    prog("Rooftop at Dusk", breath=64, vib=44, vdelay=420, scoop=-34, glide=70, bright=56, emix=30, etime="1/4 D", efb=34, rmix=42, rsize=68, **SOLO),
    prog("Big City Ballad", breath=66, vib=52, vrate=5.0, vdelay=260, swell=26, lip=8, wind=26, rmix=40, rsize=66, air=48, cmix=16, **SOLO),
    prog("Tight Funk Stab", breath=84, dec=150, sus=30, rel=50, tongue=84, vib=0, edge=54, bright=62, squeeze=44, drive=10, rmix=7),
    # ---- straight, single reed: the clarinets ----
    prog("Black Wood", **C, size=22, vib=6, breath=64, bright=48, wind=10, tongue=36, rmix=24),
    prog("Lowest Register", **C, trans=-12, size=44, bright=36, breath=52, subtone=26, wind=20, vib=4, keynoise=26, rmix=26, rsize=52),
    prog("Bass Clarinet Bed", **C, trans=-24, size=74, bright=44, breath=66, edge=44, keynoise=34, vib=0, tongue=48, rmix=16, spread=4),
    prog("Wedding Glissando", **C, size=14, lip=20, breath=82, bright=62, vib=46, vrate=6.2, scoop=-72, glide=160, growl=10, rmix=20, **SOLO),
    prog("Snow on the Steps", **C, size=10, breath=36, atk=90, rel=400, tongue=10, wind=34, vib=10, rmix=48, rsize=74, air=58),
    # ---- flared, double reed: oboe and bassoon ----
    prog("Reed in the Reeds", **O, size=10, vib=38, vrate=5.4, breath=62, wind=8, rmix=30, rsize=56, **SOLO),
    prog("Shepherd Far Off", **O, size=30, breath=54, vib=30, bright=40, atk=40, rmix=46, rsize=74, air=40, emix=18, etime="1/2", **SOLO),
    prog("Old Bassoon Steps", **O, size=62, trans=-12, vib=8, breath=66, bright=42, tongue=62, dec=220, sus=62, rmix=18, keynoise=26),
    prog("Deep Grumble", **O, size=92, trans=-24, vib=0, breath=74, buzz=20, tongue=66, dec=260, sus=55, rmix=14, spread=0, voices="Solo"),
    prog("Snake Market", **O, size=6, breath=88, buzz=54, lip=34, edge=74, vib=40, vrate=6.4, vstyle="Throat", scoop=-30, glide=60, bright=72, rmix=20, **SOLO),
    # ---- straight, double reed: the duduk ----
    prog("Apricot Wood", **D, size=40, breath=56, vib=46, vrate=4.8, vdelay=380, wind=26, bright=36, atk=55, scoop=-16, rmix=38, rsize=66, **SOLO),
    prog("Two at the Fire", **D, size=48, players="Two", apart=30, detune=7, breath=54, wind=24, bright=34, atk=80, vib=30, rmix=40, rsize=68),
    prog("Low Prayer", **D, size=72, trans=-12, breath=48, atk=260, rel=900, wind=34, swell=34, vib=22, bright=30, rmix=54, rsize=84, air=36),
    # ---- anywhere between ----
    prog("Middle of the Pad", pipe=50, reed=50, breath=68, rmix=24),
    prog("Half a Clarinet", pipe=46, size=26, breath=70, vib=18, bright=54, rmix=22),
    prog("Metal Oboe", pipe=78, reed=62, edge=70, bright=72, size=16, vib=26, breath=74, rmix=24),
    prog("Hit It Harder", pipe=40, bytouch=92, dyn=76, shine=74, breath=74, rmix=18),
    prog("Low Wood High Brass", pipe=50, bykey=88, spread=40, breath=70, rmix=22),
    prog("Wheel Bends the Pipe", pipe=4, wheel="Pipe", breath=70, vib=20, rmix=22),
    prog("Restless Spot", pipe=50, reed=50, wander=82, wrate=0.4, atk=120, rel=700, breath=62, rmix=44, rsize=72),
    prog("Crooked Whistle", pipe=30, reed=24, crook=74, size=8, breath=72, lip=26, vib=24, rmix=28),
    # ---- more than one player ----
    prog("Horn Section", players="Four", apart=62, detune=11, breath=80, tongue=66, vib=14, shine=66, squeeze=28, rmix=20, spread=6),
    prog("Section Fall Off", players="Three", apart=52, detune=10, breath=84, fall=-74, rel=520, scoop=-24, tongue=74, vib=10, squeeze=30, rmix=18),
    prog("Woodwind Cushion", pipe=26, reed=30, players="Three", apart=80, detune=9, atk=340, rel=1100, breath=48, tongue=0, vib=14, wind=22, rmix=48, rsize=76, cmix=20),
    prog("Swell and Hold", players="Four", apart=70, detune=12, atk=600, rel=800, swell=60, sus=60, breath=60, shine=78, tongue=0, rmix=38, rsize=70),
    # ---- the tongue, the keys and the breath by themselves ----
    prog("Slap and Pads", breath=0, slap=88, pop=60, keynoise=52, size=52, trans=-12, vtongue=76, pbreath=0, rmix=10, squeeze=20, bell=62),
    prog("Slap Bass Horn", slap=64, size=80, trans=-24, breath=66, dec=170, sus=24, rel=60, keynoise=40, squeeze=42, rmix=6, spread=0, voices="Solo"),
    prog("Only Air", breath=30, wind=96, airtone=62, subtone=70, leak=80, keynoise=44, atk=60, rel=260, rmix=36, rsize=60),
    prog("Rolling R", roll=82, breath=82, tongue=60, size=22, vib=0, bright=60, rmix=20),
    prog("Split Tone", over=66, breath=86, crook=40, edge=60, buzz=30, growl=26, gpitch="4th Low", size=34, squeeze=36, rmix=20, **SOLO),
    # ---- pedals and amps ----
    prog("Neon Wah Horn", wah="Touch Up", wfreq=26, wdepth=70, wreso=56, drive=26, amp="Combo", squeeze=38, breath=80, vib=8, rmix=10),
    prog("Fuzz in the Bell", gritmid=66, gritlo=26, grithi=28, drive=52, amp="Small Combo", growl=20, breath=80, squeeze=46, rmix=8, **SOLO),
    prog("Dub Reeds", emix=58, etime="1/8 D", efb=62, etone=30, dec=180, sus=36, tongue=66, hitone=-3, players="Two", detune=8, rmix=26, vib=0),
    prog("Purple Phase", pipe=70, reed=20, pmix=88, prate=0.24, pdepth=76, pfb=46, atk=70, rel=500, breath=64, rmix=30),
    prog("Mouth on Mouth", talk=78, vowel=8, vtouch=80, drive=16, squeeze=34, breath=78, vib=10, rmix=14),
    prog("Shimmer Street", cmix=62, ctype="Ensemble", breath=72, vib=26, vdelay=220, emix=24, etime="1/4", rmix=38, rsize=64, air=60, bright=60, **SOLO),
    # ---- old tape and old records ----
    prog("Dusty Loop", lofi=64, dust=48, hiss=26, wow=48, hcut=4200, bits=32, srate=28, breath=66, wind=26, rmix=20, players="Two", detune=8),
    prog("Radio Orchestra", amp="Pocket Radio", drive=26, lofi=44, hum=22, hiss=32, dust=28, mono=100, players="Three", apart=46, pipe=62, vib=34, rmix=16),
    prog("Melted Matinee", lofi=78, wow=74, warp=58, flutter=38, drops=36, hcut=3800, pipe=80, subtone=34, atk=50, rel=700, rmix=42, rsize=70),
    prog("Sampled Stab", lofi=62, bits=48, srate=54, alias=60, wow=4, flutter=2, warp=0, dust=4, hiss=4, hcut=8200, dec=240, sus=20, tongue=76, players="Four", apart=36, squeeze=42, rmix=8, vib=0),
]


def main():
    levels_file = root / "tools/bank_levels.json"
    levels = json.loads(levels_file.read_text()) if levels_file.exists() else {}
    if "--level" in sys.argv:
        import math
        for line in "\n".join(f.read_text() for f in (root / "build").glob("levels*.txt")).splitlines():
            parts = line.split("\t")
            if len(parts) < 4 or parts[0] != "LEVEL":
                continue
            name, rms, peak = parts[1], float(parts[2]), float(parts[3])
            now = levels.get(name, panel.params[0][2])
            step = min(TARGET_DB - rms, 20 * math.log10(PEAK_MAX / max(peak, 1e-6)))
            step = max(step, FLOOR_DB - rms)
            levels[name] = round(max(-30.0, min(3.0, now + step)), 1)
        levels_file.write_text(json.dumps(levels, indent=1) + "\n")
    names = [n for n, _ in PROGRAMS]
    assert len(set(names)) == len(names)
    out = ["// Written by tools/bank.py: do not edit.", "#pragma once", '#include "sx_params.h"', "namespace sx {",
           "struct BankValue { int id; float value; };", "struct BankProgram { const char* name; int count; BankValue values[48]; };",
           "static const BankProgram factoryBank[] = {"]
    for name, v in PROGRAMS:
        v = dict(v)
        if name in levels:
            v["volume"] = levels[name]
        for k, x in v.items():
            _, _, _, lo, hi, _, _, _, _ = panel.params[panel.ID[k]]
            assert lo <= x <= hi, (name, k, x)
        assert len(v) <= 48 and len(name) <= 24, name
        items = ", ".join("{k%s, %gf}" % (k, x) if isinstance(x, float) and x != int(x) else "{k%s, %d}" % (k, x)
                          for k, x in v.items())
        out.append('    {"%s", %d, {%s}},' % (name, len(v), items))
    out += ["};", "}"]
    (root / "src/sx_bank.h").write_text("\n".join(out) + "\n")
    print("bank: %d programs%s" % (len(PROGRAMS), "" if levels else " (not levelled yet)"))


if __name__ == "__main__":
    main()
