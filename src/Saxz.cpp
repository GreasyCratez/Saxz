// GreasyCratez Saxz: saxophone, clarinet, oboe and duduk from one reed on one pipe. SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// Signal flow (one reed on one pipe is src/sx_tube.h, the players and the horn's body src/sx_engine.h, the effects src/sx_fx.h):
//   MIDI -> keys -> players (one to four a key, eight at most). A player's breath, lip, throat and tongue -> reed -> pipe.
//   Pipe: straight to flared. Reed: single to double. -> the horn's body (three resonances) and bell, key clacks
//   -> wah -> talk -> grit in three bands -> valve drive (2x oversampled) -> bass / high -> speaker -> squeeze -> phaser
//   -> chorus -> tremolo -> echo -> lo-fi (tape, record, old sampler) -> room -> width -> volume -> out.
//
// Parameters (the list, order and ids live in tools/panel.py, which writes src/sx_params.h; never reorder them):
//   0 Volume (the MPC nudges parameter 0 on every load, so it is the harmless one), then PLAY (Pipe, Reed, Size, Lip, breath),
//   REED, HORN (pipe, bell, keywork), PLAYER (attack, shape, vibrato, growl), KEYS (touch, players, tuning, control), AMP, MOTION,
//   LO-FI, SPACE. Then twelve for the picture on PLAY: where the pad's spot really is, the breath, and nine pearl keys. Worked out
//   about eleven times a second on the audio thread, reported only when a picture changes and at most eight a block, never in the two
//   seconds after a load or a program pick. Nothing in the sound reads them. Last, the standard MPE parameters (enableMpe()).
//
// MPE: every key has its own bend; Press is breath, Slide is lip. Without MPE, channel or key pressure and a breath controller (CC 2)
// are breath.
//
// Realtime: no allocation, locks, files or logging in process(). Everything is built in the constructor and prepare().
#include "sx_engine.h"
#include "gc_levels.h"
#include "sx_fx.h"
#include "sx_params.h"
#include "sx_bank.h"
#include "gc_preset_report.h"
#include "dsp/mpe.h"

#include <memory>

using namespace sx;

class Saxz : public mpc::Plugin {
    std::unique_ptr<Band> band;
    std::unique_ptr<Fx> fx;
    FxSet set_;
    std::atomic<bool> clear{true};
    float sr = 44100.0f, wheel = 0;
    bool wheelMoved = false;
    float lastL = 0, lastR = 0, tailL = 0, tailR = 0;                    // what was last heard, let down gently when a preset cuts it off
    static constexpr int kLive = 3 + kPearls;
    int shown[kLive] = {}, want[kLive] = {}, liveClock = 0, liveQuiet = 0, nextShown = 0, program_ = -1;
    mpc::dsp::MpeInput mpeIn;
    bool mpeOn = false, pressOn = true, slideOn = true;

    static mpc::PluginInfo infoForHost() {
        mpc::PluginInfo i;
        i.name = "Saxz";
        i.vendor = "GreasyCratez";
        i.isInstrument = true;
        i.uniqueId = MPC_FOURCC('S', 'a', 'x', 'z');     // == "uid" in plugin.json
        i.version = 3010;                               // 0.3.1 = X*10000 + Y*1000 + Z*10
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 441000;
        return i;
    }
    static int pick(float x, int n) { return std::min(n - 1, std::max(0, int(x + 0.5f))); }
    static int whole(float x) { return int(std::floor(x + 0.5f)); }

    // ---- parameters -> settings, once a block ------------------------------------------------------------------
    void derive(const float* p, const mpc::ProcessContext& ctx) {
        auto pc = [&](int k) { return p[k] * 0.01f; };
        auto on = [&](int k) { return p[k] > 0.5f; };
        Ctl& c = band->ctl;
        FxSet& f = set_;
        c.sr = f.sr = sr;
        f.wah = pick(p[kwah], 5);
        const int wh = f.wah == 4 ? 5 : pick(p[kwheel], 8);              // Wah on Wheel: the wheel is the pedal and nothing else
        const float w = wheelMoved ? wheel : 0.0f;
        c.pipe = pc(kpipe); c.reed = pc(kreed); c.size = pc(ksize); c.lip = pc(klip);
        c.breath = pc(kbreath); c.wind = pc(kwind); c.vib = pc(kvib); c.growl = pc(kgrowl);
        c.strength = pc(kstrength); c.opening = pc(kopening); c.edge = pc(kedge); c.buzz = pc(kbuzz);
        c.subtone = pc(ksubtone); c.over = pc(kover); c.shine = pc(kshine);
        c.airTone = pc(kairtone); c.spit = pc(kspit); c.leak = pc(kleak);
        c.byTouch = pc(kbytouch); c.byKey = pc(kbykey); c.wander = pc(kwander); c.wrate = p[kwrate];
        c.ring = pc(kring); c.bright = pc(kbright); c.crook = pc(kcrook); c.taper = pc(ktaper);
        c.body = pc(kbody); c.shift = pc(kshift); c.bell = pc(kbell); c.mic = pc(kmic);
        c.clack = pc(kkeynoise); c.pop = pc(kpop); c.sizeKey = pc(ksizekey);
        c.atk = p[katk] * 0.001f; c.tongue = pc(ktongue); c.slap = pc(kslap); c.scoop = pc(kscoop);
        c.dec = p[kdec] * 0.001f; c.sus = pc(ksus); c.rel = p[krel] * 0.001f; c.fall = pc(kfall);
        c.vrate = p[kvrate]; c.vdelay = p[kvdelay] * 0.001f; c.vstyle = pick(p[kvstyle], 3); c.flutter = pc(kroll);
        c.gpitch = pick(p[kgpitch], 5); c.human = pc(khuman); c.swell = pc(kswell);
        c.curve = pc(kcurve); c.dyn = pc(kdyn); c.vtongue = pc(kvtongue); c.glide = p[kglide] * 0.001f;
        c.voices = pick(p[kvoices], 3); c.players = 1 + pick(p[kplayers], 4); c.detune = p[kdetune]; c.apart = pc(kapart);
        c.trans = whole(p[ktrans]); c.tune = p[ktune]; c.bendRange = float(whole(p[kbend])); c.spread = pc(kspread);
        c.pressBreath = pc(kpbreath); c.slideLip = pc(kslip);
        c.wVib = wh == 0 ? w : 0; c.wGrowl = wh == 1 ? w : 0; c.wBreath = wh == 2 ? w : 0;
        c.wPipe = wh == 3 ? (c.pipe > 0.5f ? -w : w) : 0; c.wReed = wh == 4 ? (c.reed > 0.5f ? -w : w) : 0;     // towards the other end

        float bpm = float(ctx.transport.bpm);
        if (!ctx.transport.tempoValid || !(bpm >= 20 && bpm <= 400)) bpm = 120;
        f.amp = pick(p[kamp], 5); f.drive = pc(kdrive); f.bassDb = p[kbass]; f.trebleDb = p[khitone];
        f.lo = pc(kgritlo); f.mid = pc(kgritmid); f.hi = pc(kgrithi); f.squeeze = pc(ksqueeze);
        f.wFreq = pc(kwfreq); f.wDepth = pc(kwdepth); f.wReso = pc(kwreso); f.wheel = wheel; f.push = wh == 5 && f.wah != 4 ? w : 0.0f;
        f.ampFirst = on(korder);
        f.talk = pc(ktalk); f.vowel = pc(kvowel); f.vTouch = pc(kvtouch); f.vSweep = pc(kvsweep);
        static const float beats[] = {0, 4, 2, 1, 0.75f, 0.5f, 1.0f / 3, 0.25f};       // beats a turn
        const int ts = pick(p[ktsync], 8), ps = pick(p[kpsync], 8);
        f.tType = pick(p[kttype], 4); f.tHz = ts ? bpm / (60.0f * beats[ts]) : p[ktrate];
        f.tDepth = sat(pc(ktdepth) + (wh == 6 ? w : 0)); f.tShape = pc(ktshape);
        c.noteTrem = f.tType == 2 ? f.tDepth : 0.0f; c.tremHz = f.tHz; c.tremShape = f.tShape;
        f.cType = pick(p[kctype], 5); f.cHz = p[kcrate]; f.cDepth = pc(kcdepth); f.cMix = pc(kcmix);
        f.pHz = ps ? bpm / (60.0f * beats[ps]) : p[kprate]; f.pDepth = pc(kpdepth); f.pFb = pc(kpfb); f.pMix = pc(kpmix);
        f.lofi = pc(klofi); f.lcut = p[klcut]; f.hcut = p[khcut]; f.mono = pc(kmono);
        f.wow = pc(kwow); f.flutter = pc(kflutter); f.tape = pc(ktape); f.drops = pc(kdrops);
        f.dust = pc(kdust); f.hiss = pc(khiss); f.hum = pc(khum); f.warp = pc(kwarp);
        f.bits = pc(kbits); f.rate = pc(ksrate); f.alias = pc(kalias); f.pump = pc(kpump);
        static const float eb[] = {0.25f, 1.0f / 3, 0.5f, 0.75f, 1.0f, 1.5f, 2.0f};
        const int et = pick(p[ketime], 9);
        f.eMix = pc(kemix); f.eTape = et == 8; f.eSamples = (et < 7 ? eb[et] * 60.0f / bpm : et == 7 ? 0.105f : 0.34f) * sr;
        f.eFb = pc(kefb); f.eTone = pc(ketone);
        f.rMix = pc(krmix); f.rSize = pc(krsize); f.rDamp = pc(krdamp); f.air = pc(kair);
        f.width = pc(kwidth); f.volume = dB(p[kvolume]);
    }

    void midi(const mpc::MidiEvent& e) {
        const int ch = e.channel();
        if (mpeIn.handle(e)) {                                           // MPE on: per-note bend, pressure and slide
            if (ch == band->master) { band->bend = mpeIn.masterBend(); band->zonePress = pressOn ? mpeIn.masterPressure() : 0.0f; }
            else voiceOf(ch);
            return;
        }
        if (e.isNoteOn()) { if (mpeOn) voiceOf(ch); band->noteOn(ch, e.note() & 127, float(e.velocity()) / 127.0f); return; }
        if (e.isNoteOff()) { band->noteOff(ch, e.note() & 127); return; }
        if (e.isPitchBend()) { band->bend = float(e.pitchBend()) / 8192.0f; return; }
        if (e.isAftertouch()) { band->touch[ch].press = float(e.data[1] & 127) / 127.0f; return; }
        if ((e.data[0] & 0xF0) == 0xA0) { band->touch[ch].press = float(e.data[2] & 127) / 127.0f; return; }
        if (!e.isController()) return;
        const int cc = e.controller(), v = e.controllerValue();
        if (cc == 1) { wheel = float(v) / 127.0f; wheelMoved = true; }
        else if (cc == 2) { if (mpeOn) band->zonePress = float(v) / 127.0f; else band->touch[ch].press = float(v) / 127.0f; }     // a breath controller is breath
        else if (cc == 64) band->setPedal(ch, v >= 64);
        else if (cc == 121) { band->bend = 0; band->zonePress = 0; band->touch[ch] = Touch{}; wheel = 0; wheelMoved = false; band->setPedal(ch, false); }
        else if (cc == 120 || cc == 123) { band->setPedal(ch, false); band->allOff(ch, cc == 120); }
    }
    void voiceOf(int ch) {
        Touch& t = band->touch[ch];
        t.bend = mpeIn.bendSemitones(ch); t.press = pressOn ? mpeIn.pressure(ch) : 0.0f; t.slide = slideOn ? mpeIn.slide(ch) * 2.0f - 1.0f : 0.0f;
        if (std::fabs(t.slide) < 0.01f) t.slide = 0;
    }

    // ---- the picture: the spot, the breath, and the fingers ----------------------------------------------------------
    static int fingers(int note) {
        // nine pearls: octave key, three for the left hand, G sharp, three for the right, low C. The usual sax fingering, simplified
        static const int f[12] = {0x1EF, 0x1FF, 0x0EE, 0x0FE, 0x06E, 0x02E, 0x04E, 0x00E, 0x01E, 0x006, 0x00A, 0x002};      // C .. B
        const int written = note, deg = ((written % 12) + 12) % 12;
        return f[deg] | (written >= 62 ? 1 : 0);
    }
    void show(int frames) {
        if (currentProgram() != program_) { program_ = currentProgram(); liveQuiet = int(2 * sr); }
        if (liveQuiet > 0) { liveQuiet -= frames; return; }
        if ((liveClock -= frames) <= 0) {
            liveClock = int(sr / 11);
            auto step = [&](int k, float x, int n) {                     // a little slack, so a picture does not flicker between two
                const float at = sat(x) * float(n - 1);
                if (std::fabs(at - float(shown[k])) > 0.62f) want[k] = int(at + 0.5f); else want[k] = shown[k];
            };
            step(0, band->pipeNow, kBends); step(1, band->reedNow, kBlades);
            want[2] = std::min(kAirs - 1, int(sat(band->airNow) * float(kAirs - 1) + 0.5f));
            const int held = band->noteNow >= 0 ? fingers(band->noteNow) : 0;
            for (int k = 0; k < kPearls; k++) want[3 + k] = held >> k & 1;
        }
        int left = 8;
        for (int j = 0; j < kLive && left > 0; j++) {
            const int k = nextShown;
            nextShown = (nextShown + 1) % kLive;
            const int n = k == 0 ? kBends : k == 1 ? kBlades : k == 2 ? kAirs : 2;
            const float value = float(want[k]) / float(n - 1);
            if (want[k] == shown[k] && std::fabs(get(kSound + k) - value) < 1e-3f) continue;
            shown[k] = want[k];
            set(kSound + k, value);
            notifyHostParameterChanged(kSound + k);
            left--;
        }
    }

  public:
    Saxz() : mpc::Plugin(infoForHost()), band(std::make_unique<Band>()), fx(std::make_unique<Fx>()) {
        std::vector<float> seed(Count);
        for (int j = 0; j < Count; j++) {
            auto d = descriptor(j);
            if (j >= kSound) d.automatable = false;
            addParam(d);
            seed[j] = d.def;
        }
        for (const auto& program : factoryBank) {
            std::vector<float> v = seed;
            for (int j = 0; j < program.count; j++) v[program.values[j].id] = program.values[j].value;
            addProgram(program.name, gclev::level(program.name, v));
        }
        band->reset(sr); fx->reset(sr);
        enableMpe();                                                     // after every parameter of our own. Press and Slide have fixed jobs
    }

    bool formatValue(int index, float value, std::string& out) override {
        if (index >= Count) return false;                                  // the MPE settings speak for themselves
        if (index >= kSound) { out.clear(); return true; }               // the picture: no text
        char b[32];
        const int n = whole(value);
        auto two = [&](const char* lo, const char* hi, const char* mid) {
            if (n == 0) out = mid; else { std::snprintf(b, sizeof b, "%s %d", n < 0 ? lo : hi, std::abs(n)); out = b; }
            return true;
        };
        auto ends = [&](const char* lo, const char* hi) {
            if (n <= 0) out = lo; else if (n >= 100) out = hi; else { std::snprintf(b, sizeof b, "%d %%", n); out = b; }
            return true;
        };
        switch (index) {
            case kpipe: return ends("Straight", "Flared");
            case kreed: return ends("Single", "Double");
            case ksize: {
                static const char* const v[] = {"Soprano", "Alto", "Tenor", "Baritone", "Bass"};
                out = v[std::min(4, std::max(0, int(value * 0.0499f)))]; return true;
            }
            case klip: return two("Loose", "Tight", "Even");
            case kbytouch: case kbykey: return two("Straight", "Flared", "Off");
            case kshift: return two("Bigger", "Smaller", "Stock");
            case kscoop: return two("Below", "Above", "Off");
            case kfall: return two("Down", "Up", "Off");
            case kswell: return two("Fade", "Grow", "Off");
            case kcurve: return two("Light", "Heavy", "Even");
            case kvtouch: return two("Down", "Up", "Off");
            case ktrans: std::snprintf(b, sizeof b, "%+d st", n); out = n ? b : "0 st"; return true;
            case kbend: case kglide: if (n == 0) { out = "Off"; return true; } break;
            case kvowel: {
                static const char* const v[] = {"A", "A-E", "E", "E-I", "I", "I-O", "O", "O-U", "U"};
                out = v[std::min(8, std::max(0, whole(value * 0.08f)))]; return true;
            }
            case klcut: case khcut:
                if (value >= 1000) std::snprintf(b, sizeof b, "%.1f kHz", value * 0.001f); else std::snprintf(b, sizeof b, "%d Hz", n);
                out = b; return true;
            default: break;
        }
        const char* u = unitOf[index];
        if (!*u) return false;
        out = param(index).display(value) + " " + u;                     // the MPC shows only this text, so the unit goes in it
        return true;
    }
    void prepare(double, int) override { reset(); }
    void reset() override { clear.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override {
        if (ctx.numOutputs < 1 || ctx.numFrames < 1) return;
        float p[Count];
        for (int j = 0; j < Count; j++) {
            const float x = get(j);
            p[j] = std::isfinite(x) ? x : param(j).def;
        }
        const float rate = ctx.sampleRate >= 16000 && ctx.sampleRate <= 192000 ? float(ctx.sampleRate) : 44100.0f;
        if (clear.exchange(false, std::memory_order_acq_rel) || sr != rate) {
            sr = rate;
            band->ctl.sr = sr;
            band->reset(sr); fx->reset(sr); mpeIn.reset();               // forgets, does not wipe: cheaper than an ordinary block
            tailL += lastL; tailR += lastR;
            wheel = 0; wheelMoved = false;
            liveQuiet = int(2 * sr); liveClock = 0;
            std::fill(shown, shown + kLive, 0); std::fill(want, want + kLive, 0);
        }
        const mpc::MpeSettings ms = mpe();
        const mpc::MpePerformance perf = mpePerformance();
        mpeIn.setSettings(ms);
        if (ms.enabled != mpeOn) {                                       // the channels mean something else now
            for (auto& t : band->touch) t = Touch{};
            band->bend = band->zonePress = 0;
            for (int ch = 0; ch < 16; ch++) band->setPedal(ch, false);
            mpeOn = ms.enabled;
        }
        pressOn = perf.pressOn; slideOn = perf.slideOn;
        band->mpe = mpeOn; band->master = ms.masterChannel();
        derive(p, ctx);
        int event = 0, done = 0;
        while (done < ctx.numFrames) {
            while (event < ctx.numMidiEvents && ctx.midi[event].sampleOffset <= done) midi(ctx.midi[event++]);
            int n = std::min(TICK, ctx.numFrames - done);
            if (event < ctx.numMidiEvents) n = std::min(n, std::max(1, ctx.midi[event].sampleOffset - done));
            float l[TICK], r[TICK];
            band->render(l, r, n);
            fx->process(set_, l, r, n, band->sounding > 0);
            for (int i = 0; i < n; i++) {
                ctx.outputs[0][done + i] = l[i];
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = r[i];
            }
            done += n;
        }
        while (event < ctx.numMidiEvents) midi(ctx.midi[event++]);
        if (tailL != 0 || tailR != 0) {
            const float fall = 1.0f - 1.0f / (0.004f * sr);
            for (int i = 0; i < ctx.numFrames; i++) {
                ctx.outputs[0][i] = clampf(ctx.outputs[0][i] + tailL, -1.0f, 1.0f);
                if (ctx.numOutputs > 1) ctx.outputs[1][i] = clampf(ctx.outputs[1][i] + tailR, -1.0f, 1.0f);
                tailL *= fall; tailR *= fall;
            }
            if (std::fabs(tailL) + std::fabs(tailR) < 1e-5f) tailL = tailR = 0;
        }
        lastL = ctx.outputs[0][ctx.numFrames - 1]; lastR = ctx.numOutputs > 1 ? ctx.outputs[1][ctx.numFrames - 1] : lastL;
        show(ctx.numFrames);
    }

    // for the probe
    Band& engine() { return *band; }
    Fx& effects() { return *fx; }
};
GC_PLUGIN_ENTRY(Saxz)
