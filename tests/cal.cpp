// Plays the bare players over the pad and prints pitch error and level: tools/calibrate.py turns them into src/sx_cal.h.
#include "../src/sx_engine.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
using namespace sx;
static double period(const std::vector<float>& x, int o, double P0) {       // samples in a cycle, near P0, by how well the wave repeats
    const int N = 8192; auto ac = [&](int l) { double s = 0; for (int i = 0; i < N; i++) s += double(x[o + i]) * x[o + i + l]; return s; };
    int lo = std::max(2, int(P0 * 0.93) - 1), hi = int(P0 * 1.07) + 2, b = lo; double best = -1e30;
    for (int l = lo; l <= hi; l++) { double q = ac(l); if (q > best) { best = q; b = l; } }
    auto fine = [&](int c) { double q0 = ac(c - 1), q1 = ac(c), q2 = ac(c + 1), d = q0 - 2 * q1 + q2; return c + (d < 0 ? 0.5 * (q0 - q2) / d : 0.0); };
    double T = clampf(float(fine(b)), float(b - 1), float(b + 1));
    for (int m = 2; T * m < 7000 && m <= 32; m *= 2) { int c = int(T * m + 0.5); double top = -1e30; int k = c; for (int j = c - 2; j <= c + 2; j++) { double q = ac(j); if (q > top) { top = q; k = j; } } T = fine(k) / m; }
    return T;
}
int main(int argc, char** argv) {
    const double sr = argc > 1 ? std::atof(argv[1]) : 44100; const float breath = argc > 2 ? float(std::atof(argv[2])) : 0.7f;
    const int steps = argc > 3 ? std::atoi(argv[3]) : 1;                    // finer grid for checking
    auto b = std::make_unique<Band>();
    for (int r = 0; r <= 2 * steps; r++) for (int p = 0; p <= 4 * steps; p++) for (int o = 0; o <= 5 * steps; o++) {
        b->ctl = Ctl(); b->ctl.sr = float(sr); b->reset(float(sr));
        Ctl& c = b->ctl; c.pipe = p / (4.0f * steps); c.reed = r / (2.0f * steps); c.vib = 0; c.human = 0; c.wind = 0; c.leak = 0; c.clack = 0; c.dyn = 0; c.sus = 1; c.breath = breath; c.sizeKey = 0;
        const double note = 28 + 12.0 * o / steps, P = sr / (440 * std::pow(2, (note - 69) / 12)); const int n0 = int(note + 0.001); c.tune = float((note - n0) * 100);
        std::vector<float> x; float l[TICK], q[TICK];
        b->noteOn(0, n0, 0.8f);
        const int len = int(sr * 0.75) + 17000;
        while (int(x.size()) < len) { b->render(l, q, TICK); for (float v : l) x.push_back(v); }
        const int at = int(sr * 0.75); double s = 0, peak = 0; for (int i = 0; i < 16000; i++) { s += double(x[at + i]) * x[at + i]; peak = std::max(peak, double(std::fabs(x[at + i]))); }
        s = std::sqrt(s / 16000); const double T = s > 1e-5 ? period(x, at, P) : 0;
        double h1 = 0; { double re = 0, im = 0, w = 6.283185307179586 / (T > 0 ? T : P); for (int i = 0; i < 16000; i++) { re += x[at + i] * std::cos(w * i); im += x[at + i] * std::sin(w * i); } h1 = 2 * (re * re + im * im) / (16000.0 * 16000.0) / (s * s + 1e-20); }
        int on = -1; for (int i = 0; i + 600 < at; i += 32) { double e = 0; const int w = std::max(400, int(P)); for (int k = 0; k < w; k++) e += double(x[i + k]) * x[i + k]; if (std::sqrt(e / w) > 0.6 * s) { on = int(i * 1000 / sr); break; } }
        std::printf("%d %d %d %.1f %.4f %.4f %.2f %.3f %d %.4f\n", r, p, o, note, P, T, 20 * std::log10(s + 1e-9), h1, on, peak);
    }
}
