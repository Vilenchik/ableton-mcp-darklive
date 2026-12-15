# DarkLive

Ableton Live 12 control plugin for Claude: a Python MIDI Remote Script (`remote_script/DarkLive`,
stdlib only, Python 3.11 inside Live) + an MCP server (`mcp_server/darklive_mcp`, FastMCP, stdio).
Open source (MIT). Overview: `README.md`.

- DarkLive defaults: port 9879 (beacon 9889) so it can run next to another Ableton MCP server (e.g. port 9877);
  `allow_eval` off; `read_only` (config.json / `DARKLIVE_READ_ONLY`) refuses every mutating
  command in `dispatcher.py`. Destructive tools (`live_tracks_delete`, `live_device_delete`,
  `live_clip_delete`, `live_scene_delete`, `live_arrangement_delete_clip`, `live_cue_delete`,
  `live_automation_clear`) take `confirm=false` by default and only preview
  (`tools/__init__.py: confirm_gate`) — keep that for any new destructive tool.
- DarkLive additions live in `handlers/extras.py` + `tools/extras.py` (take lanes),
  parameter synonyms in `handlers/devices.py`
  (`PARAMETER_SYNONYMS`), the side-chain probe in `handlers/routing.py` (`sidechain_prefix`);
  tests in `tests/test_darklive_extras.py`. Composition tools (`tools/compose.py`: Euclid,
  Pärt/Reich/Glass processes, neo-Riemannian harmony, theory, motifs, `.mid` import/export,
  `live_device_check_sound`) wrap `darklive_mcp/compose/` (pure Python) and
  `darklive_mcp/midifile.py` (stdlib SMF); tests in `tests/test_darklive_compose.py`.
- Spec: `docs/ARCHITECTURE.md` (components, layout, threading, LOM paths, serialization, tool naming)
  and `docs/PROTOCOL.md` (wire protocol); limits of the Live API: `docs/LIVE_API_NOTES.md`.
  Check every new LOM call against a dump of the real API before writing it — make one with
  `tests/dump_live_api.py` (follow actions, save, macro mapping are NOT in the API; checked on
  Live 12.4.6). The Session "carrier clip" trick for arrangement automation does NOT work on
  12.4.6 (envelope dropped on tracks with devices) -- use automation.record, which presses
  Back to Arrangement first (tools/automation.py).
- Git: branch `main` on GitHub (`Vilenchik/ableton-mcp-darklive`). Commit after a working change
  with tests green; CI (`.github/workflows/tests.yml`) runs the suite on Windows and Linux (macOS only once the repo is public or by hand: private macOS minutes cost 10x), plus Python 3.10 with `mcp` 1.x (the `FastMCP` path).
- Tests (Windows): `.venv\Scripts\python -m pytest -q tests` (fake `Live` package in
  `tests/live_stub`). Set up with `uv venv -p 3.11 .venv` and
  `uv pip install -p .venv -e ".\mcp_server[dev]"`.
- Real Live (when running): `.venv\Scripts\python tests\integration_check.py --scenario beat
  --scenario arrangement --no-play` (temporary `LB_` tracks, deleted again). Dev loop:
  `tests/live_dev.py sync [--modules X]` hot-reloads handlers; `server.py`/`dispatcher.py`/
  `config.py` changes need a Live restart.
- Handlers (`remote_script/DarkLive/handlers/*.py`) and MCP tools (`mcp_server/darklive_mcp/tools/*.py`)
  are auto-discovered: add a file, never edit a registry list.
- Shared argument parsing lives in `remote_script/DarkLive/resolve.py` (track/device/parameter
  resolvers behind `ctx.track`/`ctx.device`/`ctx.parameter`, colours, signatures,
  bars.beats.sixteenths, `detail`, paging). Use it; never re-implement a resolver in a handler.
- Tool names: `live_<area>_<verb>`, singular area (exceptions: `live_tracks_*`, system entry points).
  Every bridge command needs a tool or a `COVERED_BY` entry in `installers/gen_tools_doc.py`.
- After changing tools or commands: `.venv\Scripts\python installers\gen_tools_doc.py` regenerates
  `docs/TOOLS.md` (`tests/test_consistency.py` fails when it is stale). A new tool with required
  arguments needs a `SAMPLE_ARGS` entry in `tests/test_consistency.py`.
- The installed `mcp` is 2.x (`MCPServer`); tool modules get the app from `register(mcp, bridge)`,
  return `Any`, and never raise (`bridge_call` / `tool_error`).
- Analysis lives MCP-side only: `mcp_server/darklive_mcp/theory.py` and `audio_analysis.py`
  (optional `audio` extra) behind `tools/analysis.py`. Musical know-how for Claude is
  `.claude/skills/darklive/PRODUCTION.md`; a test checks that every `live_*` name in it exists.
- Cross-platform (Windows + macOS) always. No third-party imports inside `remote_script/`.
