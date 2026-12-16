# Changelog

All notable changes to DarkLive. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
versions follow [Semantic Versioning](https://semver.org/). The MCP server (`darklive-mcp`) and the
Remote Script share one version number.

## [Unreleased]

### Fixed

- `live_serum_patch`: `"-inf dB"` (env sustain, levels) was written as a string, and Serum
  silently loaded the whole patch as Init. It is 0 now. Every kParam is checked before writing:
  a string or NaN where Serum needs a number fails with its path instead of a silent Init.
- `live_serum_patch`: FX `level` in dB used the raw number (`"+3 dB"` → 3.0, out of the 0..1
  range). It now follows Serum's output scale (0 dB = 0.5, +12 dB = 1.0), also for Filter level.
- `live_serum_patch`: synced Delay times — `"1/8"`, `"1/8D"`, `"1/4T"`, `"1 bar"`… — set the
  stepped time values and the dotted/triplet offsets; `time` sets both channels unless `timer` is
  given; `"sync": true|false` sets the BPM/MS switch (`kParamBeatSync`, absent = BPM).
- Serum filter cutoff in Hz: the law is refitted to Serum's own display (136.81 semitones over
  0..1, was 136.6 — about 1 % off at the top). "Add Bass" has its own 40–771 Hz scale (documented; its state name is unknown, so "Hz" is not converted for it).
- `live_serum_patch` mod `amount` with units was read as a plain %: `"-12 st"` gave −12 %
  (about −3 st on Semi). Pitch dests now take `"-12 st"`, `"+7 st"`, `"50 ct"`, `"1 oct"`,
  converted by the dest's span (Coarse ±64 st, Semi ±12 st, Octave ±4 oct, Fine ±100 ct; bipolar =
  peak of the swing); other units or non-pitch dests fail. New dest names `A Coarse` / `A Crs`
  (CoarsePit); `A Semi` stays the ±12 st Semi knob. Master Tuning takes % only (span unknown).
  `live_serum_describe` shows `amount_pitch` for these slots.
- `live_serum_describe`: units next to the plain values (osc level and env sustain in dB, env
  times and porta in ms, FX level in dB, delay time as a division or ms) and guessed names for
  mod sources 21, 22, 23 and 38.

### Added

- Serum 2 full patches: `live_serum_patch` writes a whole sound — oscillators and wavetables,
  noise/sub, filters and their inputs, envelopes, LFO shapes and synced rates, the mod matrix
  (64 slots: source, aux, amount, bipolar, curve), the FX rack (Main / Bus 1 / Bus 2, all 16
  module types, Effect Chain presets), Global (mono, legato, poly, porta, quality), Voice Control
  and macros — from human names and units, starting from Init or a `.SerumPreset`, and loads it
  on a track through the expose rack (parameters stay controllable). Also writes a
  `.SerumPreset` for Serum's browser. `live_chain_apply` Serum steps take the same `patch`.
  `live_serum_describe` reads a preset. Codec in `darklive_mcp/serum2` (XferJson + zstd + CBOR,
  byte-identical round trip); new dependency `zstandard`. Format: `docs/SERUM2_STATE.md`.
- `live_status` returns `version_warning` when the MCP server and the Remote Script report
  different versions (one side was not updated after an upgrade).
- Side-chain from one Drum Rack pad by name: `channel="pad:Bass Drum"` (Post FX),
  `"pad:Snare | Pre FX"`, or `"kick"` for the kick pad — in `live_routing_route` and in
  `live_chain_apply` (`sidechain_channel`). A channel really named "Kick" still wins.

- `live_chain_apply`: a step's `properties` sets class-specific device properties (as
  `live_device_properties(values=...)`: Wavetable wavetable/unison/voices, Drift voice mode, Simpler
  playback mode, Hybrid Reverb IR ...) before its `params`; checked by `dry_run`.
- `installers/install.py --show-token` prints the whole token in the checklist.

### Fixed

- `live_automation_record`: the transport kept playing after a pass on Live 12.4.6 (Live ignored the
  first `stop_playing()` right after Arrangement Record went off). The recorder now stops again until
  the transport really stops, and reports it if it will not.
- Valhalla plug-ins set by display text while the transport plays: the plug-in redraws its text a
  few ms after a write, so the write-and-read search failed ("4.00 s … 4.00 s") or silently landed
  on a wrong value. The search now measures the delay with one probe write and waits for the
  text; `live_device_set_parameter(s)` and `live_chain_apply` report the new text, not the old one.
- `live_clip_write_chords`: b/# Roman numerals alter the major-scale degree in every mode
  (`bVII` in D Dorian is C, was B); altered scale degrees ("b7", "b6") borrow their chord quality
  from the parallel minor / Phrygian; `♮` names a major degree the mode lacks.
  `live_theory_analyze` writes numerals in the same convention, so they read back unchanged.
- `live_clip_write_chords` with `voice_leading`: chords no longer creep up (or down) over a long
  progression, and open/spread/drop voicings lead from the close position instead of the
  re-voiced chord (an open D minor used to end on F4 D5 A5).
- `live_mixer_meters`: the master's level and peak come from its momentary left/right meters —
  Live 12.4.6 holds the master's `output_meter_level` (it read 0.9171 with the sound stopped), so
  `Main` showed a constant peak = avg.
- The installer's checklist shows only the first 4 characters of the token (and where it is);
  LAN pairing hints no longer print it.

### CI

- Python 3.10 with `mcp` 1.x (the `FastMCP` code path) is tested next to Windows / Python 3.11 and
  Linux / Python 3.13 with `mcp` 2.x.
- macOS job: runs automatically once the repository is public, or by hand (`workflow_dispatch`).

### Project

- `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, issue templates, Dependabot for GitHub Actions.

## [0.1.0] — 2026-12-15

First release.

- MCP server with 186 tools over 204 Remote Script commands in 24 namespaces: transport, tracks,
  mixer, clips and notes (drum patterns, chords, arpeggios), devices with values in Live's units
  ("-6 dB", "800 Hz"), racks and Drum Racks, browser, scenes, arrangement, locators, routing and
  side-chain, recording and resampling, clip envelopes and real-time Arrangement automation,
  raw Live Object Model access, batches.
- Plug-ins without manual *Configure*: `live_plugin_expose` with shipped parameter maps for
  Serum 2, FabFilter Pro-Q 4, iZotope Ozone 12, Neutron 5 (and their 31 module plug-ins), Trash,
  Glitch 2, RC-20 Retro Color v2, ShaperBox 3; Valhalla plug-ins set by display text.
- `live_chain_apply`: a whole device chain from one JSON recipe, with `dry_run`.
- Composition helpers: Euclidean rhythms, phase/additive processes, neo-Riemannian harmony,
  theory checks, motifs, `.mid` import/export.
- Audio analysis of bounces: LUFS, true peak, spectrum, stereo, comparison with a reference
  (optional `audio` extra).
- Safety: one undo step per change, destructive tools preview until `confirm=true`, token auth,
  `allow_eval` off by default, `read_only` mode, LAN mode refuses to start without a token.
- Installers for Windows and macOS (Claude Desktop and Claude Code set up automatically).

[Unreleased]: https://github.com/Vilenchik/ableton-mcp-darklive/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Vilenchik/ableton-mcp-darklive/releases/tag/v0.1.0
