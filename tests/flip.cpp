// Saxz issue #1: flipping quickly through presets froze an MPC Live II. Drives the real VST entry the way a host does: one thread
// picks programs, reads names and values and writes knobs, another plays audio and notes. Checks what a flip costs the host and
// that nothing is out of bounds. Run it under ASan/UBSan too (tools/check_linux.sh).      flip [seconds]
#include "../src/Saxz.cpp"
#include <cstdio>
#include <cstdlib>
#include <thread>
static std::atomic<long> reports{0}, updates{0}; static std::atomic<int> inBlock{0}, most{0};
static VstIntPtr host(AEffect* e, VstInt32 op, VstInt32 i, VstIntPtr, void*, float v) {
    if (op == audioMasterVersion) return 2400;
    if (op == audioMasterAutomate) { reports++; most = std::max(most.load(), ++inBlock); if (e) e->setParameter(e, i, v); }       // the MPC writes a report back
    if (op == audioMasterUpdateDisplay) updates++;
    return 0;
}
static void need(bool ok, const char* what) { std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what); if (!ok) std::exit(1); }
int main(int argc, char** argv) {
    const double seconds = argc > 1 ? std::atof(argv[1]) : 8;
    AEffect* e = VSTPluginMain(host);
    auto d = [&](int op, int i = 0, VstIntPtr v = 0, void* p = nullptr, float f = 0) { return e->dispatcher(e, op, i, v, p, f); };
    d(effOpen); d(effSetSampleRate, 0, 0, nullptr, 44100); d(effSetBlockSize, 0, 512); d(effMainsChanged, 0, 1);
    std::atomic<bool> stop{false}; std::atomic<int> bad{0}; std::atomic<long> blocks{0};
    std::thread audio([&] {
        Rng r; float l[512], q[512], *o[2] = {l, q}; auto due = std::chrono::steady_clock::now();
        while (!stop) {
            VstMidiEvent m[4] = {}; struct { VstInt32 n; VstIntPtr z; VstEvent* e[4]; } ev = {};
            for (int k = 0; k < 4; k++) if (r.uni() < 0.2f) { m[k].type = kVstMidiType; m[k].byteSize = sizeof m[k]; m[k].midiData[0] = char(r.uni() < 0.6f ? 0x90 : 0x80); m[k].midiData[1] = char(30 + r.uni() * 60); m[k].midiData[2] = char(r.uni() * 127); ev.e[ev.n++] = (VstEvent*)&m[k]; }
            d(effProcessEvents, 0, 0, &ev);
            const int n = r.uni() < 0.5f ? 128 : 1 + int(r.uni() * 511);
            inBlock = 0; e->processReplacing(e, nullptr, o, n); blocks++;
            for (int k = 0; k < n; k++) if (!(std::fabs(l[k]) <= 1.0f && std::fabs(q[k]) <= 1.0f)) bad++;
            due += std::chrono::microseconds(n * 1000000LL / 44100); std::this_thread::sleep_until(due);        // as fast as an MPC, no faster: the wait after a pick is counted in samples
        }
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(2100));
    reports = updates = 0; most = 0;
    Rng r; r.s = 77; long picks = 0; char t[64];
    const auto end = std::chrono::steady_clock::now() + std::chrono::duration<double>(seconds);
    while (std::chrono::steady_clock::now() < end) {
        d(effSetProgram, 0, int(r.uni() * 50)); picks++;
        for (int k = 0; k < 12; k++) { const int i = int(r.uni() * float(e->numParams)); d(effGetParamDisplay, i, 0, t); d(effGetParamName, i, 0, t); e->getParameter(e, i); }
        d(effGetProgramName, 0, 0, t); if (r.uni() < 0.1f) { void* c; d(effGetChunk, 0, 0, &c); }
        std::this_thread::sleep_for(std::chrono::milliseconds(1 + int(r.uni() * 40)));
    }
    const long during = reports, shown = updates;
    std::this_thread::sleep_for(std::chrono::milliseconds(1500));
    stop = true; audio.join();
    std::printf("%ld picks in %.0f s, %ld blocks: %ld reports while flipping, %ld in all, at most %d in one block, %ld display updates\n", picks, seconds, blocks.load(), during, reports.load(), most.load(), updates.load());
    need(bad == 0, "finite and bounded all the way");
    need(during < 60 && shown <= 1, "the host is left alone while presets fly by");
    need(updates >= 1 && updates <= 3, "one display update when it stops");
    // Switching empties the echo, room and pipes by forgetting, not wiping: nothing old may be heard afterwards
    auto* x = static_cast<Saxz*>(static_cast<mpc::Plugin*>(e->object));
    float l[128], q[128], *o[2] = {l, q}; double leak = 0, before = 0, first = 0;
    for (int turn = 0; turn < 6; turn++) {
        auto wet = [&] { x->set(kemix, 100); x->set(kefb, 90); x->set(krmix, 100); x->set(krsize, 100); x->set(kair, 100); x->set(ketime, float(turn)); x->set(krel, 5); };
        x->setProgram(turn * 7); wet();
        VstMidiEvent m = {}; m.type = kVstMidiType; m.byteSize = sizeof m; m.midiData[0] = char(0x90); m.midiData[1] = 60; m.midiData[2] = 120; VstEvents ev = {}; ev.numEvents = 1; ev.events[0] = (VstEvent*)&m;
        e->processReplacing(e, nullptr, o, 128); d(effProcessEvents, 0, 0, &ev);
        for (int b = 0; b < 200 + 300 * turn; b++) { e->processReplacing(e, nullptr, o, 128); for (float v : l) before = std::max(before, double(std::fabs(v))); }
        x->setProgram(turn * 7 + 1); wet();
        for (int b = 0; b < 2400; b++) { e->processReplacing(e, nullptr, o, 128); for (int k = 0; k < 128; k++) (b < 16 ? first : leak) = std::max(b < 16 ? first : leak, double(std::max(std::fabs(l[k]), std::fabs(q[k])))); }
    }
    std::printf("peak before a switch %.2f, let down within 50 ms, then %.1e for seven seconds\n", before, leak);
    need(before > 0.1 && leak < 1e-5, "no old echo or room after a switch");
    d(effMainsChanged, 0, 0); d(effClose);
}
