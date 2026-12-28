// Tunes and levels the pad in place: plays the bare players over the whole table, corrects it, and prints the new tables for
// tools/calibrate.py to write into src/sx_cal.h.      cal [turns]      (0 turns: only measure)
#define SX_CAL_CONST
#include "../src/sx_engine.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <thread>
#include <atomic>
#include <vector>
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
struct Got { double want, period, level; };
static Got play(int r, int p, int o, float breath) {
    const double sr = 44100, note = 28 + 6.0 * o, P = sr / (440 * std::pow(2, (note - 69) / 12));
    auto b = std::make_unique<Band>();
    b->ctl.sr = float(sr); b->reset(float(sr));
    Ctl& c = b->ctl; c.pipe = p / float(kCalP - 1); c.reed = r / float(kCalR - 1); c.vib = c.human = c.wind = c.leak = c.clack = c.dyn = c.sizeKey = 0; c.sus = 1; c.breath = breath;
    std::vector<float> x; float l[TICK], q[TICK];
    b->noteOn(0, int(note + 0.001), 0.8f);
    const int at = int(sr * 0.75), len = at + 17000;
    while (int(x.size()) < len) { b->render(l, q, TICK); for (float v : l) x.push_back(v); }
    double s = 0; for (int i = 0; i < 16000; i++) s += double(x[at + i]) * x[at + i];
    s = std::sqrt(s / 16000);
    return { P, s > 1e-5 ? period(x, at, P) : 0, 20 * std::log10(s + 1e-9) };
}
int main(int argc, char** argv) {
    const int turns = argc > 1 ? std::atoi(argv[1]) : 6;
    struct Pass { const char* name; float breath; float (*t)[kCalP][kCalN]; } passes[] = {{"70 %", 0.7f, calOffset}, {"30 %", 0.3f, calSoft}, {"100 %", 1.0f, calFirm}};
    const int threads = std::max(1, std::min(8, int(std::thread::hardware_concurrency()) - 2));
    for (auto& ps : passes) { static float bestAt[kCalR][kCalP][kCalN]; static double best[kCalR][kCalP][kCalN]; for (auto& a : best) for (auto& b : a) for (double& x : b) x = 1e9;
    for (int turn = 0; turn <= turns; turn++) {
        static Got g[kCalR][kCalP][kCalN];
        std::atomic<int> next{0}; std::vector<std::thread> pool;
        for (int k = 0; k < threads; k++) pool.emplace_back([&] { for (int i; (i = next++) < kCalR * kCalP * kCalN;) g[i / kCalN / kCalP][i / kCalN % kCalP][i % kCalN] = play(i / kCalN / kCalP, i / kCalN % kCalP, i % kCalN, ps.breath); });
        for (auto& t : pool) t.join();
        double worst = 0, sum = 0; int n = 0, silent = 0, wild = 0;
        for (int r = 0; r < kCalR; r++) for (int p = 0; p < kCalP; p++) for (int o = 0; o < kCalN; o++) {
            const Got& q = g[r][p][o];
            if (q.period <= 0) { silent++; continue; }
            const double c = 1200 * std::log2(q.want / q.period);
            worst = std::max(worst, std::fabs(c)); sum += std::fabs(c); n++;
            if (std::fabs(c) >= 90) wild++;
            if (std::fabs(c) < best[r][p][o]) { best[r][p][o] = std::fabs(c); bestAt[r][p][o] = ps.t[r][p][o]; }
            if (turn == turns) { if (turns) ps.t[r][p][o] = bestAt[r][p][o]; continue; }      // a spot that jumps between two states keeps its best
            //                                                  // the last turn only looks
            if (std::fabs(c) < 90) ps.t[r][p][o] = clampf(float(ps.t[r][p][o] + 0.8 * (q.period - q.want)), -6, 6);
            if (ps.t == calOffset) calLevel[r][p][o] = clampf(float(calLevel[r][p][o] + 0.9 * (-15.0 - q.level)), -9, 9);
        }
        std::fprintf(stderr, "breath %s, turn %d: worst %.1f cents, average %.2f, silent %d, wild %d\n", ps.name, turn, worst, sum / std::max(1, n), silent, wild);
    }}
    for (auto& [name, t] : std::vector<std::pair<const char*, float (*)[kCalP][kCalN]>>{{"calOffset", calOffset}, {"calLevel", calLevel}, {"calSoft", calSoft}, {"calFirm", calFirm}}) {
        std::printf("%s", name);
        for (int r = 0; r < kCalR; r++) for (int p = 0; p < kCalP; p++) for (int o = 0; o < kCalN; o++) std::printf(" %.3f", t[r][p][o]);
        std::printf("\n");
    }
}
