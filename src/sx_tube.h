// GreasyCratez Saxz: one reed on one pipe. SPDX-License-Identifier: MIT. Copyright (c) 2026 GreasyCratez
//
// The pipe is a loop as long as one cycle of the note, cut in two at the reed: a short part and a long part, both turning the wave
// over at their far ends (like a string cut in two by a bow). Where the cut is decides what the pipe is:
//   half way            only odd harmonics: a straight pipe, the clarinet
//   nearer the end      all harmonics but every (1/cut)th: a flared pipe. About 1/7 is a sax, 1/11 an oboe
// so turning Pipe slides the cut, and the note keeps its pitch while it changes. (The analogy is in the literature on
// "cylindrical saxophones", Ollivier, Dalmont and Kergomard 2004; the code is ours.)
//
// The reed is a small spring that the breath pushes shut. The air through its slit follows Bernoulli (the root of the pressure
// difference), solved exactly each sample. A double reed adds the loss in its own narrow throat, and a higher, sharper spring.
#pragma once
#include "sx_dsp.h"

namespace sx {

struct TubeSet {                    // worked out every TICK samples
    float period = 100;             // samples in one cycle
    float cut = 0.14f;              // 0.5 .. 0.06
    float gamma = 0;                // breath against the pressure that shuts the reed; it speaks from about 0.35
    float zeta = 0.4f;              // how much air the slit lets through
    float throat = 0;               // loss in a double reed's throat
    float reedW = 0.3f, reedQ = 0.5f;   // the reed's own spring: frequency coefficient, damping
    float loss = 0.95f, lp = 0.6f;  // what the far end gives back: gain, one-pole coefficient
    float air = 0;                  // noise in the breath
    float crook = 0;                // 0..1: the registers disagree
    float mic = 0.6f;               // 0 inside the mouthpiece .. 1 out of the bell
    float fill = 0;                 // how much of the reed's own air is heard: it has the overtones the cut takes out of the pipe
};

struct Tube {
    static constexpr int NA = 8192, NB = 4096;
    float a[NA] = {}, b[NB] = {};   // the long part, the short part
    int w = 0;
    float lpz = 0, x = 0, v = 0, prev = 0, hp = 0, hx = 0, nz = 0;
    float dA = 80, dB = 14, gam = 0, zet = 0.4f, lpc = 0.6f;
    float pulse = 0; int pulseLeft = 0;
    float shake = 0, shPhase = 0, shInc = 0;      // growl: a hum on the breath
    float sz = 0, cz = 0;           // Crooked: an all-pass in the long part
    float flow = 0;                 // for the picture and the air noise

    // A new note needs silence only as far back as the pipe can ever read (24 Hz), not the whole buffer
    void clear(float sr)
    {
        const int span = (int)(sr / 24.0f) + 64, na = std::min(NA - 1, span), nb = std::min(NB - 1, span);
        a[0] = b[0] = 0; std::memset(a + NA - na, 0, sizeof(float) * (size_t)na); std::memset(b + NB - nb, 0, sizeof(float) * (size_t)nb); w = 0; lpz = x = v = prev = hp = hx = nz = flow = cz = sz = 0; gam = 0; pulseLeft = 0;
    }
    void jump(const TubeSet& s) { split(s, dA, dB); gam = s.gamma; zet = s.zeta; lpc = s.lp; }
    // the tongue leaves the reed: one push as long as the reed stays shut in a cycle, so the note starts in its lowest register
    void tongue(const TubeSet& s, float amount) { pulse = amount; pulseLeft = std::max(2, (int)(s.cut * s.period)); }
    static void split(const TubeSet& s, float& la, float& lb)
    {
        lb = std::max(1.2f, s.cut * s.period - 0.389f);
        // the low-pass at the far end holds the wave back a little: take that out of the long part
        const float lag = (1 - s.lp) / s.lp;
        const float ap = -0.72f * s.crook;                       // the all-pass's own delay, near the bottom
        la = clampf(s.period - lb - 0.389f - lag - (s.crook > 0.003f ? (1 - ap) / (1 + ap) - 0.0f : 0.0f), 2.2f, NA - 8);
        lb = std::min(lb, (float)NB - 8);
    }
    void run(const TubeSet& s, float* out, int n, Rng& rng)
    {
        float ta, tb; split(s, ta, tb);
        const float k = 1.0f / (float)n, sa = (ta - dA) * k, sb = (tb - dB) * k, sg = (s.gamma - gam) * k, sq = (s.zeta - zet) * k, sl = (s.lp - lpc) * k;
        const float nk = 0.35f, ap = -0.72f * s.crook; const bool crooked = s.crook > 0.003f;
        float sp = shPhase;
        for (int i = 0; i < n; ++i)
        {
            dA += sa; dB += sb; gam += sg; zet += sq; lpc += sl;
            float ea = hermite(a, NA - 1, w, dA - 1); const float eb = hermite(b, NB - 1, w, dB - 1);
            if (crooked) { const float y = ap * ea + cz; cz = ea - ap * y; ea = y; }
            lpz += lpc * (ea - lpz);
            sz += 0.72f * (eb - sz);                                // the short end is a real thing too: it blurs what the cut takes out
            const float ra = -s.loss * lpz, rb = -0.985f * sz;
            const float ph = ra + rb;                              // what comes back to the reed
            nz += nk * (rng.bi() - nz);
            float g = gam + s.air * nz * (0.25f + 2.0f * std::fabs(flow));
            if (shake > 0) { sp += shInc; sp -= sp >= 1 ? 1.0f : 0.0f; g += shake * (4 * std::fabs(sp - 0.5f) - 1); }
            if (pulseLeft > 0) { g += pulse; --pulseLeft; }
            // the reed: a spring pushed by the pressure across it (last sample's), open by 1 at rest, shut at 0
            const float dp = prev - g;
            v += s.reedW * (dp - x - s.reedQ * v); x += s.reedW * v;
            float h = 1.0f + x; h = h > 0 ? h : 0;
            float W = zet * h;
            W = W / std::sqrt(1.0f + s.throat * W * W);
            const float d = g - ph, ad = std::fabs(d), W2 = W * W;
            float u = 0.5f * W * (std::sqrt(W2 + 4.0f * ad) - W);
            if (d < 0) u = -u;
            const float p = ph + u;
            prev = p; flow = u;
            w = (w + 1);
            a[w & (NA - 1)] = rb + u;
            b[w & (NB - 1)] = ra + u;
            // out of the bell comes what the far end does not give back
            const float bell = ea - lpz + 0.12f * ea;
            const float m = s.mic * bell * 1.6f + (1 - s.mic) * p + s.fill * u;
            hx += 0.004f * (m - hx);
            out[i] = m - hx;
        }
    }
};

}  // namespace sx
