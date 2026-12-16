# Plug-in compatibility

How DarkLive reaches the parameters of third-party plug-ins. The table was made on Live 12.4.6
Suite, Windows 10, with the VST3 version of every plug-in; Serum 2 was also tested on Live 12.4.5,
macOS. Each one was loaded on an audio track and checked for:
how many parameters Live shows right away, whether a parameter map can be built
(`live_plugin_param_map`), whether `live_plugin_expose` works, and how values can be set.

Your plug-ins may differ (version, format, OS). `live_plugin_list` reports what you have, and its
`needs_configure` list names the plug-ins that need `live_plugin_expose`.

## How `live_plugin_expose` works

Live shows only the parameters in a plug-in's *Configure* list, and for big plug-ins that list
starts empty (Serum 2: 0 of 2623). Live's API cannot add to it. DarkLive writes a rack preset
(`.adg`) that lists the wanted parameters by their VST3 ParameterId, saves it to
`User Library/DarkLive/Racks/` and loads it through Live's browser. Live resolves the names
itself.

1. A **map** (parameter name → ParameterId) tells DarkLive which ids to write. Maps for every plug-in
   in the tables below ship with DarkLive. For other VST3 plug-ins
   `live_plugin_param_map(plugin=...)` builds one by probing (about 10–30 s, once) and caches it in
   `User Library/DarkLive/Maps/`.
2. `live_plugin_expose(plugin=..., parameters=[names or groups])` loads the plug-in inside an
   Instrument or Audio Effect Rack with up to 128 of those parameters, optionally wired to rack
   macros (`macros={"1": "Filter 1 Freq"}`).
3. From then on the parameters are set and automated like any other.

Expose replaces a plug-in that is already on the track, at the same position. The first load of
a new rack file waits 3–5 s for Live's browser to index it.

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
«15 %». `normalized=true` with 0..1 also works. While the transport plays, Valhalla redraws the
text a few milliseconds after a write (from the audio thread); DarkLive measures that delay with
one probe write and waits for the text after every write (about 1–1.5 s per parameter while
playing, instant when stopped).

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
maps for every plug-in in the tables ship with the Remote Script (`remote_script/DarkLive/plugin_maps/`),
built on the versions listed in each file. If a newer plug-in version renames parameters, rebuild
its map with `live_plugin_param_map(plugin=..., refresh=true)` (not for RC-20 and ShaperBox 3).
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
- **Serum 2 / Serum 2 FX:** 541 parameters. Group `sound_design` (120 curated controls) and
  groups `osc`, `osc a|b|c`, `sub`, `noise`, `filter 1|2`, `env`, `lfo`, `macros`, `fx`,
  `unison`, `mod`, `arp`. Any words that start several names work as a group: `"filter 1"`
  gives every `Filter 1 …` parameter. Starting sound: Serum's Init patch, or a `.vstpreset` /
  Live preset via `preset_file` (`live_plugin_preset_files` lists them). A `.SerumPreset`
  cannot be passed as `preset_file` directly; use it as `base` of `live_serum_patch`.
- **Serum 2 full patches — `live_serum_patch`:** most of a Serum sound is not in its VST3
  parameters (FX rack modules, mod-matrix routes, LFO shapes, wavetables, Global / Voice
  Control). `live_serum_patch(patch={...})` writes Serum's own state (Init or a `.SerumPreset`
  as `base`, plus `osc`, `filter`, `env`, `lfo`, `mod`, `fx` {main, bus1, bus2}, `global`,
  `voice`, `macros`, `routing`, `raw`) into a `.vstpreset` and loads it through the expose rack.
  The same description works as `"patch"` in a `live_chain_apply` Serum step.
  `live_serum_describe` reads a preset into that format. States are written in the Serum 2.0.23
  format (state version 9): Serum 2.0.x rejects the 2.1 format ("couldn't hand processor state
  to controller"), while newer versions migrate the older one. Format and units:
  [SERUM2_STATE.md](SERUM2_STATE.md).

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

All 31 single-module plug-ins map completely; their maps ship with DarkLive, so use `live_plugin_expose` directly.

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

## Limits

- **VST3 only.** AU racks load, but Live exposes nothing through them; VST2 is not supported.
  For AU and VST2 use Live's *Configure* button by hand.
- **At most 128 parameters per plug-in.** More crashes Live, so DarkLive refuses. Expose another
  set when you need different parameters.
- **The current sound is lost on re-expose.** Live's API cannot read a plug-in's state, so a
  re-exposed plug-in restarts from `preset_file` or the default. Expose first, then design.
- **Hashed ParameterIds cannot be probed** (some JUCE plug-ins, RC-20): such plug-ins need a map
  taken from a manual Configure, as above.

## Not tested

dSONIQ Realphones exposes only Volume, Balance and Program, and no map can be built — it is a
monitoring plug-in, not part of a track. AU and VST2 plug-ins and macOS were not part of this test.
