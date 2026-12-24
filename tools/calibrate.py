"""Tunes and levels the pad: plays the bare model (tests/cal.cpp) at 9 x 3 spots and five octaves, measures pitch and loudness, and writes what
is left over into src/sx_cal.h. Run it after any change to src/sx_tube.h or to shapeTube() in src/sx_engine.h.

    python tools/calibrate.py [--fresh]
"""
import math, pathlib, re, subprocess, sys
root = pathlib.Path(__file__).resolve().parents[1]
P, R, N = 9, 3, 11
TARGET = -15.0
head = (root / "src/sx_cal.h").read_text()


def table(name):
    m = re.search(name + r"\[kCalR\]\[kCalP\]\[kCalN\] = \{(.*?)\};", head, re.S)
    v = [float(x.rstrip("f")) for x in re.findall(r"-?\d+\.?\d*f?", m[1])]
    return v if len(v) == P * R * N and "--fresh" not in sys.argv else [0.0] * (P * R * N)


def write(off, lev):
    text = head
    for name, t in (("calOffset", off), ("calLevel", lev)):
        rows = ",\n".join("  {" + ", ".join("{" + ", ".join("%.3ff" % t[(r * P + p) * N + o] for o in range(N)) + "}" for p in range(P)) + "}" for r in range(R))
        text = re.sub(name + r"\[kCalR\]\[kCalP\]\[kCalN\] = \{.*?\};", lambda _: name + "[kCalR][kCalP][kCalN] = {\n" + rows + "};", text, flags=re.S)
    (root / "src/sx_cal.h").write_text(text)


def play():
    subprocess.run([sys.executable, root / "tools/build_cal.py"], check=True, stdout=subprocess.DEVNULL)
    out = subprocess.run([root / "build/cal.exe", "44100", "0.7", "2"], check=True, capture_output=True, text=True).stdout
    return [[float(x) for x in l.split()] for l in out.splitlines()]


off, lev = table("calOffset"), table("calLevel")
write(off, lev)
for turn in range(6):
    worst = 0
    for r, p, o, note, want, got, level, h1, on, peak in play():
        if r % 2:
            continue
        r /= 2
        i = int((r * P + p) * N + o)
        if got > 0:
            c = 1200 * math.log2(want / got)
            worst = max(worst, abs(c))
            if abs(c) < 90:
                off[i] = max(-6, min(6, off[i] + 0.8 * (got - want)))
        lev[i] = max(-9, min(9, lev[i] + 0.9 * (TARGET - level)))
    write(off, lev)
    print("turn %d: worst %.1f cents" % (turn + 1, worst))
