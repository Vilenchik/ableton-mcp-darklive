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
- **Two computers and Splice** — Live and the AI app on different machines ([network](docs/NETWORK.md)); samples via Splice's MCP.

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

Live hides the parameters of big plug-ins until you add them by hand with *Configure*.
DarkLive does it for you: `live_plugin_expose` loads the plug-in with the parameters you need,
then they are set like any other (`"Filter 1 Freq": "800 Hz"`).

| Works right away | Through `live_plugin_expose` |
|---|---|
| Valhalla, iZotope Neoverb and Relay, all Live devices | Serum 2, FabFilter Pro-Q 4, iZotope Ozone 12, Neutron 5, Trash, Glitch 2, RC-20 Retro Color v2, ShaperBox 3 |

Other VST3 plug-ins: map them once with `live_plugin_param_map`. Details: [docs/PLUGINS.md](docs/PLUGINS.md).

## Limitations

Live's API does not allow some things, so DarkLive cannot do them either:

- save the set, export audio, freeze or flatten — a section can be bounced to a track in real time
  with `live_record_resample`;
- create track groups, map rack macros, use follow actions;
- read Arrangement automation back — it can only be recorded;
- expose more than 128 plug-in parameters at once; AU and VST2 plug-ins need *Configure* by hand.

The AI cannot hear the music: it works from notes, parameters, meters and audio analysis, so the
final judgement is yours. More: [docs/LIVE_API_NOTES.md](docs/LIVE_API_NOTES.md).
