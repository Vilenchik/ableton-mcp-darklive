<div align="center">

# DarkLive

### Make music in Ableton Live 12 by talking to Claude

An MCP server that gives Claude (or any MCP client: Codex, Gemini CLI, Cursor, VS Code …) real hands inside Live: tracks, clips, MIDI, drums, chords,
devices, plug-ins, automation, arrangement, mixing and audio analysis.

[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Ableton Live 12](https://img.shields.io/badge/Ableton%20Live-12-orange)](https://www.ableton.com/live/)

[**Quick start**](#quick-start) ·
[**Tool reference**](docs/TOOLS.md) ·
[**FAQ**](#faq) ·
[**По-русски**](README_RU.md)

</div>

---

## What it feels like

> **You:** Make an 8-bar house beat at 124 BPM: a 909 kit, an off-beat sub bass on Am–F–C–G and
> a warm pad playing the chords. Keep the levels sensible.
>
> **Claude:** *sets the tempo, loads the 909 Core Kit, writes the drum pattern, loads a sub
> bass and a pad from Live's browser, writes the bassline and the chords with smooth voice
> leading, sets the levels in dB and names everything.* — 17 tool calls, each one undo step.
>
> **You:** Turn it into a full track: intro, a build-up with a clap roll and a filter sweep, the
> drop, a breakdown, a second build and drop, and an outro. Add locators.
>
> **Claude:** *writes the variations into scenes, sweeps the pad's filter through the build, lays
> out all seven sections in one call and adds the locators.*

## Highlights

- **186 tools** — tracks, clips, notes, devices, browser, arrangement, routing, recording, plus raw Live Object Model access.
- **Musical input** — drums by pad name, chords from symbols or Roman numerals, values in dB, Hz, ms.
- **Plug-ins without Configure** — Serum 2, Pro-Q 4, Ozone, Neutron, RC-20, ShaperBox, Valhalla ([list](docs/PLUGINS.md)).
- **Analysis** — theory check for MIDI; LUFS, spectrum and stereo of a bounce, against a reference.
- **Arrangement automation** — recorded into Arrangement lanes in real time.
- **Safe** — one undo step per change, delete needs confirmation, token-protected.
- **Two computers and Splice** — Live and the AI app on different machines; samples via Splice's MCP.

## Quick start

You need **Ableton Live 12** (any edition), **Python 3.10+** ([python.org](https://www.python.org/downloads/))
and **git** ([git-scm.com](https://git-scm.com/downloads)), plus an AI app with MCP support.

### 1. Download

```bash
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive
cd DarkLive
```

No git? **Code → Download ZIP** on this page, unzip it into a folder you keep and open a terminal
in it.

### 2. Run the installer

macOS:

```bash
./installers/install.sh
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File installers\install.ps1
```

It copies the Remote Script into Live's User Library, writes a config with a random token,
installs the MCP server into `~/.darklive/venv` and registers it with Claude Desktop and Claude
Code. No Python 3.10+? Add `--uv` and the installer fetches it with [uv](https://docs.astral.sh/uv/).
`--dry-run` shows every step without changing anything. To update later: `git pull`, then run
the installer again (it keeps your token and settings).

### 3. Connect your AI app

**Claude Desktop / Claude Code** — already done. Restart Claude Desktop or open a new Claude Code
session. In Claude Desktop also upload the skill: **Settings → Capabilities → Skills → Upload
skill →** `~/.darklive/darklive-skill.zip`.

**Any other MCP client** — add the installed server to its MCP config. The command is

- macOS: `~/.darklive/venv/bin/darklive-mcp`
- Windows: `%USERPROFILE%\.darklive\venv\Scripts\darklive-mcp.exe`

It needs no arguments (the token is read from `~/.darklive/config.json`).

| App | Command or config file |
|---|---|
| OpenAI Codex CLI | `codex mcp add darklive -- <command>` |
| Gemini CLI | `gemini mcp add darklive <command>` |
| Cursor | `~/.cursor/mcp.json` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| VS Code (Copilot agent mode) | `.vscode/mcp.json` — key `"servers"` instead of `"mcpServers"` |
| Cline, Zed, Continue, LM Studio … | the app's MCP settings |

```json
{ "mcpServers": { "darklive": { "command": "<command>" } } }
```

Then restart the app. Other clients can load the workflow guide Claude gets as a skill from the
MCP resources `darklive://skill` and `darklive://production`. DarkLive is tested with Claude;
other clients use the same protocol but are not tested.

### 4. Turn it on in Ableton Live

1. Restart Live.
2. **Settings (Preferences) → Link, Tempo & MIDI → Control Surface** — pick **DarkLive** in a free
   slot, Input and Output: **None**.
3. The status bar shows `DarkLive … ready on port 9879`.

### 5. Check

Ask your AI app: *"run live_status"*. It should answer with your Live version. Then try:

> *Make a 4-bar house beat at 124 BPM with a 909 kit, a sub bass following Am–F–C–G and a pad
> on the chords, then loop it.*

Problems: [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). All flags and manual setup:
[INSTALL.md](docs/INSTALL.md).

### Or let an AI agent install it

Paste this into an agent that can run commands (Claude Code, Codex CLI, Gemini CLI, Cursor):

```text
Install DarkLive, the MCP server for Ableton Live 12, on this computer.
1. Clone https://github.com/Vilenchik/ableton-mcp-darklive.git into a folder named DarkLive in
   my home directory (if it already exists, run git pull there instead).
2. Run the installer for this OS from that folder: ./installers/install.sh on macOS,
   powershell -ExecutionPolicy Bypass -File installers\install.ps1 on Windows.
   If it says Python 3.10+ is missing, run it again with --uv.
3. If you are not Claude, add the installed server to your own MCP config under the name
   "darklive": ~/.darklive/venv/bin/darklive-mcp on macOS,
   %USERPROFILE%\.darklive\venv\Scripts\darklive-mcp.exe on Windows, no arguments.
4. Show me the installer's summary, then tell me what is left to do by hand: restart the app,
   and in Ableton Live pick DarkLive under Settings → Link, Tempo & MIDI → Control Surface.
```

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
    C["Claude<br/>Code · Desktop · any MCP client"]
    M["darklive-mcp<br/>MCP server · Python 3.10+<br/>186 tools"]
    R["DarkLive Remote Script<br/>inside Ableton Live 12<br/>runs on Live's main thread"]
    S["Splice MCP<br/>(official, optional)"]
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

## Tools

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

## Plug-ins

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

## Two computers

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

## Splice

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

## Limitations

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

## FAQ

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

Claude Code and Claude Desktop are set up by the installer, including the skill. Codex, Gemini
CLI, Cursor, VS Code, Windsurf and any other MCP client that starts a local (stdio) server work
too — see [Quick start, step 3](#3-connect-your-ai-app).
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

## Development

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

## License

[MIT](LICENSE) © 2026 [Vilenchik](https://github.com/Vilenchik)

<sub>DarkLive is an independent project, not affiliated with or endorsed by Ableton, Anthropic,
Splice or any plug-in maker. Ableton and Live are trademarks of Ableton AG; other product names
belong to their owners.</sub>
