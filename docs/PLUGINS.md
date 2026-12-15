# Plug-in compatibility

How DarkLive reaches the parameters of popular third-party plug-ins. Tested on Live 12.4.6 Suite,
Windows 10, VST3 versions of every plug-in. Each one was loaded on an audio track and checked for:
how many parameters Live shows right away, whether a parameter map can be built
(`live_plugin_param_map`), whether `live_plugin_expose` works, and how values can be set.

Your plug-ins may differ (version, format, OS). `live_plugin_list` reports what you have, and its
`needs_configure` list names the plug-ins that need `live_plugin_expose`.

## Summary

| Plug-in | Parameters¹ | Visible at once | How to control | Setting values |
|---|---|---|---|---|
| Valhalla (Delay, FreqEcho, FutureVerb, Plate, Room, Shimmer, SpaceModulator, Supermassive, UberMod, VintageVerb) | 7–39 | all | directly | by display text ² |
| iZotope Neoverb | 63 | all | directly | by display text («25 %») |
| iZotope Relay | 17 | all | directly | bare numbers ³ |
| FabFilter Pro-Q 4 | 713 | 0 | **expose** (map: 489 — all bands, output) | by display text («800 Hz», «-3 dB», «Low Cut») |
| iZotope Neutron 5 | 471 | 0 | **expose** (full map) | bare numbers ³ |
| iZotope Ozone 12 | 873 | 0 | **expose** (full map) | partly bare numbers ³ |
| iZotope Trash | 125 | 0 | **expose** (full map) | bare numbers ³ |
| Illformed Glitch 2 | 211 | 0 | **expose** (map: 139 — all but Preset and MIDI CC) | by display text («50 %», «2 beats») |
| Xfer Serum 2 / Serum 2 FX | 2623 | 0 | **expose** (bundled map, 541) | by display text |
| XLN RC-20 Retro Color v2 | 113 | 0 | **expose** (bundled map, 112) ⁴ | by display text («30%», «Iron Transformer») |
| Cableguys ShaperBox 3 | 5037 | 0 | **expose** (bundled map, 91) ⁴ | 0..1 only, `normalized=true` |
| Live's Wavetable, Drift, Meld, Operator, Analog, Simpler | — | all | directly (+ `live_device_properties`) | by display text |

¹ `plugin_parameter_count` from `live_plugin_list`. For Pro-Q 4, Glitch 2 and Serum 2 part of the
total are MIDI CC proxies and internal slots; they are not in the maps on purpose.

**The parameter count does not decide visibility.** Trash (125) and RC-20 (113) are under Live's
128-parameter limit and still show 0: it depends on how the plug-in registers its parameters.

## Setting values

² **Valhalla: `str_for_value` ignores its argument** and always returns the current text, so a
plain text search («30 %», «3 s») cannot work. DarkLive detects this and finds the value by writing
candidates and reading the display back, then takes the middle of the rounding band (Valhalla's
band edges flicker: 0.4997583 reads as «6000» or «5990 Hz»). Verified: «6000 Hz», «40 ms», «2.5 s»,
«15 %». `normalized=true` with 0..1 also works.

³ **iZotope shows many values without units** («0.00», «20000.00», «-18.00»):
- a value with units («-3 dB») is rejected (`unit 'db' does not match`); send the bare number as a
  string: `"-3"`, `"800"`;
- pitfall: in `live_device_set_parameter` a numeric string («120») can arrive as a number and is
  then taken as a raw 0..1 value. For these parameters use `live_device_set_parameters` with a
  dict — there `"60"` is matched against the display (verified on Relay, Trash, Neutron 5);
- some parameters do have units: `MAX: Input Gain` → «3.00 dB», `C1 B1 Attack` → «30.00 ms».

## Plug-ins behind expose

`live_plugin_expose` loads the plug-in inside a DarkLive rack (`User Library/DarkLive/Racks/`),
up to 128 parameters at a time. Maps are cached in `User Library/DarkLive/Maps/*_vst3.json`; the
Serum 2, RC-20 and ShaperBox 3 maps ship with the Remote Script (`remote_script/DarkLive/plugin_maps/`).
After expose the plug-in starts from its default state: expose first, then dial in the sound.

Parameter names (full lists: `live_plugin_param_map(plugin=..., filter=...)`):

- **Pro-Q 4:** `Band N Used/Enabled/Frequency/Gain/Q/Shape/Slope/Stereo Placement/Dynamic Range…`
  (N = 1..24), `Output Level`, `Output Pan`. A band needs `Band N Used = "Used"`. Not in the map:
  band Solo / Spectral / Side Chain Audition, Processing Mode/Resolution, analyzer settings.
- **Neutron 5:** `Global Input Gain`, `Global Output Gain`, `Pan`, `Width`; compressor
  `C1 B1..B3 Threshold/Ratio/Attack/Release/Knee/Gain/Mix`, `C1 Global Mix`; Sculptor
  `SC Amount/Tone/Speed/Target`; other modules via `filter`.
- **Ozone 12:** module prefixes `EQ:`, `MAX:` (Maximizer: `Input Gain`, `Output Level`, `Character`,
  `Upward Compression Amt`, `Soft Clip …`, `Transient Shaping Amt`) and so on — `filter="MAX:"`.
- **Trash:** `Global Mix/Input Gain/Output Gain`, `Auto Gain Enabled`, `Limiter Enabled`,
  `Filter Cutoff/Heat/Scream/Enabled`, per band `B1..B3 Trash Drive/Mix/Style…`,
  `B1..B3 Convolution …`, crossovers `Low Mid Cutoff`, `Mid High Cutoff`, `Oversample`.
- **Glitch 2:** `<MODULE>:<Parameter>`: `MST:Mix/Pan/Volume`, `RND:Weight`, `MOD:*`, `TAP:*`, `RET:*` …
- **Serum 2 / Serum 2 FX:** group `sound_design` (120) and groups `osc a`, `filter 1`, `env`,
  `lfo`, `fx`, `macros` … (see `live_plugin_expose`).

## Maps taken from a manual Configure (RC-20, ShaperBox 3)

⁴ Probing cannot build these maps (RC-20 uses hashed ParameterIds, ShaperBox sparse ones such as
51, 1508516 …). They were made once by hand: Configure in Live → touch every needed control in the
plug-in window → group the device into an Audio Effect Rack and save the `.adg` → read the
"parameter index → ParameterId" pairs from the `.adg`. From then on it is a plain
`live_plugin_expose(plugin=..., parameters=[...])`.
**Do not rebuild them with `live_plugin_param_map(refresh=true)`** — a probe overwrites the cache
with an empty map (the bundled copy survives).

To map another plug-in like this: save the configured rack, then run
`installers/map_from_rack.py --rack ... --device ... --map ...` (in the `.adg` XML,
`PluginParameterSettings` `Index` i ↔ Live parameter i+1; 0 is Device On).


- **RC-20 Retro Color v2** — 112 of 113 (only the second `Bypass` is missing). All modules and modes,
  including ones hidden in the UI: `LOSS Codec *`, `WOBBLE * Rate Synced / Sync Mode`,
  `ECHO Delay Time Synced L/R`, `SPACE Filter Lo/Hi`, `MASTER *`. Clean state: preset `--- INIT ---`.
- **ShaperBox 3** — 91 parameters, every display reads «0.00 … 1.00», so use `normalized=true`.
  Single-band mode, hence the `Mid` names:
  - `Master Mix`; `<Module>Shaper On` for Volume, Filter, Crush, Drive, Reverb, Pitch, Time, Pan, Width;
  - `<Module> Mid Mix`, `… Mid Length`, `… Mid Smooth`, `… Mid Wave` (Wave Palette slot — switch
    rhythms by automating it); Filter/Crush/Reverb have two LFO lanes each:
    `Filter Cutoff/Resonance Mid *`, `Crush Bits/Resample Mid *`, `Reverb In/Out Mid *`;
  - not exposed by the plug-in at all: Timing Mode, Filter Type, Drive Style, Reverb
    Decay/Size/Pre-Delay, the main Cutoff/Bits/Resample/Drive sliders. Wave shapes are drawn only in
    the plug-in window: prepare them in a preset's Wave Palette and switch with `… Mid Wave`.

## Single iZotope modules

All 31 single-module plug-ins map completely by probing; then use `live_plugin_expose`.

| Module | Params | Module | Params |
|---|---|---|---|
| Ozone 12 Maximizer | 20 | Neutron 5 Compressor | 63 |
| Ozone 12 Vintage Tape | 14 | Neutron 5 Transient Shaper | 39 |
| Ozone 12 Imager | 25 | Neutron 5 Exciter | 40 |
| Ozone 12 Low End Focus | 14 | Neutron 5 Clipper | 31 |
| Ozone 12 Bass Control | 19 | Neutron 5 Density | 43 |
| Ozone 12 Clarity | 18 | Neutron 5 Equalizer | 210 |
| Ozone 12 Dynamic EQ | 166 | Neutron 5 Gate | 42 |
| Ozone 12 Dynamics | 118 | Neutron 5 Phase | 18 |
| Ozone 12 Equalizer | 107 | Neutron 5 Sculptor | 28 |
| Ozone 12 Exciter | 38 | Neutron 5 Unmask | 29 |
| Ozone 12 Impact | 24 | Neutron 5 Visual Mixer | 0 |
| Ozone 12 Master Rebalance | 9 | FXEQ | 187 |
| Ozone 12 Match EQ | 14 | Ozone 12 Stabilizer | 27 |
| Ozone 12 Spectral Shaper | 20 | Ozone 12 Stem EQ | 176 |
| Ozone 12 Unlimiter | 12 | Ozone 12 Vintage Compressor | 34 |
| Ozone 12 Vintage EQ | 38 | Ozone 12 Vintage Limiter | 13 |

Names carry the module prefix as in full Ozone (`MAX: …`, `GAIN: …`). The Maximizer has no
Threshold/Ceiling: loudness is `MAX: Input Gain` (dB), the ceiling is `MAX: Output Level` (bare
number, «-0.30»). Verified: `"4 dB"`, `"20 %"`, `"-0.3"`, `"On"` via `live_device_set_parameters`.

## Not tested

dSONIQ Realphones exposes only Volume, Balance and Program, and no map can be built — it is a
monitoring plug-in, not part of a track. AU and VST2 plug-ins and macOS were not part of this test.
