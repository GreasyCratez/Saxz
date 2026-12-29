// GreasyCratez Saxz: the players. SPDX-License-Identifier: MIT. Copyright (c) 2026 GreasyCratez
//
// A key starts one to four players; each blows a tube of its own (src/sx_tube.h). A player turns touch, breath, lip, vibrato, growl
// and tongue into the few numbers the tube understands, every TICK samples. After the tubes, the horn's body: three resonances that
// follow the pad and Size. Nothing here allocates, locks or waits.
#pragma once
#include "sx_tube.h"
#include "sx_cal.h"

namespace sx {

constexpr int kTubes = 8;

struct Ctl {                                            // the parameters, 0..1 unless a unit is given
    float sr = 44100;
    float pipe = 1, reed = 0, size = 0.28f, lip = 0;    // lip -1..1
    float breath = 0.7f, wind = 0.18f, vib = 0.22f, growl = 0;
    float strength = 0.45f, opening = 0.5f, edge = 0.35f, buzz = 0, subtone = 0, over = 0, shine = 0.55f;
    float airTone = 0.5f, spit = 0, leak = 0.1f, byTouch = 0, byKey = 0, wander = 0, wrate = 0.25f;
    float ring = 0.6f, bright = 0.5f, crook = 0, taper = 0.4f, body = 0.55f, shift = 0, bell = 0.5f, mic = 0.65f;
    float clack = 0.18f, pop = 0.12f, sizeKey = 0.35f;
    float atk = 0.014f, dec = 0.4f, sus = 0.82f, rel = 0.09f, tongue = 0.45f, slap = 0, scoop = 0, fall = 0;     // seconds; scoop, fall -1..1
    float vrate = 5.2f, vdelay = 0.32f, flutter = 0, human = 0.3f, swell = 0; int vstyle = 0, gpitch = 0;
    float curve = 0, dyn = 0.6f, vtongue = 0.5f, glide = 0; int voices = 2, players = 1;
    float detune = 9, apart = 0.4f, tune = 0, bendRange = 2, spread = 0.15f; int trans = 0;
    float pressBreath = 0.6f, slideLip = 0.7f;
    float noteTrem = 0, tremHz = 5, tremShape = 0;
    float wVib = 0, wGrowl = 0, wBreath = 0, wPipe = 0, wReed = 0;        // what the mod wheel adds
};
struct Touch { float bend = 0, press = 0, slide = 0; };                   // semitones, 0..1, -1..1

// The breath a shape can take before it leaves its lowest register, found by sweeping the model (tests/sweep.cpp).
inline float curveAt(const float* y, float x) { static const float at[] = {0.08f, 0.11f, 0.14f, 0.18f, 0.25f, 0.333f, 0.5f}; int i = 0; while (i < 5 && x > at[i + 1]) ++i; return lerp(y[i], y[i + 1], sat((x - at[i]) / (at[i + 1] - at[i]))); }

struct Player {
    Tube tube;
    TubeSet set;
    int note = -1, ch = 0, who = 0;
    unsigned stamp = 0;
    bool on = false, down = false, held = false;
    float vel = 0.8f, env = 0, stage = 0, level = 0, age = 0, wait = 0;      // age: seconds since the start; wait: seconds until it starts
    float pitch = 60, target = 60, scoop = 0, drop = 0, det = 0, pan = 0, taste = 0;
    float vPhase = 0, gPhase = 0, fPhase = 0, tPhase = 0, slapE = 0, drift = 0, driftTo = 0, gust = 0, gustTo = 0; int driftClock = 0;
    float press = 0, slide = 0, bend = 0, gain = 0, gl = 0, gr = 0, lpk = 0.5f, lz = 0, lz2 = 0, nz = 0, nz2 = 0, energy = 0, spitE = 0;
    float pipeNow = 1, reedNow = 0, sizeNow = 0.28f, hz = 220; bool snap = true;
    int attack = 0;                                                            // 0 rising, 1 settling, 2 released

    bool free() const { return !on; }
    bool sounding() const { return on; }

    float strengthOf(const Ctl& c, float v) const                              // velocity -> how hard it is blown, 0..1
    {
        const float x = std::pow(clampf(v, 0.01f, 1.0f), std::exp2(1.3f * c.curve));
        return lerp(1.0f, 0.30f + 0.80f * x, c.dyn);
    }

    void start(const Ctl& c, int n, int channel, float velocity, unsigned st, int player, int of, float from, bool tie, const Touch& t, Rng& rng)
    {
        const bool fresh = !on;
        note = n; ch = channel; who = player; stamp = st; vel = velocity;
        target = (float)n;
        down = true; held = false; on = true;
        if (tie && !fresh) { attack = env < 0.3f ? 0 : 1; drop = 0; slur = 1; glideFrom = c.glide > 0 ? pitch : -1; return; }     // slurred: only the fingers move
        if (fresh)
        {
            tube.clear(c.sr); env = 0; bloom = 0; slur = 0; jp = ja = 0; lz = lz2 = nz = nz2 = 0; energy = 0; gain = gl = gr = 0; snap = true; slapE = 0;
            pitch = target; vPhase = rng.uni(); gPhase = rng.uni(); fPhase = rng.uni(); tPhase = 0.25f; drift = gust = 0; driftClock = 0;
            press = t.press; slide = t.slide; bend = t.bend;
        }
        else env *= 0.35f;                                                     // the tongue touches the reed for a moment
        if (from >= 0 && c.glide > 0) pitch = from;
        attack = 0; age = 0; drop = 0;
        scoop = c.scoop * (0.7f + 0.6f * rng.uni());
        const float side = of > 1 ? (float)player / (float)(of - 1) * 2 - 1 : 0.0f;
        det = side * c.detune * (of > 2 ? 1.0f : 0.8f) + (of > 1 ? rng.bi() * 0.25f * c.detune : 0.0f);
        pan = side * c.apart;
        taste = of > 1 ? side * 0.10f * c.apart : 0.0f;
        wait = of > 1 && player ? c.apart * c.apart * (0.01f + 0.06f * rng.uni()) : 0.0f;
        tonguePending = true;
    }
    float glideFrom = -1; bool tonguePending = false, popPending = false, quiet = false;

    void off(bool pedal)
    {
        if (pedal) { held = true; down = false; return; }
        down = held = false;
        attack = 2; popPending = true;
    }
    void kill() { on = false; down = held = false; note = -1; env = 0; energy = 0; gain = 0; }

    // ---- every TICK samples: what the player does ------------------------------------------------------------------------
    void plan(const Ctl& c, const Touch& t, float masterBend, float wanderX, float wanderY, int n, Rng& rng)
    {
        const float dt = (float)n / c.sr;
        age += dt;
        const float quick = std::min(1.0f, dt / 0.006f);
        press += (t.press - press) * std::min(1.0f, dt / 0.015f);
        slide += (t.slide - slide) * std::min(1.0f, dt / 0.012f);
        bend += (t.bend + masterBend * c.bendRange - bend) * quick;

        // a person is never quite steady
        if ((driftClock -= n) <= 0) { driftTo = rng.bi(); gustTo = rng.bi(); driftClock = (int)(c.sr * (0.06f + 0.16f * rng.uni())); }
        drift += (driftTo - drift) * std::min(1.0f, dt * 7); gust += (gustTo - gust) * std::min(1.0f, dt * 9);

        // no two cycles are alike: the reed trembles a little, in pitch and in loudness
        const float jk = std::min(1.0f, dt * 2 * kPi * 22.0f), js = std::sqrt((2 - jk) / jk);            // js keeps the size the same for any tick
        jp += jk * (rng.bi() - jp); ja += jk * (rng.bi() - ja);
        const float trembleP = jp * js * c.human * 0.14f, trembleA = 1 + ja * js * c.human * 0.16f;
        slur *= std::exp(-dt / 0.011f);

        // breath envelope
        const float goal = attack == 2 ? 0.0f : attack == 0 ? 1.0f : clampf(c.sus + c.swell * sat((age - 0.15f) * 0.45f), 0.02f, 1.25f);
        const float sax = pipeNow * (1 - reedNow);                       // recorded saxes take some 50 ms to speak
        const float secs = attack == 2 ? c.rel : attack == 0 ? c.atk + 0.05f * sax * std::min(1.0f, c.atk / 0.014f) : c.swell != 0 ? 0.25f + 0.3f * c.dec : c.dec;
        if (attack == 0) { env += dt / std::max(0.0015f, secs) * 1.05f; if (env >= 1) { env = 1; attack = 1; } }
        else env += (goal - env) * (1 - std::exp(-dt * (attack == 2 ? 3.2f : 2.2f) / std::max(0.002f, secs)));

        // the pad's spot for this note
        const float hard = (vel - 0.55f) * 1.6f, high = clampf((target - 62.0f) / 30.0f, -1.0f, 1.0f);
        const float slow = std::min(1.0f, dt / 0.02f), p = sat(c.pipe + c.byTouch * hard + c.byKey * high + c.wPipe + wanderX + taste), r = sat(c.reed + c.wReed + wanderY - taste);
        const float s = sat(c.size - c.sizeKey * high * 0.45f);
        if (snap) { pipeNow = p; reedNow = r; sizeNow = s; } else { pipeNow += (p - pipeNow) * slow; reedNow += (r - reedNow) * slow; sizeNow += (s - sizeNow) * slow; }

        // vibrato: jaw = pitch and colour, air = loudness, throat = quick and both
        const float vamt = sat(c.vib + c.wVib) * sat((age - c.vdelay) * 3.0f + (c.vdelay <= 0 ? 1.0f : 0.0f) + c.wVib * 2);
        vPhase += dt * c.vrate * (c.vstyle == 2 ? 1.35f : 1.0f) * (1 + 0.10f * c.human * drift); vPhase -= std::floor(vPhase);
        const float vo = sinT(vPhase) * vamt;
        const float vPitch = vo * (c.vstyle == 0 ? 0.48f : c.vstyle == 1 ? 0.05f : 0.22f), vAir = vo * (c.vstyle == 0 ? 0.10f : c.vstyle == 1 ? 0.42f : 0.30f);

        // pitch: glide, scoop, fall, bend, jaw, unsteadiness
        const float g = c.glide > 0 ? 1 - std::exp(-3.0f * dt / c.glide) : std::min(1.0f, dt / 0.0035f);
        pitch += (target - pitch) * g;
        scoop *= std::exp(-dt / 0.055f);
        if (attack == 2 && c.fall != 0) drop += (c.fall * 9.0f - drop) * (1 - std::exp(-dt * 1.6f / std::max(0.05f, c.rel)));
        const float lipNow = clampf(c.lip + c.slideLip * slide + 0.25f * vo * (c.vstyle != 1 ? 1.0f : 0.0f), -1.2f, 1.2f);
        const float semis = pitch + (float)c.trans + c.tune * 0.01f + det * 0.01f + bend + scoop * 2.2f + drop + vPitch + lipNow * 0.10f - 0.12f * c.subtone + c.human * 0.10f * drift + trembleP
                          - 0.30f * c.human * std::exp(-age / 0.028f);                      // the lip finds the note: it starts a few cents low
        hz = clampf(440.0f * std::exp2((semis - 69.0f) / 12.0f), 24.0f, 0.12f * c.sr);

        // how hard it blows now
        const float touch = strengthOf(c, vel);
        level = clampf((c.breath + c.wBreath * 0.8f) * touch + c.pressBreath * press * 0.75f + 0.10f * c.human * gust * c.breath, 0.0f, 1.3f);
        if (c.breath < 0.004f && c.wBreath < 0.004f && c.pressBreath * press < 0.01f) level = 0;

        // growl: a hum in the player's throat shakes the breath; flutter: a rolled r
        const float gr_ = sat(c.growl + c.wGrowl);
        static const float ratio[] = {0, 0.5f, 0.75f, 0.94387f, 1.4983f};
        const float humHz = c.gpitch == 0 ? 78.0f + 14.0f * drift : hz * ratio[c.gpitch];
        gPhase += dt * humHz; gPhase -= std::floor(gPhase); humInc = humHz / c.sr;
        growlNow = gr_;
        fPhase += dt * (23.0f + 3.0f * drift); fPhase -= std::floor(fPhase);
        const float fl = c.flutter * (0.5f + 0.5f * shape(3.0f * sinT(fPhase)));

        shapeTube(c, lipNow, level * (1 + vAir) * (1 - 0.35f * fl));

        // loudness: the model's own, evened out over the pad, then the touch
        const float cal = levelAt(pipeNow, reedNow, hz);
        const float loud = level <= 0 ? 0.0f : dB(lerp(-20.0f, 0.0f, std::pow(std::min(1.0f, level), 0.7f)) + 3.0f * std::max(0.0f, level - 1));
        const float e2 = env * env * (3 - 2 * std::min(1.0f, env));
        slapE *= std::exp(-dt / 0.10f);
        float to = std::max((attack == 2 ? env * env : e2) * loud, slapE) * cal * (1 - 0.75f * fl) * (1 + 0.5f * vAir) * (1 - 0.22f * c.subtone);
        if (c.noteTrem > 0) { tPhase += dt * c.tremHz; tPhase -= std::floor(tPhase); const float o = sinT(tPhase); to *= 1 - c.noteTrem * 0.92f * (0.5f + 0.5f * lerp(o, shape(o * 5), c.tremShape)); }
        const float pn = clampf(pan + c.spread * (target - 62) / 30.0f, -1.0f, 1.0f);
        to *= trembleA * (1 - 0.30f * slur);                          // between two slurred notes the fingers let a little air go
        gain = to; gl = std::sqrt(0.5f * (1 - pn) + 1e-6f) * 1.41421f; gr = std::sqrt(0.5f * (1 + pn) + 1e-6f) * 1.41421f;
        // the colour that follows the breath. It opens after the note has started, not with it, and moves with the vibrato
        const float full = std::max(level * (1 + 0.5f * vAir), std::min(0.75f, slapE));
        bloom += (std::min(1.0f, env * 1.02f) - bloom) * std::min(1.0f, dt / (0.012f + 0.07f * (1 - 0.6f * level)));
        const float open = 2100.0f * std::exp2(clampf(32.0f * c.shine * (full - 0.57f), -3.6f, 2.6f) - 4.0f * c.shine * (1 - bloom) - 0.8f * slur + 1.3f * lipNow - 2.0f * c.subtone + 1.2f * (c.bright - 0.5f) + 0.9f * reedNow * pipeNow) + 1.3f * hz;
        lpk = onePole(open, c.sr);
        const float wind = c.wind * (1 - 0.4f * pipeNow * (1 - reedNow));          // and hiss far less than our other pipes did
        airGain = (wind * wind * 0.55f + 0.05f * c.subtone) * (1 + 0.6f * slur) + 0.10f * std::sqrt(c.wind) * c.tongue * std::exp(-age / 0.016f);      // and a puff as the tongue lets go
        leakGain = c.leak * c.leak * 0.10f;
    }
    float bloom = 0, slur = 0, jp = 0, ja = 0;
    float humInc = 0, growlNow = 0, airGain = 0, leakGain = 0;

    // pad + lip + breath -> the tube's own numbers
    void shapeTube(const Ctl& c, float lipNow, float blow)
    {
        const float P = pipeNow, R = reedNow, sr = c.sr;
        // the cut: 1/2 for a straight pipe, near 1/7 for a sax, near 1/9 for an oboe; a real cone's missing tip does not shrink with
        // the note, so the cut grows with pitch
        const float narrow = lerp(0.142f, 0.115f, R), grow = std::pow(clampf(hz / 200.0f, 0.5f, 8.0f), 0.55f * c.taper + 0.12f);
        const float cone = clampf(narrow * grow, 0.09f, 0.5f);
        const float cut = 0.5f * std::pow(cone / 0.5f, P);
        static const float hi1[] = {0.385f, 0.395f, 0.415f, 0.450f, 0.495f, 0.52f, 0.86f}, lo1[] = {0.352f, 0.355f, 0.36f, 0.365f, 0.37f, 0.375f, 0.40f};
        static const float hi2[] = {0.455f, 0.465f, 0.475f, 0.49f, 0.54f, 0.56f, 0.90f}, lo2[] = {0.435f, 0.435f, 0.44f, 0.445f, 0.455f, 0.465f, 0.475f};
        const float lo = lerp(curveAt(lo1, cut), curveAt(lo2, cut), R), hi = lerp(curveAt(hi1, cut), curveAt(hi2, cut), R);
        const float hard = clampf(1.15f - 0.6f * c.strength + 0.12f, 0.7f, 1.3f);                    // a soft reed shuts sooner
        const float x = (0.10f + 0.90f * clampf(blow, 0.0f, 1.0f)) * hard;
        float g = lo + (hi - lo) * std::min(1.0f, x) + c.over * c.over * (0.75f * std::min(1.2f, blow + 0.2f));
        const float ramp = attack == 2 ? sat(env * 5.0f) : sat(age / 0.008f);          // the reed gets its breath at once; loudness follows the envelope
        if (attack != 2) g += 0.06f * std::exp(-age * hz / 3.0f);             // three cycles of a little more, so low notes speak at once
        g += 0.05f * R * P * sat((hz - 330.0f) / 330.0f);
        set.gamma = level <= 0 ? 0.0f : g * ramp * ramp * (3 - 2 * ramp);
        const float z1 = 0.50f, z2 = 0.62f;
        set.zeta = clampf(lerp(z1, z2, R) * std::exp2(1.1f * (c.opening - 0.5f) - 0.28f * lipNow - 0.35f * c.subtone), 0.2f, 1.1f) * (level <= 0 ? 0.3f : 1.0f);       // no breath: the lips hold the reed nearly shut
        set.throat = 6.0f * R;
        const float fr = lerp(2300.0f, 3300.0f, R) * std::exp2(0.45f * lipNow + 0.5f * (c.strength - 0.45f));
        set.reedW = 2 * std::sin(kPi * std::min(fr, 0.16f * sr) / sr);
        set.reedQ = clampf(lerp(1.15f, 0.12f, std::pow(c.edge, 0.7f)) * (1 - 0.25f * lipNow), 0.06f, 1.4f);
        const float fc = std::exp2(2.6f * (c.bright - 0.5f) + 0.5f * lipNow - 0.9f * c.subtone + 0.35f * R) * 3000.0f + 3.0f * hz;
        set.lp = onePole(std::min(fc, 0.42f * sr), sr);
        set.loss = lerp(0.86f, 0.985f, c.ring);
        set.air = (0.55f * c.wind * (1 - 0.4f * P * (1 - R)) + 0.35f * c.subtone) * lerp(1.0f, 0.42f, P);      // the reed's own air is heard directly in a flared pipe (fill), so it needs less hiss
        set.mic = c.mic;
        set.fill = 2.0f * P;                                          // a straight pipe has no holes to fill, only the missing even ones it should miss
        set.cut = cut;
        set.crook = c.crook;
        const float raw = sr / hz;
        const float soft = clampf((0.7f - blow) * 2.5f, 0.0f, 1.0f), firm = clampf((blow - 0.7f) / 0.3f, 0.0f, 1.0f);      // the table was made at 70 %; softer and harder pull a little
        set.period = raw - ((offsetAt(P, R, hz) + soft * softAt(P, R, hz) + firm * firmAt(P, R, hz)) * sr / 44100.0f) - reedLag(set) - 1.9f * (0.7f - std::min(1.1f, blow)) * (1 - 0.5f * R) * std::pow(1 - sat(4 * P), 1.3f) * sr / 44100.0f;      // softly blown it would sag
    }
    // the reed answers a little late, and that would make the note flat
    static float reedLag(const TubeSet& s) { return s.zeta * (0.9f + 0.85f * s.reedQ / s.reedW); }

    void render(const Ctl& c, const Touch& t, float masterBend, float wx, float wy, float* L, float* R, int n, Rng& rng)
    {
        if (wait > 0) { wait -= (float)n / c.sr; if (wait > 0) { return; } }
        const float g0 = gain, k0 = lpk;
        if (glideFrom >= 0) { glideFrom = -1; }
        plan(c, t, masterBend, wx, wy, n, rng);
        if (snap) { TubeSet s0 = set; s0.gamma = 0; tube.jump(s0); snap = false; }
        if (tonguePending)
        {
            tonguePending = false;
            const float hit = c.tongue * lerp(1.0f, 0.25f + 1.0f * vel, c.vtongue);
            tube.tongue(set, level > 0 ? -0.65f - 0.75f * hit : 0.0f);                  // a pull, not a push: the wave a settled note has
            if (c.slap > 0.003f) { tube.tongue(set, -0.8f - 2.0f * c.slap); slapE = c.slap * lerp(1.0f, 0.2f + 0.9f * vel, c.dyn) * 5.0f; }
            else if (level <= 0) popPending = true;
            quiet = level <= 0;
        }
        else if (quiet && level > 0.004f) { tube.tongue(set, -0.9f); quiet = false; }          // breath arrives by hand: the reed needs its first push
        if (level <= 0) quiet = true;
        if (popPending) { popPending = false; if (c.pop > 0.003f) { tube.tongue(set, 0.9f); slapE = std::max(slapE, c.pop * c.pop * 1.2f); } }
        float x[TICK];
        // the hum goes into the breath, sample by sample
        const float gd = growlNow * growlNow * 0.30f + growlNow * 0.06f;
        tube.shake = gd * set.gamma; tube.shPhase = gPhase; tube.shInc = humInc;
        tube.run(set, x, n, rng);
        const float sg = (gain - g0) / (float)n, sk = (lpk - k0) / (float)n;
        float g = g0, k = k0, e = 0;
        const float ak = onePole(700.0f * std::exp2(3.4f * c.airTone), c.sr), ah = onePole(220.0f * std::exp2(2.2f * c.airTone), c.sr);
        const float airOut = airGain * (attack == 2 ? env : 1.0f) * std::sqrt(std::max(0.0f, level)) * sat(age * 60) , leak = leakGain * (level > 0 ? 1.0f : 0.0f) * sat(age * 200) * sat(1.4f * env + (attack == 0 ? 0.6f : 0.0f));
        const float bz = c.buzz, bpre = 1 + 5 * bz, bpost = 1 / (1 + 1.6f * bz), growlAm = growlNow * 0.55f;
        float gp = gPhase;
        const float steep = 0.35f * (1 - pipeNow);                            // a flared pipe full of holes lets the top go: two poles, a straight one nearly one
        for (int i = 0; i < n; ++i)
        {
            g += sg; k += sk;
            float v = x[i];
            if (bz > 0.003f)                                                  // the tip slaps shut: one side of the wave goes flat
            {
                const float q = v * bpre;
                v = (q < -0.35f ? -0.35f + (q + 0.35f) * (1 - 0.95f * bz) : q) * bpost;
                bdc += 0.003f * (v - bdc); v -= bdc;
            }
            if (growlAm > 0.003f) { gp += humInc; gp -= gp >= 1 ? 1.0f : 0.0f; const float q = 4 * std::fabs(gp - 0.5f) - 1; v *= 1 - growlAm * (0.5f + 0.5f * q); }
            const float w = rng.bi();
            nz += ak * (w - nz); nz2 += ah * (nz - nz2);
            const float hiss = nz - nz2;
            if (c.spit > 0.003f)
            {
                if (rng.uni() < c.spit * 45.0f / c.sr) spitE = rng.uni();
                spitE *= 0.9985f; v += v * hiss * spitE * 7.0f * c.spit; v *= 1 - 0.5f * spitE * c.spit;
            }
            lz += k * (v - lz); lz2 += std::min(1.0f, steep + (1.7f - 1.05f * steep / 0.35f) * k) * (lz - lz2);
            const float y = (lz2 + hiss * airOut * (0.5f + 1.2f * std::fabs(tube.flow) * 3.0f)) * g + hiss * leak;
            e += y * y;
            L[i] += y * gl; R[i] += y * gr;
        }
        energy += (e / (float)n - energy) * 0.05f;
        if (attack == 2 && env < 0.004f && slapE < 0.002f && energy < 1e-9f) kill();
        if (attack == 2 && env < 1e-5f && slapE < 1e-4f) kill();
    }
    float bdc = 0;
};

// Keys and pads: a clack is a tick of noise through two little resonances, different for every key
struct Clack {
    float a1[2] = {}, a2[2] = {}, z1[2] = {}, z2[2] = {}, hit = 0, k = 0.9f;
    void strike(int note, float amount, bool up, float sr, Rng& rng)
    {
        const float h = 0.5f + 0.5f * sinT((float)(note * 37 % 64) / 64.0f);
        const float f[2] = { (up ? 520.0f : 390.0f) * (1 + 0.5f * h), (up ? 2100.0f : 1500.0f) * (1 + 0.6f * h) }, d[2] = { 0.010f, 0.005f };
        for (int j = 0; j < 2; ++j) { const float r = std::exp(-1 / (d[j] * sr)); a1[j] = 2 * r * std::cos(2 * kPi * f[j] / sr); a2[j] = -r * r; }
        hit += amount * (0.7f + 0.6f * rng.uni()); k = std::exp(-1 / (0.0013f * sr));
    }
    void run(float* L, float* R, int n, Rng& rng)
    {
        if (hit < 1e-6f && std::fabs(z1[0]) + std::fabs(z1[1]) < 1e-7f) { hit = 0; return; }
        for (int i = 0; i < n; ++i)
        {
            const float x = hit * rng.bi(); hit *= k;
            float s = 0;
            for (int j = 0; j < 2; ++j) { const float y = x * (j ? 0.10f : 0.07f) + a1[j] * z1[j] + a2[j] * z2[j]; z2[j] = z1[j]; z1[j] = y; s += y; }
            L[i] += s; R[i] += s;
        }
    }
    void clear() { hit = 0; z1[0] = z1[1] = z2[0] = z2[1] = 0; }
};

constexpr float kSaxTrim = 10.0f;
struct Horn {                                             // the body all players share
    Biquad f[3][2]; float seen[6] = {}, bz[2] = {}, hz_[2] = {}, bk = 0, trim = 1; bool first = true;
    void clear() { for (auto& p : f) for (auto& b : p) b.clear(); bz[0] = bz[1] = hz_[0] = hz_[1] = 0; first = true; }
    void run(const Ctl& c, float P, float R, float S, float* L, float* Rr, int n)
    {
        const float key[6] = {P, R, S, c.body, c.shift, c.bell};
        bool same = !first;
        for (int i = 0; i < 6; ++i) same = same && std::fabs(key[i] - seen[i]) < 0.004f;
        if (!same)
        {
            // the voice of each corner: frequency, sharpness, decibels.  Straight single, flared single, straight double, flared double
            static const float form[4][3][3] = {
                { { 1150, 0.9f, 4.0f }, { 1950, 1.6f, -4.0f }, { 3500, 1.3f, 5.0f } },
                { { 430, 0.84f, 17.2f }, { 1608, 3.5f, 8.6f }, { 2931, 1.5f, 11.0f } },      // the sax: fitted to recordings (tools/compare.py)
                { { 520, 1.2f, 6.5f }, { 1250, 1.5f, 6.0f }, { 2600, 1.2f, -3.0f } },
                { { 1080, 1.7f, 9.0f }, { 2900, 1.8f, 7.5f }, { 4600, 1.5f, 2.0f } } };
            const float w[4] = { (1 - P) * (1 - R), P * (1 - R), (1 - P) * R, P * R };
            const float scale = std::exp2(0.45f - 1.75f * S + 0.9f * c.shift);
            for (int k = 0; k < 3; ++k)
            {
                float hz = 0, q = 0, g = 0;
                for (int j = 0; j < 4; ++j) { hz += w[j] * std::log(form[j][k][0]); q += w[j] * form[j][k][1]; g += w[j] * form[j][k][2]; }
                f[k][0].peak(clampf(std::exp(hz) * scale, 60, 0.4f * c.sr), q, clampf(g * c.body * 1.9f, -22.0f, 22.0f), c.sr);
                f[k][1].same(f[k][0]);
            }
            bk = onePole(2400.0f * scale, c.sr);
            trim = dB(-kSaxTrim * w[1] * std::min(1.0f, c.body * 1.9f));                // the sax's peaks are tall: give the level back
            for (int i = 0; i < 6; ++i) seen[i] = key[i];
            first = false;
        }
        const float bg = (c.bell - 0.5f) * (c.bell > 0.5f ? 2.6f : 1.5f), lk = onePole(150.0f, c.sr), lg = (0.5f - c.bell) * 0.5f;
        float* x[2] = {L, Rr};
        for (int m = 0; m < 2; ++m)
            for (int i = 0; i < n; ++i)
            {
                float v = x[m][i];
                for (int k = 0; k < 3; ++k) v = f[k][m].run(v);
                bz[m] += bk * (v - bz[m]); hz_[m] += lk * (v - hz_[m]);
                x[m][i] = (v + bg * (v - bz[m]) + lg * hz_[m]) * trim;
            }
    }
};

struct Band {
    Ctl ctl;
    Player player[kTubes];
    Horn horn;
    Clack clack;
    Rng rng;
    Touch touch[16];                                       // each channel's own bend, pressure and slide (MPE), or the channel's pressure
    bool mpe = false;
    int master = 0;
    float bend = 0, zonePress = 0;                         // the wheel's bend, the whole zone's pressure
    bool pedal[16] = {};
    int sounding = 0;
    unsigned stamp = 0;
    int stackNote[24] = {}, stackCh[24] = {}, stackN = 0; float stackVel[24] = {};
    float last = -1, wx = 0, wy = 0, p1 = 0.13f, p2 = 0.57f;
    float pipeNow = 1, reedNow = 0, sizeNow = 0.28f, airNow = 0; int noteNow = -1;

    void reset(float)
    {
        for (auto& p : player) { p.kill(); }                              // a note clears its own pipe when it starts
       
        horn.clear(); clack.clear();
        for (auto& t : touch) t = Touch{};
        std::memset(pedal, 0, sizeof pedal);
        bend = zonePress = 0; sounding = 0; stackN = 0; last = -1; airNow = 0; noteNow = -1; wx = wy = 0; stamp = 0;
        rng.s = 0x2545F491u;
    }
    int notes() const { return std::max(1, std::min(kTubes / ctl.players, 6)); }                 // how many keys can sound
    Touch touchOf(int ch) const { Touch t = touch[ch]; t.press = std::max(t.press, zonePress); return t; }

    void begin(int ch, int n, float v, float from, bool tie)
    {
        const int of = std::max(1, std::min(4, ctl.players));
        ++stamp;
        if (ctl.voices != 2) { for (int w = 0; w < of; ++w) player[w].start(ctl, n, ch, v, stamp, w, of, from, tie, touchOf(ch), rng); for (int w = of; w < kTubes; ++w) if (player[w].on && player[w].attack != 2) player[w].off(false); return; }
        // the key's group of tubes: the one that already plays it, else free ones, else the quietest released, else the oldest
        const int groups = notes();
        int best = -1; float score = -1;
        for (int g = 0; g < groups; ++g)
        {
            const Player& p = player[g * of];
            float s = 0;
            if (p.on && p.note == n && p.ch == ch) s = 4e9f;
            else if (!anyOn(g, of)) s = 3e9f - (float)g;
            else if (p.attack == 2) s = 2e9f - p.energy * 1e6f;
            else s = (float)std::min(1000000u, stamp - p.stamp);
            if (s > score) { score = s; best = g; }
        }
        for (int w = 0; w < of; ++w) player[best * of + w].start(ctl, n, ch, v, stamp, w, of, from, false, touchOf(ch), rng);
        for (int w = groups * of; w < kTubes; ++w) if (player[w].on && player[w].attack != 2) player[w].off(false);
    }
    bool anyOn(int g, int of) const { for (int w = 0; w < of; ++w) if (player[g * of + w].on) return true; return false; }

    void noteOn(int ch, int n, float v)
    {
        const bool solo = ctl.voices != 2;
        const float from = ctl.glide > 0 ? last : -1;
        if (ctl.clack > 0.003f) clack.strike(n, ctl.clack * ctl.clack * (0.4f + 0.8f * v) * 0.8f, false, ctl.sr, rng);
        if (solo)
        {
            drop(ch, n);
            if (stackN == 24) { for (int i = 1; i < 24; ++i) move(i - 1, i); --stackN; }
            stackNote[stackN] = n; stackCh[stackN] = ch; stackVel[stackN++] = v;
        }
        const bool tie = ctl.voices == 1 && player[0].on && (player[0].down || player[0].held) && player[0].attack != 2;
        begin(ch, n, v, from, tie);
        last = (float)n; noteNow = n;
    }
    void move(int a, int b) { stackNote[a] = stackNote[b]; stackCh[a] = stackCh[b]; stackVel[a] = stackVel[b]; }
    bool drop(int ch, int n)
    {
        for (int i = 0; i < stackN; ++i) if (stackNote[i] == n && (!mpe || stackCh[i] == ch)) { for (int j = i; j + 1 < stackN; ++j) move(j, j + 1); --stackN; return true; }
        return false;
    }
    bool pedalOf(int ch) const { return pedal[mpe ? master : ch]; }
    void noteOff(int ch, int n)
    {
        bool hit = false;
        if (ctl.voices != 2)
        {
            drop(ch, n);
            if (player[0].on && player[0].note == n && player[0].down)
            {
                hit = true;
                if (stackN > 0) { const int k = stackN - 1; begin(stackCh[k], stackNote[k], stackVel[k], ctl.glide > 0 ? last : -1.0f, true); last = (float)stackNote[k]; noteNow = stackNote[k]; }
                else for (auto& p : player) if (p.on && p.down) p.off(pedalOf(ch));
            }
        }
        else for (auto& p : player) if (p.on && p.down && p.note == n && (!mpe || p.ch == ch)) { p.off(pedalOf(ch)); hit = true; }
        if (hit && ctl.clack > 0.003f) clack.strike(n + 5, ctl.clack * ctl.clack * 0.45f, true, ctl.sr, rng);
    }
    void setPedal(int ch, bool on)
    {
        const bool was = pedal[ch];
        pedal[ch] = on;
        if (was && !on) for (auto& p : player) if (p.on && p.held && (mpe || p.ch == ch)) p.off(false);
    }
    void allOff(int ch, bool now)
    {
        stackN = 0;
        for (auto& p : player) if (p.on && (mpe || p.ch == ch)) { if (now) p.kill(); else p.off(false); }
    }
    void render(float* L, float* R, int n)
    {
        std::memset(L, 0, sizeof(float) * (size_t)n); std::memset(R, 0, sizeof(float) * (size_t)n);
        const float dt = (float)n / ctl.sr;
        p1 += dt * ctl.wrate; p1 -= std::floor(p1); p2 += dt * ctl.wrate * 0.7236f; p2 -= std::floor(p2);
        const float wa = ctl.wander * 0.5f;
        wx = wa * (0.7f * sinT(p1) + 0.3f * sinT(2.3f * p2)); wy = wa * (0.7f * sinT(p2) + 0.3f * sinT(1.9f * p1 + 0.2f));
        sounding = 0;
        const Player* lead = nullptr;
        float air = 0;
        for (auto& p : player)
        {
            if (!p.on) continue;
            ++sounding;
            p.render(ctl, touchOf(p.ch), bend, wx, wy, L, R, n, rng);
            if (p.on) { air = std::max(air, p.env * std::min(1.0f, p.level)); if (!lead || p.stamp > lead->stamp) lead = &p; }
        }
        const float k = std::min(1.0f, dt / 0.03f);
        const float tp = lead ? lead->pipeNow : sat(ctl.pipe + ctl.wPipe + wx), tr = lead ? lead->reedNow : sat(ctl.reed + ctl.wReed + wy), ts = lead ? lead->sizeNow : ctl.size;
        if (horn.first) { pipeNow = tp; reedNow = tr; sizeNow = ts; }
        pipeNow += k * (tp - pipeNow); reedNow += k * (tr - reedNow); sizeNow += k * (ts - sizeNow);
        airNow += (air - airNow) * std::min(1.0f, dt / 0.05f);
        if (!lead) noteNow = -1; else noteNow = lead->attack == 2 ? -1 : lead->note;
        clack.run(L, R, n, rng);
        horn.run(ctl, pipeNow, reedNow, sizeNow, L, R, n);
    }
};

}  // namespace sx
