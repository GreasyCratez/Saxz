"""Tunes and levels the pad: tests/cal.cpp plays the bare model at 9 x 3 spots and five octaves, at three strengths of breath, and corrects its
tables; this writes them into src/sx_cal.h. Run it after any change to src/sx_tube.h or to shapeTube() in src/sx_engine.h.

    python tools/calibrate.py [turns]      (0: only measure)
"""
import os, pathlib, re, subprocess, sys
root = pathlib.Path(__file__).resolve().parents[1]
R, P, N = 3, 9, 11
turns = sys.argv[1] if len(sys.argv) > 1 else "5"
subprocess.run([sys.executable, root / "tools/build_cal.py"], check=True, stdout=subprocess.DEVNULL)
out = subprocess.run([root / "build" / ("cal.exe" if os.name == "nt" else "cal"), turns], check=True, stdout=subprocess.PIPE, text=True).stdout
if turns != "0":
    text = (root / "src/sx_cal.h").read_text()
    for line in out.splitlines():
        name, *v = line.split()
        assert len(v) == R * P * N, name
        rows = ",\n".join("  {" + ", ".join("{" + ", ".join(x + "f" for x in v[(r * P + p) * N:(r * P + p + 1) * N]) + "}" for p in range(P)) + "}" for r in range(R))
        text, n = re.subn(name + r"\[kCalR\]\[kCalP\]\[kCalN\] = \{.*?\};", lambda _: name + "[kCalR][kCalP][kCalN] = {\n" + rows + "};", text, flags=re.S)
        assert n == 1, name
    (root / "src/sx_cal.h").write_text(text)
