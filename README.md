<div align="center">

# DarkLive

### Make music in Ableton Live 12 by talking to Claude

An MCP server that gives Claude (or any MCP client: Codex, Gemini CLI, Cursor, VS Code …) real hands inside Live: tracks, clips, MIDI, drums, chords,
devices, plug-ins, automation, arrangement, mixing and audio analysis.

[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Ableton Live 12](https://img.shields.io/badge/Ableton%20Live-12-orange)](https://www.ableton.com/live/)

</div>

---

## Highlights

- **186 tools** — tracks, clips, notes, devices, browser, arrangement, routing, recording, plus raw Live Object Model access.
- **Musical input** — drums by pad name, chords from symbols or Roman numerals, values in dB, Hz, ms.
- **Plug-ins without Configure** — Serum 2, Pro-Q 4, Ozone, Neutron, RC-20, ShaperBox, Valhalla ([list](docs/PLUGINS.md)).
- **Analysis** — theory check for MIDI; LUFS, spectrum and stereo of a bounce, against a reference.
- **Arrangement automation** — recorded into Arrangement lanes in real time.
- **Safe** — one undo step per change, delete needs confirmation, token-protected.
- **Two computers and Splice** — Live and the AI app on different machines ([network](docs/NETWORK.md)); samples via Splice's MCP.

## Quick start

You need Ableton Live 12, Python 3.10+ and git.

**1. Install**

```bash
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive
cd DarkLive
./installers/install.sh
# Windows: powershell -ExecutionPolicy Bypass -File installers\install.ps1
```

The installer puts DarkLive into Live and adds it to Claude Desktop and Claude Code by itself.
Another AI app (Codex, Cursor, Gemini CLI …): [add the server to its MCP config](docs/INSTALL.md#other-mcp-clients).

**2. Enable it in Ableton Live**

1. Restart Live (it finds new scripts only at start).
2. Open **Settings** (macOS: Live → Settings, Windows: Options → Settings) → **Link, Tempo & MIDI**.
3. In a free **Control Surface** slot pick **DarkLive**; leave Input and Output on **None**.
4. The status bar at the bottom shows `DarkLive … ready on port 9879`.

**3. Check**

Restart the AI app and ask: *"run live_status"*.

**Or let an AI agent do it** — paste into Claude Code, Codex or another agent that runs commands:

```text
Install DarkLive (MCP server for Ableton Live): clone
https://github.com/Vilenchik/ableton-mcp-darklive.git into ~/DarkLive and run its installer
(installers/install.sh on macOS, installers\install.ps1 on Windows). If you are not Claude,
add ~/.darklive/venv/bin/darklive-mcp (Windows: %USERPROFILE%\.darklive\venv\Scripts\darklive-mcp.exe)
to your MCP config as "darklive". Then tell me what is left to do in Ableton Live.
```

Problems: [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). All options: [INSTALL.md](docs/INSTALL.md).

## What you can ask

Write the way you would brief a producer. Claude picks the tools; every step is one undo in Live.

**A beat from scratch**

> Set 124 BPM in A minor. Make an 8-bar house groove: a 909 kit with four-on-the-floor kick,
> off-beat open hats and a clap on 2 and 4, an off-beat sub bass on Am–F–C–G and a warm pad
> playing the chords with smooth voice leading. Name every track and clip, put everything in a
> scene called "Groove" and set sensible levels: kick around -6 dB, the rest below it.

**Sound design in Serum 2**

> Load Serum 2 on a new track called "Reese" and build a dark Reese bass from the init patch:
> two detuned saws an octave apart, a sine sub, a 24 dB low-pass around 600 Hz. Put the filter
> cutoff on macro 1 and the detune on macro 2. Write a 4-bar bassline in E Phrygian and add a slow
> filter wobble, one cycle every 2 bars.

**From loop to full track**

> Turn this loop into a 3-minute arrangement: 16-bar intro with only drums and a filtered pad, an
> 8-bar build with a clap roll and a high-pass sweep on the master, a 32-bar drop, a 16-bar
> breakdown without drums, a second build and drop, and an 8-bar outro. Add a locator for every
> section and record the master filter automation into the Arrangement.

**Effect chains and side-chain**

> On the bass put a Saturator, an EQ Eight cutting below 30 Hz and a Compressor side-chained
> from the kick with a fast release. On the pad: FabFilter Pro-Q 4 with a low cut at 200 Hz, then
> ValhallaVintageVerb at 30 % mix. Create a return track with a ping-pong delay at 1/8 dotted and
> send the lead to it at -12 dB.

**Mix check against a reference**

> Bounce the drop from bar 33 to bar 49 and analyse it: loudness, true peak, spectral balance and
> stereo width. Compare it with ~/Music/reference.wav and tell me what differs most. Fix what is
> clear — muddy low mids, a too-wide low end, a limiter ceiling above -1 dB — and bounce again to
> show the difference.

## How it works

```mermaid
flowchart LR
    A["You<br/>write a request"] --> B["AI app<br/>Claude, Codex, Cursor …"]
    B -- "MCP" --> C["DarkLive server<br/>on your computer"]
    C -- "local connection<br/>with a token" --> D["DarkLive script<br/>inside Ableton Live"]
    D --> E["Your Live set<br/>tracks, clips, devices"]
```

DarkLive has two parts:

- **A script inside Live** (`remote_script/`). Live loads it like the script for a MIDI
  controller. It carries out commands in your set: create a track, write notes, turn a knob.
- **An MCP server** (`mcp_server/`). It gives your AI app 186 tools such as `live_tracks_create` or
  `live_clip_write_chords` and passes each call to the script in Live.

Example: you ask for *"a pad playing Am–F–C–G"*. The AI app calls `live_browser_load` to load a
pad, then `live_clip_write_chords` with the chords. The script does it in Live, each call is one
undo step, and the app reports back what changed.

Technical details: [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [PROTOCOL.md](docs/PROTOCOL.md).

## Tools

186 tools. Full list with arguments: [docs/TOOLS.md](docs/TOOLS.md).

| Area | What the AI can do |
|---|---|
| Transport | tempo, signature, loop, scale, play, stop, undo |
| Tracks & mixer | create, name, colour, volume, pan and sends in dB |
| Clips & notes | drum patterns, chords, arpeggios, basslines, quantize, humanize, transpose |
| Devices | load from the browser, set any parameter by name ("-12 dB", "800 Hz"), effect chains, racks, drum pads |
| Plug-ins | full control of VST3 plug-ins — see below |
| Arrangement | scenes to arrangement, sections, locators, copy and move clips |
| Automation | clip envelopes and LFO shapes; Arrangement automation recorded in real time |
| Routing & recording | side-chain, buses, record clips, bounce/resample |
| Analysis | key and chord clashes in MIDI; loudness, spectrum and stereo of audio |
| Anything else | direct access to the Live Object Model, batches of commands |

## Plug-ins

Ask for plug-ins the way you ask for Live's own devices: by name, with real units.

> Put Pro-Q 4 on the vocal and cut 300 Hz by 3 dB. Add Valhalla Supermassive, 25 % wet,
> and finish the master with Ozone 12 Maximizer at -1 dB ceiling.

Live normally hides a plug-in's parameters until you add them by hand with *Configure*.
DarkLive does that for you.

| Plug-in | What you get |
|---|---|
| **Serum 2** | Whole patches written for you, FX and modulation included (below) |
| FabFilter Pro-Q 4, iZotope Ozone 12, Neutron 5 and their 31 modules, Trash, Glitch 2, XLN RC-20, ShaperBox 3 | Parameters exposed automatically, no Configure |
| Valhalla, iZotope Neoverb and Relay, every Live device | Work right away |
| Any other VST3 | Map it once with `live_plugin_param_map` |

Details: [docs/PLUGINS.md](docs/PLUGINS.md).

### Serum 2: full sound design

Describe the sound and Claude builds the whole patch, not just a few knobs: oscillators and
wavetables, filters, envelopes, LFOs, the mod matrix, the FX rack, Global settings and named
macros. The patch loads on a track and is saved as a `.SerumPreset` you can open in Serum.

> Make a hardwave lead in Serum 2: three detuned saws, a 24 dB low-pass that opens on every note,
> an LFO on the wavetable position, dotted 1/8 delay and a big reverb. Put cutoff and FX mix on macros.

- **Learn from presets.** `live_serum_describe` reads any Serum 2 preset, factory ones included,
  so Claude can start from a sound you like.
- **Musical values.** `"800 Hz"`, `"-6 dB"`, `"1/8D"`, `"20 ms"`: no raw 0..1 numbers.
- **Part of a chain.** In `live_chain_apply` a Serum patch is one step, next to your effects.

<details>
<summary>What the patch looks like</summary>

```json
{"name": "Dark Lead",
 "osc":    {"A": {"wavetable": "Basic Shapes", "unison": 4, "detune": 0.15}},
 "filter": {"1": {"type": "MG Low 24", "cutoff": "800 Hz", "res": 30}},
 "mod":    [{"source": "Env 2", "dest": "Filter 1 Cutoff", "amount": 40},
            {"source": "LFO 1", "dest": "Delay Feedback", "amount": 20}],
 "fx":     {"main": [{"type": "delay", "time": "1/8D", "mix": 20},
                     {"type": "reverb", "size": 70, "mix": 30}]},
 "macros": {"1": {"name": "CUTOFF"}}}
```

State format: [docs/SERUM2_STATE.md](docs/SERUM2_STATE.md).
</details>

## Limitations

Live's API does not allow some things, so DarkLive cannot do them either:

- save the set, export audio, freeze or flatten — a section can be bounced to a track in real time
  with `live_record_resample`;
- create track groups, map rack macros, use follow actions;
- read Arrangement automation back — it can only be recorded;
- expose more than 128 plug-in parameters at once; AU and VST2 plug-ins need *Configure* by hand.

The AI cannot hear the music: it works from notes, parameters, meters and audio analysis, so the
final judgement is yours. More: [docs/LIVE_API_NOTES.md](docs/LIVE_API_NOTES.md).

Changes: [CHANGELOG.md](CHANGELOG.md) · Contributing: [CONTRIBUTING.md](CONTRIBUTING.md) · Security: [SECURITY.md](SECURITY.md)
