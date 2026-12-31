# GreasyCratez Saxz 0.3.1

![Saxz](docs/screenshots/saxz.png)

Standalone instrument • own skin • MPE • version 0.2.0, 28 December 2026

A saxophone for Akai MPC standalones that is also a clarinet, an oboe, a duduk and everything between them.

**One reed, one pipe, one pad.** Every note is a modelled reed blown on a modelled pipe; nothing is sampled. Woodwinds differ in two
big ways, so the pad on the first page has two directions:

| | straight pipe (Pipe 0) | flared pipe (Pipe 100) |
|---|---|---|
| **double reed (Reed 100)** | duduk | oboe, bassoon |
| **single reed (Reed 0)** | clarinet | saxophone |

The middle is one odd horn, not four sounds faded together. Pipe can also follow your touch (**By Touch**), the keyboard (**By Key**), the mod
wheel, or stroll about by itself (**Wander**). **Size** goes from soprano to bass without changing the pitch.

The picture is live: the horn bends and turns from black wood to brass as the spot moves, the reed changes, the breath glows at its tip,
and nine pearl keys light with a (simplified) sax fingering of the note you play.

## Status (honest)

- **Tested on an MPC Key 61 (MPC OS 3.11.0.12).** The figures below were measured on a PC on 2026-12-28.
- **Checks that pass**: engine probe (225 of 225 test notes speak, 9 ms on average and 70 ms at worst; pitch 2.4 cents off on average and 22 at worst, the
  worst ones high and part way along the pad; the pad's loudness even within about 1.5 dB; every sound knob changes the sound; MPE bend, press and slide;
  release and pedal; a random stress run), the same probe under address and undefined-behaviour sanitizers, SDK validator 0 errors / 0 warnings, host simulator
  29 passed / 0 warnings / 0 failures, preset report, logo check, native + arm32 + arm64 builds, all pages looked at in previews.
- **The model is simplified.** Its behaviour follows published work on reed instruments. The sax corner's body and attack were matched by measurement to the
  alto and tenor recordings of [MTG.SoloSax](https://github.com/sfzinstruments/MTG.SoloSax) (Music Technology Group, CC BY 4.0; no samples are in the plugin). The other
  corners were tuned by measurement and judgement, not against recordings. A real sax player will hear differences.
- The 50 programs were written from how the engine works and **levelled by measurement.** Expect some to want
  tuning to taste. `python tools/build_all.py --wav` writes one WAV per program to `build/demo/`.
- CPU on the PC: one key about 0.9 % of one core, four keys 1.8 %, eight players and every effect 5.0 %. The MPC is several times slower and no
  hardware figure is claimed. If the meter climbs, turn **Players** down first: each player is another whole pipe.

## Pages

| Key | Page | What is on it |
|---|---|---|
| 1 | **PLAY** | The horn, the pearls and the pad. HORN: Pipe, Reed, Size, Lip. BREATH: Breath, Air, Vibrato, Growl. FINISH: Drive, Chorus, Echo, Room |
| 1 again | **MPE** | MPE on / off, zone, channels, bend range, Press and Slide |
| 2 | **REED** | REED: Strength, Opening, Edge, Buzz. LIP: Grip, Subtone, Overblow, Blow Bright. AIR: Amount, Tone, Spit, Leak. MOVING: By Touch, By Key, Wander, Wander Rate |
| 2 again | **HORN** | PIPE: Bore Ring, Tone Holes, Crooked, Taper Track. BELL: Body, Body Shift, Bell, Mic. KEYWORK: Key Clack, Pad Pop, Size By Key |
| 3 | **PLAYER** | ATTACK: Attack, Tongue, Slap, Scoop. SHAPE: Decay, Hold, Release, Fall. VIBRATO: Rate, Wait, By (Jaw, Air, Throat), Tongue Roll. GROWL: Amount, Note, Human, Swell |
| 3 again | **KEYS** | TOUCH, PLAYERS (Solo / Legato / Poly, one to four players, Detune, Apart), TUNING, CONTROL (Press Breath, Slide Lip, Mod Wheel) |
| 4 | **AMP** | Amp model, Drive, Bass, High; Grit in three bands and Squeeze; Wah; Talk (vowels) |
| 5 | **MOTION** | Tremolo, Chorus, Phaser, tempo sync, wah before or after the amp |
| 6 | **LO-FI** | Amount and cuts, TAPE, RECORD, SAMPLER |
| 6 again | **SPACE** | Echo (in time with the MPC), Room, Volume, Width |

Every page is laid out in vertical columns of four for the Q-Links.

## Playing it

- **Voices on Legato** is the way to play a solo: tied notes move only the fingers, new ones are tongued.
- **Press** a held key to blow harder. With MPE each finger has its own breath, and **Slide** is that finger's lip: loose and dark to tight and bright.
- **Subtone** with low Breath is the soft late-night sound. **Growl** hums into the horn; Growl Note picks what is hummed.
- **Slap** needs no breath. Breath at 0 leaves only the slap, the pad pops and the key clacks: a small percussion kit.
- **Overblow** pushes past what the pipe can take, so it jumps, splits and squeals. It is meant to be unruly.
- For a bass sax, set Size to Bass and Transpose to -24. Size is the horn, not the pitch.
- A breath controller on CC 2 works, as do sustain pedal, pitch bend and mod wheel.

## Not in this version

No arpeggiator, no user samples, no real fingerings to pick (the pearls are a picture), no desktop (MPC software) layout of its own (the desktop shows the
touch pages), no hardware-controller CC map.

## Install

Copy the folder `GreasyCratez - VST - Saxz` into a `VST2 Plugins` folder on a drive of your MPC. The MPC needs MPC OS 3.10.1 or later, and External plugins
switched on: Preferences → Enhancements (Beta) → Enable Enhancements and External Plugin Support. It is an instrument, so it does not run on the MPC Sample.

## Building

`python tools/build_all.py` from this folder (inside the MPC Plugin SDK at `plugins/Saxz`): parameter contract, factory bank, engine probe, native build, skin,
logo check, tile, arm32 + arm64, host simulator, preset report, previews, zip. After a change to the pipe or the reed run `python tools/calibrate.py` first: it
tunes and levels the pad. The plates and the horn in `tools/chassis/` are baked art (Blender 5.x): `python tools/panel_paint.py`, then
`blender -b -P tools/render_plates.py -- --all`; `blender -b -P tools/render_horn.py -- --all`, then `python tools/render_horn.py`. The normal build never runs Blender.

All DSP is our own; no code, tables or samples from anyone else.

## Changes

- **0.3.1**: factory preset volumes evened out, so this plugin matches the other GreasyCratez instruments. Saved projects keep their volume. Tested on the MPC Key 61 (MPC OS 3.11.0.12).
- **0.3.0** (2026-12-28):
  - The saxophone corner of the pad is voiced against recordings of alto and tenor saxes: the body's three resonances are fitted to them, the note
    takes about 50 ms to speak instead of 13 to 27, and there is less breath hiss. Sax presets sound different. Measured on a PC; tested on an MPC Key 61.
- **0.2.0** (2026-12-28):
  - Flipping quickly through presets no longer loads the audio thread or floods the MPC with knob updates. This is the likely cause of the freeze
    in [issue 1](https://github.com/GreasyCratez/Saxz/issues/1) (MPC Live II); it was not reproduced on an MPC. A preset change no longer clicks.
  - The sound of the pipe and reed is reworked: the holes in the overtones that followed each note are mostly filled, soft notes are darker and loud ones
    brighter, a note opens after it starts, the reed trembles a little (Human), the tongue lets out a puff of air, slurs breathe. Soft high notes were up
    to 50 cents out of tune in places and now are not. Presets keep their settings and were levelled again, so **songs made with 0.1.0 sound different**.
- **0.1.0** (2026-12-23): first public release.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. Fonts: Barlow Semi Condensed and Titillium Web (SIL Open Font License, see
`tools/fonts/`).
