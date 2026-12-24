// Saxz probe: runs the real plugin class with no host.   build/probe [--wav]
// Tuning, the harmonics at the four corners of the pad, how fast a note speaks, loudness over the pad, breath and touch, slurs,
// MPE, release and pedal, clicks when a knob turns, every knob does something, every program (finite, bounded, audible, balanced, ends), a random stress run, speed.
// Writes build/levels*.txt for tools/bank.py --level.
#define GC_PLUGIN_ENTRY(X)
#include "../src/Saxz.cpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
using E = mpc::MidiEvent;
using Clock = std::chrono::steady_clock;

static void check(bool ok, const char* label) {
    if (!ok) { std::fprintf(stderr, "FAIL %s\n", label); std::exit(1); }
}
static Saxz* plugin;
static float L[512], R[512], *out[] = {L, R};
static double rate = 44100, spent = 0;
static long rendered = 0;
static std::vector<float> tape;
static bool record = false;

static void block(int n, std::initializer_list<E> events = {}) {
    mpc::ProcessContext c;
    c.outputs = out; c.numOutputs = 2; c.numFrames = n;
    c.midi = events.begin(); c.numMidiEvents = int(events.size());
    c.sampleRate = rate;
    auto start = Clock::now();
    plugin->process(c);
    spent += std::chrono::duration<double>(Clock::now() - start).count();
    rendered += n;
    for (int j = 0; j < n; j++) {
        check(std::isfinite(L[j]) && std::isfinite(R[j]), "finite");
        check(std::fabs(L[j]) <= 1.0f && std::fabs(R[j]) <= 1.0f, "bounded");
        if (record) { tape.push_back(L[j]); tape.push_back(R[j]); }
    }
}
static void run(double seconds) { for (int s = 0; s < int(seconds * rate); s += 128) block(128); }
static void fresh(int program) {
    delete plugin;
    plugin = new Saxz();
    plugin->prepare(rate, 512);
    plugin->setProgram(program);
    plugin->reset();
}
static void setp(int id, float v) { plugin->set(id, v); }
static void wav(const char* path) {
    FILE* f = std::fopen(path, "wb");
    check(f, "wav file");
    uint32_t bytes = uint32_t(tape.size() * 2), sr = uint32_t(rate);
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 4, 1, f); u32(36 + bytes); std::fwrite("WAVEfmt ", 8, 1, f); u32(16); u16(1); u16(2);
    u32(sr); u32(sr * 4); u16(4); u16(16); std::fwrite("data", 4, 1, f); u32(bytes);
    for (float s : tape) { int16_t v = int16_t(std::lround(clampf(s, -1, 1) * 32767)); std::fwrite(&v, 2, 1, f); }
    std::fclose(f);
}
static std::vector<double> capture(int N, const float* ch = L) {
    std::vector<double> x(N);
    for (int s = 0; s < N; s += 128) { block(128); for (int i = 0; i < 128; i++) x[s + i] = ch[i]; }
    return x;
}
static double power(const std::vector<double>& x, double hz) {       // Blackman-Harris window, one DFT bin
    const double pi = 3.14159265358979323846;
    int N = int(x.size());
    double re = 0, im = 0, w = 2 * pi * hz / rate;
    for (int i = 0; i < N; i++) {
        double a = 2 * pi * i / N, v = x[i] * (0.35875 - 0.48829 * std::cos(a) + 0.14128 * std::cos(2 * a) - 0.01168 * std::cos(3 * a));
        re += v * std::cos(w * i); im -= v * std::sin(w * i);
    }
    return re * re + im * im;
}
static double pdB(double p) { return 10 * std::log10(p + 1e-30); }
static double rms(const std::vector<double>& x, int a, int b) { double s = 0; for (int i = a; i < b; i++) s += x[i] * x[i]; return std::sqrt(s / std::max(1, b - a)); }

static void bank(bool save, int part, int parts) {      // every parts-th program, so several can run side by side
    char lp[64]; std::snprintf(lp, sizeof lp, "build/levels%d.txt", part);
    FILE* lv = std::fopen(lp, "w");
    check(lv, lp);
    int count = plugin->numPrograms();
    for (int pr = part; pr < count; pr += parts) {
        fresh(pr);
        run(2.2);                                            // the two seconds after a load
        record = save; tape.clear();
        block(128, {E::noteOn(0, 43, 100), E::noteOn(0, 60, 100), E::noteOn(0, 64, 96), E::noteOn(0, 67, 104), E::noteOn(0, 72, 110)});
        double sl = 0, sr2 = 0, peak = 0, near200 = 0, loud = 0; long n = 0;   // loud: the loudest fifth of a second, so short notes count too
        for (int s = 0; s < int(3 * rate); s += 128) {
            if (s) block(128);                                   // the first turn looks at the block the chord starts in
            double e = 0; for (int i = 0; i < 128; i++) e += 0.5 * (L[i] * L[i] + R[i] * R[i]);
            near200 += (e / 128 - near200) * 128 / (0.1 * rate); loud = std::max(loud, near200);
            for (int i = 0; i < 128; i++) { sl += L[i] * L[i]; sr2 += R[i] * R[i]; peak = std::max(peak, double(std::max(std::fabs(L[i]), std::fabs(R[i])))); n++; }
        }
        block(128, {E::noteOff(0, 43), E::noteOff(0, 60), E::noteOff(0, 64), E::noteOff(0, 67), E::noteOff(0, 72)});
        run(14);
        double tail = 0;
        for (int i = 0; i < 128; i++) tail = std::max(tail, double(std::fabs(L[i])));
        double l = pdB(sl / n), r = pdB(sr2 / n), both = pdB((sl + sr2) / (2 * n));
        std::printf("program %2d %-18s %6.1f dB rms, loudest %6.1f dB, peak %.2f, L-R %+.1f dB\n", pr, plugin->programName(pr), both, pdB(loud), peak, l - r);
        std::fprintf(lv, "LEVEL\t%s\t%.2f\t%.4f\n", plugin->programName(pr), pdB(loud), peak);
        check(both > -45, "a program is audible");
        check(std::fabs(l - r) < 5, "a program is balanced");     // a slow horn leans a short note to one microphone
        check(tail < 1e-4, "a program ends after its keys are up");
        if (save) { char path[160]; std::snprintf(path, sizeof path, "build/demo/%02d %s.wav", pr, plugin->programName(pr)); wav(path); record = false; }
    }
    std::fclose(lv);
}

static void stress() {
    Rng rng;
    for (double sr : {44100.0, 48000.0, 96000.0}) {
        rate = sr;
        fresh(0);
        int held[8] = {0};
        for (int b = 0; b < 2500; b++) {
            if (rng.uni() < 0.3f)
                for (int k = 0; k < 6; k++) {
                    int j = int(rng.uni() * kSound);
                    const auto& d = plugin->param(j);
                    setp(j, d.min + (d.max - d.min) * rng.uni());
                }
            if (rng.uni() < 0.02f) plugin->setProgram(int(rng.uni() * plugin->numPrograms()));
            int slot = int(rng.uni() * 8), n = 1 + int(rng.uni() * rng.uni() * 511);
            E ev[3]; int ne = 0;
            if (rng.uni() < 0.4f) {
                if (held[slot]) { ev[ne++] = E::noteOff(slot % 3, held[slot], 0); held[slot] = 0; }
                else { held[slot] = 20 + int(rng.uni() * 90); ev[ne++] = E::noteOn(slot % 3, held[slot], 1 + int(rng.uni() * 126), int(rng.uni() * n)); }
            }
            if (rng.uni() < 0.1f) ev[ne++] = E::cc(0, rng.uni() < 0.5f ? 1 : 64, int(rng.uni() * 127), n - 1);
            if (rng.uni() < 0.05f) { E e; e.size = 3; e.data[0] = 0xE0; e.data[1] = uint8_t(rng.uni() * 127); e.data[2] = uint8_t(rng.uni() * 127); e.sampleOffset = 0; ev[ne++] = e; }
            std::sort(ev, ev + ne, [](const E& a, const E& b2) { return a.sampleOffset < b2.sampleOffset; });
            mpc::ProcessContext c;
            c.outputs = out; c.numOutputs = 2; c.numFrames = n; c.midi = ev; c.numMidiEvents = ne; c.sampleRate = rate;
            plugin->process(c);
            for (int j = 0; j < n; j++) check(std::isfinite(L[j]) && std::isfinite(R[j]) && std::fabs(L[j]) <= 1 && std::fabs(R[j]) <= 1, "stress: finite and bounded");
        }
    }
    rate = 44100;
    std::printf("stress: random knobs, programs and notes at 44.1, 48 and 96 kHz, blocks of 1 to 512: fine\n");
}


// The players alone: nothing unsteady, no air, no effects.
static void bare(double pipe, double reed) {
    fresh(0);
    for (int k : {kwind, kvib, kleak, kkeynoise, kpop, khuman, kdrive, ksqueeze, krmix, kspread, ksizekey, kdyn}) setp(k, 0);
    setp(kamp, 0); setp(kvolume, -12); setp(ksus, 100); setp(kpipe, float(pipe)); setp(kreed, float(reed)); setp(kvoices, 2);
}
static const double corner[4][2] = {{0, 0}, {100, 0}, {0, 100}, {100, 100}};
static const char* const cornerName[4] = {"straight single", "flared single", "straight double", "flared double"};
static double pitchError(double want) {                 // cents, from how the wave repeats
    auto x = capture(16384 + 4096);
    const int N = 8192;
    auto ac = [&](double lag) { int l = int(lag); double f = lag - l, s = 0; for (int i = 0; i < N; i++) s += x[i] * (x[i + l] * (1 - f) + x[i + l + 1] * f); return s; };
    double P = rate / want; int m = std::max(1, int(4000 / P)); double best = -1e30, at = 0;
    for (double c = -60; c <= 60; c += 1) { double q = ac(P * std::pow(2, -c / 1200)) ; double r = ac(m * P * std::pow(2, -c / 1200)); if (q + r > best) { best = q + r; at = c; } }
    return at;
}
static double level(double seconds = 0.4) { auto x = capture(int(seconds * rate / 128) * 128); return 20 * std::log10(rms(x, 0, int(x.size())) + 1e-12); }
static void tuning() {
    double worst = 0, sum = 0; int n = 0;
    for (double sr : {44100.0, 48000.0, 96000.0})
        for (double pipe : {0.0, 20.0, 50.0, 75.0, 100.0}) for (double reed : {0.0, 50.0, 100.0})
            for (int note : {34, 46, 55, 62, 69, 76, 82}) {
                if (sr != 44100 && note != 34 && note != 62 && note != 82) continue;
                rate = sr; bare(pipe, reed);
                block(128, {E::noteOn(0, note, 90)}); run(0.35);
                double c = pitchError(440 * std::pow(2.0, (note - 69) / 12.0));
                if (std::fabs(c) > 12) std::printf("  note %d at %.0f Hz, pipe %.0f reed %.0f: %+.0f cents\n", note, sr, pipe, reed, c);
                worst = std::max(worst, std::fabs(c)); sum += std::fabs(c); n++;
            }
    rate = 44100;
    std::printf("tuning: worst %.0f cents, on average %.1f, A#1 to A#5, 15 spots on the pad, 44.1 to 96 kHz\n", worst, sum / n);
    check(worst <= 30 && sum / n < 4, "in tune");
}
static void harmonics() {
    std::printf("harmonics 1..12 (dB against the loudest)\n");
    for (int m = 0; m < 4; m++)
        for (int note : {46, 58, 65, 77}) {
            bare(corner[m][0], corner[m][1]); setp(kbody, 0);
            block(128, {E::noteOn(0, note, 90)}); run(0.4);
            auto x = capture(16384);
            double f = 440 * std::pow(2.0, (note - 69) / 12.0), h[12], top = -300;
            for (int k = 0; k < 12; k++) { h[k] = -300; if (f * (k + 1) < 20000) for (double c = -14; c <= 14; c += 1) h[k] = std::max(h[k], pdB(power(x, f * (k + 1) * std::pow(2, c / 1200)))); top = std::max(top, h[k]); }
            std::printf("  %-16s note %d:", cornerName[m], note);
            for (double v : h) std::printf(" %4.0f", std::max(-99.0, v - top));
            std::printf("\n");
            if (note < 70) {
                double odd = std::max(h[0], h[2]), even = std::max(h[1], h[3]);
                if (corner[m][0] < 50) check(even < odd - 18, "a straight pipe has only odd harmonics"); else check(h[1] > h[0] - 12, "a flared pipe has them all");
            }
        }
}
static void tone() {                                          // what comes out as it is set up, air and body and all, and how the attack looks
    struct T { const char* n; double p, r, s; int note; } list[] = {{"alto", 100, 0, 28, 58}, {"alto high", 100, 0, 28, 73}, {"tenor", 100, 0, 50, 49}, {"clarinet", 0, 0, 15, 58}, {"oboe", 100, 100, 5, 69}, {"bassoon", 100, 100, 85, 45}, {"duduk", 0, 100, 28, 60}};
    for (auto& t : list) for (int vel : {50, 110}) {
        fresh(0); setp(kpipe, t.p); setp(kreed, t.r); setp(ksize, t.s); setp(krmix, 0); setp(kvib, 0); setp(khuman, 0); setp(kwind, 0);
        block(128, {E::noteOn(0, t.note, vel)}); double pk = 0, e[10]; for (int q = 0; q < 10; q++) { e[q] = level(0.0058); for (int i = 0; i < 128; i++) pk = std::max(pk, double(std::fabs(L[i]))); }
        run(0.4); double lv = level(0.1), pk2 = 0; for (int i = 0; i < 128; i++) pk2 = std::max(pk2, double(std::fabs(L[i])));
        auto x = capture(16384); double f = 440 * std::pow(2.0, (t.note - 69) / 12.0), h[28], top = -300; int n = 0;
        for (int k = 0; k < 28; k++) { h[k] = -300; if (f * (k + 1) < 16000) { n = k + 1; for (double c = -16; c <= 16; c += 1) h[k] = std::max(h[k], pdB(power(x, f * (k + 1) * std::pow(2, c / 1200)))); } top = std::max(top, h[k]); }
        std::printf("  %-10s v%-3d", t.n, vel); for (int k = 0; k < n; k++) std::printf(" %3.0f", h[k] - top); std::printf("\n        level %.1f dB; rise every 6 ms:", lv); for (double v : e) std::printf(" %.0f", v - lv); std::printf("  attack peak %.2f of the held peak\n", pk / pk2);
    }
}
static double onset(int note, int vel, double full) {
    record = true; tape.clear();
    block(128, {E::noteOn(0, note, vel)}); run(0.5); record = false;
    const int w = std::max(300, int(rate / (440 * std::pow(2, (note - 69) / 12.0))));
    for (int i = 0; i + w < int(tape.size() / 2); i += 32) { double e = 0; for (int k = 0; k < w; k++) e += tape[2 * (i + k)] * tape[2 * (i + k)]; if (20 * std::log10(std::sqrt(e / w) + 1e-12) > full - 4.5) return i * 1000.0 / rate; }
    return 999;
}
static void speaks() {
    // every spot on the pad answers, soft or hard, low or high, and soon
    double worst = 0, sum = 0; int n = 0;
    for (double pipe : {0.0, 25.0, 50.0, 75.0, 100.0}) for (double reed : {0.0, 50.0, 100.0}) for (int note : {38, 50, 62, 74, 84}) for (int vel : {10, 64, 127}) {
        bare(pipe, reed); setp(kdyn, 100); setp(katk, 5); block(128, {E::noteOn(0, note, vel)}); run(0.6); double full = level(0.2);
        if (full < -60) std::printf("  silent: pipe %.0f reed %.0f note %d vel %d: %.1f dB\n", pipe, reed, note, vel, full);
        check(full > -60, "it speaks");
        block(128, {E::noteOff(0, note)}); run(1.0);
        double ms = onset(note, vel, full);
        if (ms > 90) std::printf("  slow: pipe %.0f reed %.0f note %d vel %d: %.0f ms\n", pipe, reed, note, vel, ms);
        worst = std::max(worst, ms); sum += ms; n++;
    }
    std::printf("speaks: %d of %d notes, %.0f ms to nearly full on average, %.0f at worst\n", n, n, sum / n, worst);
    check(worst < 160, "no note is late");
}
static void levels() {
    std::printf("loudness of one held note by key, dB\n");
    double lo = 1e9, hi = -1e9;
    for (int m = 0; m < 4; m++) {
        std::printf("  %-16s", cornerName[m]);
        for (int note = 34; note <= 88; note += 6) { bare(corner[m][0], corner[m][1]); block(128, {E::noteOn(0, note, 90)}); run(0.3); double v = level(); std::printf(" %6.1f", v); }
        std::printf("\n");
    }
    std::printf("over the pad (across Pipe, down Reed), a chord:\n");
    for (int r = 0; r <= 100; r += 25) {
        for (int p = 0; p <= 100; p += 25) {
            bare(p, r); block(128, {E::noteOn(0, 43, 90), E::noteOn(0, 55, 90), E::noteOn(0, 62, 90), E::noteOn(0, 71, 90)}); run(0.3);
            double v = level(1.0); lo = std::min(lo, v); hi = std::max(hi, v); std::printf(" %6.1f", v);
        }
        std::printf("\n");
    }
    check(hi - lo < 5.0, "one loudness over the whole pad");
    for (int m = 0; m < 4; m++) {
        std::printf("  %-16s velocity 10/40/70/100/127, Dynamics 60:", cornerName[m]);
        double before = -99;
        for (int v : {10, 40, 70, 100, 127}) { bare(corner[m][0], corner[m][1]); setp(kdyn, 60); block(128, {E::noteOn(0, 58, v)}); run(0.3); double q = level(); std::printf(" %5.1f", q); check(q > before - 0.5, "harder is louder"); before = q; }
        std::printf("   Breath 0/10/40/70/100:");
        for (int v : {0, 10, 40, 70, 100}) { bare(corner[m][0], corner[m][1]); setp(kbreath, v); block(128, {E::noteOn(0, 58, 90)}); run(0.3); std::printf(" %5.1f", level()); }
        std::printf("\n");
    }
}
static void slurs() {
    // Legato: a second key changes the pitch without a gap; letting it go returns to the first
    for (int m = 0; m < 4; m++) {
        bare(corner[m][0], corner[m][1]); setp(kvoices, 1);
        block(128, {E::noteOn(0, 57, 90)}); run(0.4); double a = level(0.1);
        block(128, {E::noteOn(0, 64, 90)}); double low = 0; for (int i = 0; i < 12; i++) low = std::min(low, level(0.012) - a);
        run(0.3); double up = pitchError(440 * std::pow(2.0, (64 - 69) / 12.0));
        block(128, {E::noteOff(0, 64)}); run(0.4); double back = pitchError(220);
        block(128, {E::noteOff(0, 57)}); run(1.0); double end = level(0.05);
        std::printf("slur: %-16s dips %.1f dB, arrives %+.0f cents, comes back %+.0f cents, ends at %.0f dB\n", cornerName[m], low, up, back, end);
        check(low > -10 && std::fabs(up) < 20 && std::fabs(back) < 20 && end < -80, "a slur");
    }
}
static void mpe() {
    fresh(0);
    int on = -1, range = -1;
    for (int i = kSound; i < plugin->numParams(); i++) { if (plugin->param(i).name == "MPE On") on = i; if (plugin->param(i).name == "MPE Bend Range") range = i; }
    check(on > 0 && range > 0, "MPE parameters");
    bare(100, 0); setp(on, 1); const double rng = plugin->get(range); run(0.05);
    auto bend = [](int ch, double x) { E e; int v = int(8192 + x * 8191); e.size = 3; e.data[0] = uint8_t(0xE0 | ch); e.data[1] = uint8_t(v & 127); e.data[2] = uint8_t(v >> 7); e.sampleOffset = 0; return e; };
    auto press = [](int ch, int v) { E e; e.size = 2; e.data[0] = uint8_t(0xD0 | ch); e.data[1] = uint8_t(v); e.sampleOffset = 0; return e; };
    block(128, {bend(1, 0), press(1, 0), E::cc(1, 74, 64), E::noteOn(1, 57, 90)}); run(0.4);
    double flat = pitchError(220); block(128, {bend(1, 2.0 / rng)}); run(0.3); double up = pitchError(220 * std::pow(2.0, 2 / 12.0));
    block(128, {bend(2, 0), press(2, 0), E::cc(2, 74, 64), E::noteOn(2, 69, 90), bend(1, 0)}); run(0.3);
    block(128, {E::noteOff(1, 57)}); run(0.8); double other = pitchError(440);
    std::printf("mpe: bend range %.0f, note %+.0f cents, bent two up %+.0f, a second finger stays %+.0f\n", rng, flat, up, other);
    check(std::fabs(flat) < 15 && std::fabs(up) < 15 && std::fabs(other) < 15, "each finger bends its own note");
    auto bright = [&]() { auto x = capture(8192); double hi = 0, all = 0; for (int i = 2; i < 8192; i++) { double q = x[i] - 2 * x[i - 1] + x[i - 2]; hi += q * q; all += x[i] * x[i]; } return pdB(hi / all); };
    setp(kbreath, 40); block(128, {E::noteOff(2, 69)}); run(0.6);
    block(128, {bend(1, 0), press(1, 0), E::cc(1, 74, 64), E::noteOn(1, 57, 60)}); run(0.4); double l0 = level(0.2);
    block(128, {press(1, 127)}); run(0.3); double l1 = level(0.2); block(128, {press(1, 0), E::cc(1, 74, 0)}); run(0.3); double b0 = bright(); block(128, {E::cc(1, 74, 127)}); run(0.3); double b1 = bright();
    std::printf("mpe: Press %+.1f dB, Slide from loose to tight %+.1f dB of top\n", l1 - l0, b1 - b0);
    check(l1 > l0 + 3 && b1 > b0 + 3, "Press is breath, Slide is lip");
}
static void ends() {
    for (int m = 0; m < 4; m++) {
        bare(corner[m][0], corner[m][1]); block(128, {E::noteOn(0, 57, 90)}); run(0.5); double a = level(0.05);
        block(128, {E::noteOff(0, 57)}); run(0.3); double b = level(0.05); run(0.5); double c = level(0.05);
        bare(corner[m][0], corner[m][1]); block(128, {E::cc(0, 64, 127), E::noteOn(0, 57, 90)}); run(0.5); a = level(0.05);
        block(128, {E::noteOff(0, 57)}); run(0.5); double held = level(0.05); block(128, {E::cc(0, 64, 0)}); run(1.0); double gone = level(0.05);
        std::printf("release: %-16s %.0f dB after 0.3 s, %.0f after 0.85 s; pedal holds at %+.1f dB, then %.0f\n", cornerName[m], b - a, c - a, held - a, gone - a);
        check(c < a - 60 && held > a - 3 && gone < a - 60, "it stops, and the pedal holds it");
    }
    for (int late = 0; late < 2; late++) {                              // the first note after a load is as loud as the same note later
        auto blow = [&](double& early) { early = 0; block(128, {E::noteOn(0, 57, 100)}); for (int b = 0; b < 24; b++) { for (int i = 0; i < 128; i++) early += L[i] * L[i]; block(128); } };
        fresh(0); setp(krmix, 0); setp(khuman, 0); setp(kvib, 0); if (late) run(0.5);
        double e1, e2; blow(e1); block(128, {E::noteOff(0, 57)}); run(3); blow(e2);
        std::printf("the first note's first 70 ms against the second's, %s: %+.1f dB\n", late ? "half a second after a load" : "in the first block", pdB(e1) - pdB(e2));
        check(std::fabs(pdB(e1) - pdB(e2)) < 1.5, "the first note does not fade in");
    }
    fresh(0); setp(kbreath, 0); setp(kslap, 80); setp(krmix, 0); block(128, {E::noteOn(0, 45, 110)}); double s0 = level(0.1); run(0.5); double s1 = level(0.05);
    std::printf("slap alone: %.1f dB, %.0f dB half a second later\n", s0, s1); check(s0 > -40 && s1 < s0 - 30, "a slap without breath");
}
static double jumpWhile(int knob, double from, double to, double a, double h) {    // the biggest second difference while a knob turns
    bare(a, h); setp(knob, float(from)); block(128, {E::noteOn(0, 57, 90)}); run(0.6);
    double still = 0, moving = 0, p1 = 0, p2 = 0; int seen = 0;
    auto step = [&](double& most) { for (int i = 0; i < 128; i++) { double d = L[i] - 2 * p1 + p2; if (++seen > 2) most = std::max(most, std::fabs(d)); p2 = p1; p1 = L[i]; } };
    for (int s = 0; s < 60; s++) { block(128); step(still); }
    const auto& d = plugin->param(knob); const bool choice = d.max - d.min < 13;
    for (int s = 0; s < 200; s++) { setp(knob, float(choice ? (s / 20 % 2 ? from : to) : from + (to - from) * s / 200.0)); block(128); step(moving); }
    return 20 * std::log10((moving + 1e-9) / (still + 1e-9));
}
static void clicks() {
    double worst = -99;
    struct T { int k; double a, b; } list[] = {{kpipe, 0, 100}, {kpipe, 100, 0}, {kreed, 0, 100}, {ksize, 0, 100}, {klip, -100, 100}, {kbreath, 5, 100}, {kstrength, 0, 100}, {kopening, 0, 100}, {kedge, 0, 100}, {kbuzz, 0, 100},
        {ksubtone, 0, 100}, {kring, 0, 100}, {kbright, 0, 100}, {kcrook, 0, 100}, {ktaper, 0, 100}, {kbody, 0, 100}, {kshift, -100, 100}, {kbell, 0, 100}, {kmic, 0, 100}, {ktune, -100, 100}, {kwah, 0, 3}, {ktalk, 0, 100}, {kdrive, 0, 100}};
    for (auto& t : list)
        for (int m = 0; m < 4; m++) {
            double j = jumpWhile(t.k, t.a, t.b, corner[m][0], corner[m][1]);
            if (j > 14) std::printf("  %s %.0f to %.0f (%s): %.1f dB\n", plugin->param(t.k).name.c_str(), t.a, t.b, cornerName[m], j);
            worst = std::max(worst, j);
        }
    std::printf("clicks: the sharpest corner while a knob turns is %.1f dB above the note's own\n", worst);
}
static void drives() {
    // which knobs move the loudness a lot
    auto chord = [&](int id, double v, int m) {
        fresh(0); setp(kpipe, float(corner[m][0])); setp(kreed, float(corner[m][1])); if (id > 0) setp(id, float(v));
        block(128, {E::noteOn(0, 46, 100), E::noteOn(0, 58, 100), E::noteOn(0, 65, 96)}); run(0.2); return level(1.0);
    };
    double base[4]; for (int m = 0; m < 4; m++) { base[m] = chord(0, 0, m); std::printf("as it comes, %s: %.1f dB\n", cornerName[m], base[m]); }
    for (int j = 1; j < kSound; j++) {
        const auto d = plugin->param(j);
        for (int m : {0, 1, 3}) {
            double lo = chord(j, d.min, m) - base[m], hi = chord(j, d.max, m) - base[m];
            if (std::fabs(lo) > 5 || std::fabs(hi) > 5) std::printf("  %-14s %-16s %+5.1f .. %+5.1f dB\n", plugin->param(j).name.c_str(), cornerName[m], lo, hi);
        }
    }
}
static void parts() {
    // every sound parameter changes the sound: each at its two ends in a setting where it can be heard
    std::vector<std::string> dead;
    auto play = [&](int id, float v) {
        fresh(0); rate = 44100;
        setp(kpipe, 60); setp(kreed, 40); setp(kbuzz, 30); setp(kplayers, 1); setp(kgrowl, 40); setp(kwander, 30); setp(kvdelay, 50); setp(klofi, 70); setp(kcmix, 50); setp(kpmix, 50); setp(kemix, 50); setp(krmix, 40);
        setp(ktdepth, 60); setp(kwah, 1); setp(ktalk, 50); setp(kvsweep, 40); setp(kpump, 30); setp(kgritmid, 20); setp(khum, 40);
        if (id == ktsync || id == ktrate) setp(kttype, 0);
        if (id == kglide || id == kvoices) setp(kvoices, 1);
        if (id == kslip) { for (int i = kSound; i < plugin->numParams(); i++) if (plugin->param(i).name == "MPE On") setp(i, 1); }
        setp(id, v);
        std::vector<double> all;
        E bend; bend.size = 3; bend.data[0] = 0xE0; bend.data[1] = 0; bend.data[2] = 90; bend.sampleOffset = 0;
        run(0.1); E push; push.size = 2; push.data[0] = 0xD0; push.data[1] = 80; push.sampleOffset = 0;
        if (id == kslip) block(128, {E::cc(1, 74, 120), E::noteOn(1, 60, 100)});
        block(128, {bend, push, E::cc(0, 1, 50), E::noteOn(0, 41, 60), E::noteOn(0, 65, 120)});
        auto a = capture(128 * 120); all.insert(all.end(), a.begin(), a.end());
        block(128, {E::noteOff(0, 41), E::noteOff(0, 65)});
        auto b = capture(128 * 160); all.insert(all.end(), b.begin(), b.end());
        return all;
    };
    for (int j = 1; j < kSound; j++) {
        const auto& d = plugin->param(j);
        float lo = d.min, hi = d.max; std::string name = d.name;
        auto a = play(j, lo), b = play(j, hi);
        double df = 0, s = 0;
        for (size_t i = 0; i < a.size(); i++) { df += (a[i] - b[i]) * (a[i] - b[i]); s += a[i] * a[i] + b[i] * b[i]; }
        if (df < 1e-5 * s) dead.push_back(name);
    }
    for (auto& n : dead) std::printf("dead knob: %s\n", n.c_str());
    check(dead.empty(), "every knob does something");
    std::printf("parts: all %d sound knobs change the sound\n", kSound - 1);
}
static void speed() {
    auto time = [&](const char* what) { spent = 0; rendered = 0; run(6); std::printf("speed: %s: %.2f %% of one core of this PC\n", what, 100 * spent / (rendered / rate)); };
    fresh(0); run(1); block(128, {E::noteOn(0, 58, 100)}); time("first program, one key");
    fresh(0); setp(kvoices, 2); setp(kplayers, 0); block(128, {E::noteOn(0, 48, 100), E::noteOn(0, 55, 100), E::noteOn(0, 60, 100), E::noteOn(0, 64, 100)}); time("four keys");
    fresh(0); setp(kvoices, 2); setp(kplayers, 1);
    for (int k : {kcmix, kpmix, kemix, klofi, kbuzz, kgritlo, kdrive, ksqueeze, ktalk, kspit, kcrook, kgrowl}) setp(k, 60);
    setp(kctype, 3); setp(kwah, 3); setp(kttype, 2); setp(ktdepth, 60);
    for (int k = 0; k < 4; k++) block(128, {E::noteOn(0, 40 + 5 * k, 110)});
    time("worst case: eight players and every effect");
}
// probe [part ...] [--wav]: the parts do not depend on each other, so they can run side by side (speed last, alone)
// held pure low-loss notes in a big room: left against right
static void lean() {
    double sum = 0, typical = 0, worst = 0; int n = 0;
    for (int k = 48; k < 84; k += 3) {
        fresh(0); setp(krmix, 100); setp(krsize, 80); setp(kspread, 0); setp(kwidth, 100); block(128, {E::noteOn(0, k, 80)}); run(1.0);
        double l = 0, r = 0;
        for (int b = 0; b < 500; b++) { block(128); for (int i = 0; i < 128; i++) { l += L[i] * L[i]; r += R[i] * R[i]; } }
        const double d = 10 * std::log10(l / r); sum += d; typical += std::fabs(d); worst = std::max(worst, std::fabs(d)); n++;
    }
    std::printf("room: left against right for %d held notes: %+.1f dB on average, %.1f typical, %.1f at worst\n", n, sum / n, typical / n, worst);
    check(std::fabs(sum / n) < 1.0 && typical / n < 2.5, "the room does not lean");
}

int main(int argc, char** argv) {
    bool save = false; std::vector<std::string> want;
    for (int i = 1; i < argc; i++) if (!std::strcmp(argv[i], "--wav")) save = true; else want.push_back(argv[i]);
    auto on = [&](const char* n) { return want.empty() || std::find(want.begin(), want.end(), n) != want.end(); };
    plugin = new Saxz();
    for (auto& [n, f] : std::vector<std::pair<const char*, void (*)()>>{{"tuning", tuning}, {"harmonics", harmonics}, {"speaks", speaks}, {"tone", tone}, {"levels", levels}, {"slurs", slurs}, {"mpe", mpe}, {"ends", ends}, {"clicks", clicks}, {"drives", drives}, {"lean", lean}})
        if (on(n)) f();
    if (on("parts")) parts();
    if (on("bank")) bank(save, 0, 1);
    for (int k = 0; k < 6; k++) if (!want.empty() && on(("bank" + std::to_string(k)).c_str())) bank(save, k, 6);
    if (on("stress")) stress();
    if (on("speed")) speed();
    std::printf("probe: all checks passed\n");
    return 0;
}
