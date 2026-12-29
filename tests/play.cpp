// GreasyCratez Saxz. Plays the real plugin from a small script on stdin and writes raw 48 kHz stereo floats: for tools/compare.py and listening.
//   program N | set <parameter id> <value> | on <note> <velocity> | off <note> | cc <n> <v> | press <v> | bend <-8192..8191> | run <seconds> | mark
#define GC_PLUGIN_ENTRY(X)
#include "../src/Saxz.cpp"
#include <cstdio>
#include <iostream>
#include <sstream>
#include <vector>
int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    Saxz b; b.prepare(48000, 128);
    std::vector<float> out; std::vector<mpc::MidiEvent> ev;
    auto midi = [&](int s, int n, int v) { mpc::MidiEvent e{}; e.data[0] = uint8_t(s); e.data[1] = uint8_t(n); e.data[2] = uint8_t(v); ev.push_back(e); };
    std::string line;
    while (std::getline(std::cin, line))
    {
        std::istringstream s(line); std::string w, id; float v = 0; int n = 0; s >> w;
        if (w == "program") { s >> n; b.setProgram(n); }
        else if (w == "set") { s >> id >> v; int at = -1; for (int k = 0; k < Count; ++k) if (id == descriptor(k).id) at = k; if (at < 0) { std::fprintf(stderr, "no parameter %s\n", id.c_str()); return 1; } b.set(at, v); }
        else if (w == "on") { s >> n >> v; midi(0x90, n, int(v)); }
        else if (w == "off") { s >> n; midi(0x80, n, 0); }
        else if (w == "cc") { s >> n >> v; midi(0xB0, n, int(v)); }
        else if (w == "press") { s >> v; midi(0xD0, int(v), 0); }
        else if (w == "bend") { s >> v; const int x = int(v) + 8192; midi(0xE0, x & 127, x >> 7); }
        else if (w == "mark") std::fprintf(stderr, "%zu\n", out.size() / 2);
        else if (w == "run") { s >> v; for (int t = 0; t < int(v * 48000); t += 128) { float l[128] = {}, r[128] = {}; float* o[] = {l, r}; mpc::ProcessContext c; c.numFrames = 128; c.numOutputs = 2; c.outputs = o; c.midi = ev.data(); c.numMidiEvents = int(ev.size()); c.sampleRate = 48000; b.process(c); ev.clear(); for (int i = 0; i < 128; ++i) { out.push_back(l[i]); out.push_back(r[i]); } } }
    }
    FILE* f = std::fopen(argv[1], "wb"); std::fwrite(out.data(), 4, out.size(), f); std::fclose(f);
}
