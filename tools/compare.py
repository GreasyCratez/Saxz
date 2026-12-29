"""Measures real saxophone recordings and Saxz with the same ruler.

    python tools/compare.py [<folder of MTG.SoloSax>]      (CC BY 4.0, Music Technology Group; default: downloads/mtg-solosax in the SDK)

Alto and tenor, soft (p) and loud (f), every recorded note: harmonics 1..24 against their sum (dB), breath noise between the harmonics
per band, rise time, spectral centroid in harmonics. Needs build/play.exe (tools/build_play.py) and ffmpeg.
"""
import os, pathlib, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.fft import next_fast_len
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt, hilbert as _hilbert

root = pathlib.Path(__file__).resolve().parents[1]
REC = root.parents[1] / "downloads/mtg-solosax"
SR, H = 48000, 24
BANDS = [(300, 1000), (1000, 2500), (2500, 5000), (5000, 9000), (9000, 15000)]
VEL = {"p": 60, "f": 115}
SIZE = {"alt": 30, "ten": 50}
DRY = {"pipe": 100, "reed": 0, "vib": 0, "human": 0, "rmix": 0, "emix": 0, "cmix": 0, "squeeze": 0, "volume": -12, "spread": 0}


def notes(rec):
    """(sax, dynamic, midi note, file) for round robin 1."""
    for sax in ("alt", "ten"):
        for dyn in ("p", "f"):
            text = (rec / "MTG Solo Saxophones/Data" / ("%s_%s_rr1.txt" % (sax, dyn))).read_text()
            for key, sample in re.findall(r"key=(\d+)\s+sample=(\S+?)\.\$EXT", text):
                yield sax, dyn, int(key), rec / "MTG Solo Saxophones/Samples" / (sample + ".flac")


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def render(note, vel, settings):
    fd, raw = tempfile.mkstemp(".raw", dir=root / "build")
    os.close(fd)
    script = "".join("set %s %g\n" % kv for kv in settings.items()) + "run .2\nmark\non %d %d\nrun 2.8\noff %d\nrun .2\n" % (note, vel, note)
    r = subprocess.run([str(root / ("build/play.exe" if os.name == "nt" else "build/play")), raw], input=script, text=True, check=True, stderr=subprocess.PIPE)
    x = np.fromfile(raw, np.float32).reshape(-1, 2)
    os.remove(raw)
    return x[int(r.stderr.split()[0]):].mean(1).astype(float)


def mean(x, k):
    return uniform_filter1d(x, max(1, k), mode="constant")


def hilbert(x):
    return _hilbert(x, next_fast_len(len(x)))[:len(x)]


def band(x, lo, hi):
    return sosfiltfilt(butter(3, [lo, min(hi, .49 * SR)], "band", fs=SR, output="sos"), x)


def pitch(s, guess):
    ac = np.fft.irfft(np.abs(np.fft.rfft(s - s.mean(), 1 << 18)) ** 2)
    lo, hi = int(SR / guess / 1.05), int(SR / guess * 1.05) + 2
    k = lo + int(np.argmax(ac[lo:hi]))
    a, b, c = ac[k - 1:k + 2]
    return SR / (k + (.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0))


def measure(x, note):
    env = np.sqrt(np.maximum(0, mean(x ** 2, int(.01 * SR))))
    on = np.argmax(env > .03 * env.max())
    x = x[max(0, on - int(.02 * SR)):]
    live = np.nonzero(env[on:] > .25 * np.median(env[on:on + SR]))[0]
    end = min(int(2.4 * SR), int(live[-1]) - int(.15 * SR))
    start = min(int(.35 * SR), end // 3)
    s = x[start:end]
    f = pitch(s, 440 * 2 ** ((note - 69) / 12))
    # follow the pitch, then unwarp, so that a wavering note does not count as noise
    ph = np.maximum.accumulate(np.unwrap(np.angle(hilbert(band(s, .7 * f, 1.35 * f)))) / 2 / np.pi)
    N, cyc = 128, 16
    y = np.interp(np.arange(ph[0], ph[-1], 1 / N), ph, s)
    L = cyc * N
    P = np.mean([np.abs(np.fft.rfft(y[i:i + L] * np.hanning(L))) ** 2 for i in range(0, len(y) - L, L // 2)], 0)
    har = np.array([P[cyc * m - 1:cyc * m + 2].sum() for m in range(1, H + 1)])
    har[[m for m in range(H) if (m + 1) * f > 15000]] = 0
    total = har.sum()
    out = {"f": f, "har": 10 * np.log10(har / total + 1e-12)}
    out["centroid"] = float((har * np.arange(1, H + 1)).sum() / total)
    noise = []
    for lo, hi in BANDS:
        e = c = 0
        for m in range(0, int(len(P) / cyc) - 1):
            for b in range(cyc * m + 4, cyc * m + 13):
                if lo <= b / cyc * f < hi:
                    e += P[b]; c += 1
        noise.append(10 * np.log10(e / c * (hi - lo) / (f / cyc) / total) if c else np.nan)
    out["noise"] = np.array(noise)
    a = mean(np.sqrt(np.maximum(0, mean(x[:int(.8 * SR)] ** 2, int(2 * SR / f)))), 8)
    top = np.median(a[int(.35 * SR):int(.7 * SR)])
    out["rise"] = 1000 * (np.argmax(a > .8 * top) - np.argmax(a > .1 * top)) / SR
    return out


def error(a, b):
    """Mean harmonic difference in dB, over the harmonics either one is heard to have."""
    heard = (np.maximum(a, b) > -40)
    return float(np.abs(np.maximum(a, -48) - np.maximum(b, -48))[heard].mean())


def recordings(rec=REC):
    with ThreadPoolExecutor(8) as pool:
        all_ = list(notes(rec))
        return all_, list(pool.map(lambda q: measure(load(q[3]), q[2]), all_))


def renders(all_, extra=None):
    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(lambda q: measure(render(q[2], VEL[q[1]], {**DRY, "size": SIZE[q[0]], **(extra or {})}), q[2]), all_))


def report(all_, real, ours):
    for sax in ("alt", "ten"):
        for dyn in ("p", "f"):
            ix = [i for i, q in enumerate(all_) if q[0] == sax and q[1] == dyn]
            med = lambda m, k: np.median([m[i][k] for i in ix], 0)
            print("%s %s  (%d notes): harmonics off by %.1f dB" % (sax, dyn, len(ix), np.mean([error(real[i]["har"], ours[i]["har"]) for i in ix])))
            for name, m in (("real", real), ("Saxz", ours)):
                print("   %s  centroid %4.1f  rise %3.0f ms  noise %s" % (name, med(m, "centroid"), med(m, "rise"), " ".join("%4.0f" % v for v in med(m, "noise"))))
                for lo, hi in ((0, 57), (57, 67), (67, 99)):
                    j = [i for i in ix if lo <= all_[i][2] < hi]
                    print("      notes %2d..%2d  h1..12 %s" % (all_[j[0]][2], all_[j[-1]][2], " ".join("%3.0f" % max(-60, v) for v in np.median([m[i]["har"] for i in j], 0)[:12])))


if __name__ == "__main__":
    a, real = recordings(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else REC)
    report(a, real, renders(a))
