<div align="center">

# 🎛️ DarkLive

### Make music in Ableton Live 12 by talking to Claude

An MCP server that gives Claude real hands inside Live: tracks, clips, MIDI, drums, chords,
devices, plug-ins, automation, arrangement, mixing and audio analysis.

[![CI](https://github.com/Vilenchik/ableton-mcp-darklive/actions/workflows/tests.yml/badge.svg)](https://github.com/Vilenchik/ableton-mcp-darklive/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Ableton Live 12](https://img.shields.io/badge/Ableton%20Live-12-FF764D)](https://www.ableton.com/live/)
[![MCP](https://img.shields.io/badge/MCP-server-6E56CF)](https://modelcontextprotocol.io)
[![Claude](https://img.shields.io/badge/Claude-Code%20%7C%20Desktop-D97757?logo=claude&logoColor=white)](https://claude.ai)
<br>
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)](#-quick-start)
[![Tools](https://img.shields.io/badge/tools-186-2EA44F)](docs/TOOLS.md)
[![Tests](https://img.shields.io/badge/tests-1580%2B-2EA44F)](tests/)
[![No Max for Live](https://img.shields.io/badge/Max%20for%20Live-not%20needed-555)](#-faq)

[**Quick start**](#-quick-start) ·
[**Examples**](examples/) ·
[**100+ prompts**](examples/prompts.md) ·
[**Tool reference**](docs/TOOLS.md) ·
[**FAQ**](#-faq) ·
[**По-русски**](README_RU.md)

</div>

---

## 💬 What it feels like

> **You:** Make an 8-bar house beat at 124 BPM: a 909 kit, an off-beat sub bass on Am–F–C–G and
> a warm pad playing the chords. Keep the levels sensible.
>
> **Claude:** *sets the tempo, loads the 909 Core Kit, writes the drum pattern, loads a sub
> bass and a pad from Live's browser, writes the bassline and the chords with smooth voice
> leading, sets the levels in dB and names everything.* — 17 tool calls, each one undo step.
> [See every call →](examples/01-house-beat.md)
>
> **You:** Turn it into a full track: intro, a build-up with a clap roll and a filter sweep, the
> drop, a breakdown, a second build and drop, and an outro. Add locators.
>
> **Claude:** *writes the variations into scenes, sweeps the pad's filter through the build, lays
> out all seven sections in one call and adds the locators.*
> [See every call →](examples/05-song-structure.md)

## ✨ Highlights

<table>
<tr>
<td width="50%" valign="top">

**🎹 All of Live its API allows**<br>
186 tools over 204 commands: transport, tracks, clips, notes, devices, racks, browser,
arrangement, scenes, locators, routing, recording — plus raw access to the Live Object Model.

</td>
<td width="50%" valign="top">

**🧠 Thinks like a producer**<br>
Drum patterns by pad name, chords from symbols or Roman numerals with voice leading, arps and
basslines from a progression, swing and humanize, values in dB, Hz and ms.

</td>
</tr>
<tr>
<td valign="top">

**🔌 Big plug-ins, every knob**<br>
Serum 2, FabFilter Pro-Q 4, iZotope Ozone & Neutron, RC-20, ShaperBox, Valhalla — without
clicking *Configure* for each parameter. [Tested plug-ins →](docs/PLUGINS.md)

</td>
<td valign="top">

**👂 Ears, of a kind**<br>
Music-theory check (key, chords, clashes) and audio analysis of a bounce: LUFS, true peak,
spectrum, stereo width, tempo and key — optionally against your reference track.

</td>
</tr>
<tr>
<td valign="top">

**📈 Real arrangement automation**<br>
Filter sweeps, tempo ramps and send throws recorded into Arrangement lanes in real time, plus
envelopes and LFO shapes in Session clips.

</td>
<td valign="top">

**🛡️ Safe to try**<br>
Every change is one undo step. Delete tools only preview until you confirm. Token-protected
connection, read-only mode, Python-in-Live off by default.

</td>
</tr>
<tr>
<td valign="top">

**🖥️ Two computers**<br>
Claude on your laptop, Live on the studio PC — Mac and Windows mixed, with LAN discovery and
file upload.

</td>
<td valign="top">

**🎧 Splice in the same chat**<br>
Search and download with Splice's official MCP server, then DarkLive imports, warps and places
the sounds.

</td>
</tr>
</table>

## 🚀 Quick start

**You need:** Ableton Live 12 (any edition), Python 3.10+ ([python.org](https://www.python.org/downloads/),
or let the installer fetch it with [uv](https://docs.astral.sh/uv/) and `--uv`), and Claude
Desktop and/or Claude Code. Node.js (`npx`) only for Splice in Claude Desktop.

**1. Install**

<table>
<tr><th>macOS</th><th>Windows (PowerShell)</th></tr>
<tr>
<td>

```bash
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive
cd DarkLive
./installers/install.sh
```

</td>
<td>

```powershell
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive
cd DarkLive
powershell -ExecutionPolicy Bypass -File installers\install.ps1
```

</td>
</tr>
</table>

The installer copies the Remote Script into Live's User Library, writes a config with a random
token, installs the MCP server, registers it (and Splice) with Claude and installs the DarkLive
skill. `--dry-run` shows every step without writing anything.

**2. Turn it on in Live**

Restart Live → **Preferences → Link, Tempo & MIDI → Control Surface → DarkLive** (Input/Output:
None). The status bar says `DarkLive … ready on port 9879`.

**3. Talk to it**

Restart Claude Desktop or open a new Claude Code session and ask *"run live_status"*. Then try:

> *Make a 4-bar house beat at 124 BPM with a 909 kit, a sub bass following Am–F–C–G and a pad
> on the chords, then loop it.*

> [!TIP]
> **Claude Desktop:** upload the skill the installer built — **Settings → Capabilities → Skills →
> Upload skill →** `~/.darklive/darklive-skill.zip`. Claude Code picks it up automatically.
> Re-run the installer after `git pull` to update: it keeps your token and settings.
> More flags and manual setup: [docs/INSTALL.md](docs/INSTALL.md).

## 🎯 What you can ask

| You say | Claude does it with | Example |
|---|---|:---:|
| *"Make an 8-bar house beat at 124 BPM with a 909 kit"* | drum patterns by pad name, presets from Live's browser, a bassline, chords, levels in dB | [1](examples/01-house-beat.md) |
| *"Write a sad progression in D minor, a bassline and an arp, and check they fit"* | chords from symbols or Roman numerals, arpeggios, a theory check that finds clashes | [2](examples/02-chords-bass-arp.md) |
| *"Load Serum 2 and design a dark Reese bass"* | 120 Serum 2 parameters without *Configure*, macros, LFO automation | [3](examples/03-serum-2-reese-bass.md) |
| *"Find a hi-hat loop on Splice and put it on a new track"* | Splice's MCP server for search and download, DarkLive for import and warping | [4](examples/04-splice-samples.md) |
| *"Turn this loop into a full track with a build-up and a breakdown"* | scenes, a clap roll, a filter sweep, the arrangement in one call, locators | [5](examples/05-song-structure.md) |
| *"Check my mix against my reference track"* | meters, a bounce, LUFS and spectrum comparison, EQ, side-chain, limiter | [6](examples/06-mix-check.md) |
| *"Connect to Live on my Windows PC"* | LAN mode with a token, discovery, file upload to the Live machine | [7](examples/07-two-computers.md) |
| *"Rename every clip after its track and scene"* | the whole Live Object Model, batches, Python inside Live | [8](examples/08-escape-hatches.md) |

More in the [prompt library](examples/prompts.md). Scripting Live from Python without Claude:
[examples/python](examples/python/).

## 🏗️ How it works

```mermaid
flowchart LR
    C["🤖 Claude<br/>Code · Desktop · any MCP client"]
    M["darklive-mcp<br/>MCP server · Python 3.10+<br/>186 tools"]
    R["DarkLive Remote Script<br/>inside Ableton Live 12<br/>runs on Live's main thread"]
    S["🎧 Splice MCP<br/>(official, optional)"]
    C -- "stdio (MCP)" --> M
    M -- "TCP JSON · :9879 · token" --> R
    R -. "UDP discovery · :9889" .-> M
    C -. "remote MCP" .-> S
```

1. **Remote Script** (`remote_script/DarkLive`) — a MIDI control surface script, the same kind
   that drives Push. Standard library only. It runs a small TCP server and executes every command
   on Live's main thread against the Live Object Model; every change is one undo step.
2. **MCP server** (`mcp_server`, package `darklive-mcp`) — curated, validated tools for Claude.
   Reconnects on its own and finds Live on the LAN.
3. **Installer** (`installers/`) — sets up both sides, the token, Claude's config and the skill.

Design and wire protocol: [ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
[PROTOCOL.md](docs/PROTOCOL.md).

## 🧰 Tools

186 tools named `live_<area>_<verb>`. Full reference with every argument:
[docs/TOOLS.md](docs/TOOLS.md) (generated from the code).

<details>
<summary><b>Tools by area</b></summary>

<br>

| Area | Examples | What you can do |
|---|---|---|
| Session & status | `live_status`, `live_set_snapshot`, `live_connect`, `live_discover` | Connection check, the whole set in one call, switch machines |
| Transport | `live_transport_play/stop/set/set_loop/undo` | Tempo, signature, metronome, loop, quantization, scale, undo/redo |
| Tracks & mixer | `live_tracks_create/set/delete/duplicate`, `live_mixer_set/set_many/master` | Create/rename/colour/arm tracks; volume/pan/sends in dB |
| Routing & recording | `live_routing_route/set`, `live_record_session/arrangement/resample/capture_midi`, `live_mixer_meters` | Side-chain, buses, bounce/resample, record clips, capture MIDI, level meters |
| Clips & notes | `live_clip_create/set/fire`, `live_clip_add_notes`, `live_clip_write_pattern/write_chords/write_arp`, `live_clip_transform_notes`, `live_clip_warp/convert`, `live_groove_pool` | Drum steps, chords and arps from symbols, quantize/humanize/transpose, warp markers, audio → MIDI |
| Arrangement & locators | `live_arrangement_overview/from_scenes/duplicate_clip/resize_clip/copy_range`, `live_cue_layout/add`, `live_time_convert` | Session → arrangement, song sections, bars ↔ beats |
| Scenes | `live_scene_create/fire/set/capture` | Scene tempo/signature, launch, capture |
| Devices & racks | `live_device_insert/set_parameter/set_parameters/randomize`, `live_chain_apply`, `live_rack_macros`, `live_drumrack_overview`, `live_simpler_*` | Any parameter by name and display text ("-12 dB", "1/8"), whole effect chains, macros, drum pads, Simpler |
| Plug-ins | `live_plugin_expose/param_map/preset_files`, `live_plugin_list/presets/set/parameters` | VST3 plug-ins fully controllable without Configure |
| Browser | `live_browser_search/load/hotswap/preview` | Load anything from Live's browser by name |
| Samples & Splice | `live_sample_import/upload/list`, `live_drumrack_set_pad/convert`, `live_splice_import_downloaded` | Files into slots, the arrangement, Simpler or drum pads |
| Automation | `live_automation_write/shape/get/copy/clear/state`, `live_automation_record` | Clip envelopes and LFO shapes; arrangement automation recorded in real time |
| Composition | `live_compose_euclid/process`, `live_harmony_explore`, `live_motif_find/transform`, `live_midi_import/export` | Euclidean rhythms, phase/additive processes, neo-Riemannian harmony, motifs, `.mid` files |
| Analysis | `live_theory_analyze`, `live_audio_analyze` | Key, chords, clashes; LUFS, spectrum, stereo, tempo, key, energy curve, reference comparison |
| View | `live_view_select/show/navigate/selection` | Show what Claude works on, follow your selection |
| Escape hatches | `live_lom_get/set/call/describe/children`, `live_eval_python`, `live_commands`, `live_command_call`, `live_command_batch`, `live_dialog_get/press` | Anything in the Live Object Model; many commands as one undo step; Live's dialogs |

The same argument forms work everywhere: `track` = index, name, return letter (`"A"`),
`"master"`, `"selected"` or a LOM path; `slot` = scene index or name; positions are beats or
`"17.1.1"` (bars.beats.sixteenths); colours are a palette index, `"#RRGGBB"` or a name.

</details>

<details>
<summary><b>The Claude skill</b></summary>

<br>

A production workflow for Claude ships in [.claude/skills/darklive/SKILL.md](.claude/skills/darklive/SKILL.md),
the musical side (song structure, energy, build-ups, transitions, effect chains, mix targets) in
[PRODUCTION.md](.claude/skills/darklive/PRODUCTION.md). The installer copies it to
`~/.claude/skills/darklive` and packs `~/.darklive/darklive-skill.zip` for Claude Desktop
(`--no-skill` skips that). Other MCP clients read the same text as the resources
`darklive://skill` and `darklive://production`. Fewer tools in context: `--toolsets core`
([details](docs/INSTALL.md#fewer-tools-toolsets)).

</details>

## 🔌 Plug-ins

Live shows **none** of a big plug-in's parameters after loading (Serum 2: 0 of 2623) — only what
its *Configure* list holds, and Live's API cannot add to it. DarkLive writes a rack preset that
lists the wanted VST3 parameters and loads the plug-in inside it. No clicks.

```text
live_plugin_expose(plugin="Serum 2", parameters=["sound_design"], new_track=true)
live_device_set_parameters(values={"Filter 1 Freq": "800 Hz", "Env 1 Attack": "20 ms"})
```

| Works directly | Through `live_plugin_expose` |
|---|---|
| Valhalla (all), iZotope Neoverb & Relay, every Live device | Serum 2, FabFilter Pro-Q 4, iZotope Ozone 12 / Neutron 5 / Trash + 31 single modules, Glitch 2, RC-20 Retro Color v2, ShaperBox 3 |

Any other VST3: `live_plugin_param_map(plugin=...)` once, then expose. Up to 128 parameters per
rack; AU and VST2 need Live's *Configure* button.
Details: [PLUGINS.md](docs/PLUGINS.md) · [PLUGIN_RACKS.md](docs/PLUGIN_RACKS.md).

## 🖥️ Two computers

<details>
<summary><b>Live on one machine, Claude on another (Mac ↔ Windows)</b></summary>

<br>

```bash
# on the computer that runs Live — listen on the LAN, prints the token and this machine's IP
python installers/install.py --network

# on the computer that runs Claude
python installers/install.py --pair 192.168.1.20 --token <token printed above>
```

At runtime Claude finds Live with `live_discover` (UDP beacon) and switches with
`live_connect(host, port, token, persist=true)`. Firewall: the **Live** machine needs incoming
TCP 9879; the **Claude** machine needs incoming UDP 9889 only for `live_discover` (the beacon
travels from Live to Claude). On macOS 15+ allow Claude (or your terminal) and Live under
*Privacy & Security → Local Network*, otherwise connecting fails with "No route to host".
`install.py --local` makes a machine standalone again.

No git on the second computer? `python installers/bundle.py` packs the folder into
`dist/DarkLive-<version>.zip` ([details](docs/INSTALL.md#getting-darklive-onto-the-other-computer)).
Everything else: [docs/NETWORK.md](docs/NETWORK.md).

</details>

## 🎧 Splice

<details>
<summary><b>Samples from Splice in the same conversation</b></summary>

<br>

DarkLive does not reimplement Splice: the installer registers Splice's official remote MCP
(`https://mcp.splice.com/mcp`) next to DarkLive (`--no-splice` skips it). Claude searches and
downloads with the Splice tools (search is free; downloads need a paid plan, 100 per 24 h), then
`live_splice_import_downloaded` puts the files into a slot, the arrangement, Simpler or a Drum
Rack pad — also on another computer. `live_splice_watch_folder` picks up downloads you make by
hand; `live_splice_setup_info` explains the setup from inside Claude.

</details>

## ⚠️ Limitations

These are limits of Live's Python API, not of DarkLive. Alternatives:
[LIVE_API_NOTES.md](docs/LIVE_API_NOTES.md).

- **No** saving the set, audio export, freeze/flatten, creating groups, menu commands or
  preferences. Bounce a section or a track in real time with `live_record_resample`.
- **Racks:** no macro mapping, no deleting or reordering chains, no key/velocity zones, no saving
  presets; Sampler zones and the Drum Sampler's sample are out of reach.
- **Arrangement automation** is recorded in real time (`live_automation_record`); the lanes
  cannot be read back.
- **Plug-ins** expose at most 128 parameters at a time; AU / VST2 need *Configure* once.
- `live_device_insert` needs Live 12.3+; older 12.x versions load devices through the browser.
- Claude cannot hear: it reads meters, notes and parameters and measures bounces with
  `live_audio_analyze`.

## ❓ FAQ

<details>
<summary><b>Which Live versions and editions work?</b></summary>

Live 12, every edition (Intro, Standard, Suite). Verified on Live 12.4.5 Suite (macOS) and
12.4.6 Suite (Windows). Some example presets are Suite content; other editions use their own.
Live 11 is not supported: the Remote Script targets the Python 3.11 that Live 12 embeds.
</details>

<details>
<summary><b>Do I need Max for Live?</b></summary>

No. DarkLive is a MIDI Remote Script — the same kind of script that drives Push and other
controllers — so it runs in every edition.
</details>

<details>
<summary><b>Which AI apps can use it?</b></summary>

Claude Code and Claude Desktop; the installer sets up both, including the skill. Any MCP client
that starts a local (stdio) server works too: run `darklive-mcp`
([mcp_server/README.md](mcp_server/README.md)).
</details>

<details>
<summary><b>Can Claude hear my music?</b></summary>

Not directly. It reads what Live knows (notes, devices, parameters, levels), checks harmony with
`live_theory_analyze` and measures bounced audio with `live_audio_analyze`. Your ears still have
the final say.
</details>

<details>
<summary><b>Will it mess up my set?</b></summary>

Every change is one undo step (Cmd/Ctrl+Z). Delete tools only show what they would remove until
you confirm, and the skill tells Claude to ask before overwriting your material. Work on a copy
of an important set anyway, and save it yourself — Live's API cannot save.
</details>

<details>
<summary><b>Is it safe to run?</b></summary>

By default Live only accepts connections from the same computer, with a random token. LAN mode
is opt-in and still needs the token. Python-in-Live (`live_eval_python`) is off unless you
install with `--allow-eval`, and `"read_only": true` in the Remote Script's `config.json`
refuses every change.
</details>

<details>
<summary><b>Is it free?</b></summary>

DarkLive is free and open source (MIT). You need Ableton Live 12 and a Claude plan; Splice is
optional (search is free, downloads use your credits).
</details>

<details>
<summary><b>How does it compare with other Ableton MCP servers?</b></summary>

Beyond transport, tracks, clips and notes, DarkLive covers the browser, devices and racks,
third-party plug-in parameters without *Configure*, automation in clips and the arrangement,
song structure, routing and side-chains, resampling, theory and audio analysis, Splice,
two-computer setups and direct access to the Live Object Model.
</details>

<details>
<summary><b>Something does not work</b></summary>

Script not listed in Live, port in use, token mismatch, firewall, timeouts, missing plug-in
parameters, where `Log.txt` lives: [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).
`python tests/integration_check.py` checks a real Live end to end and cleans up after itself.
</details>

## 🛠️ Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e "mcp_server[dev]"
.venv/bin/python -m pytest -q tests      # simulated Live in tests/live_stub — no Ableton needed
```

- Handlers (`remote_script/DarkLive/handlers/*.py`) and tools (`mcp_server/darklive_mcp/tools/*.py`)
  are auto-discovered: add a file, never edit a registry.
- The Remote Script is standard-library only and Python 3.11 compatible; shared argument parsing
  lives in `remote_script/DarkLive/resolve.py`.
- After changing a tool, regenerate the reference: `.venv/bin/python installers/gen_tools_doc.py`.

**Contributing:** issues and pull requests are welcome. Run the tests before sending a change and
include the Live version and OS in bug reports (`live_status` prints both).

## 📄 License

[MIT](LICENSE) © 2026 [Vilenchik](https://github.com/Vilenchik)

<sub>DarkLive is an independent project, not affiliated with or endorsed by Ableton, Anthropic,
Splice or any plug-in maker. Ableton and Live are trademarks of Ableton AG; other product names
belong to their owners.</sub>
