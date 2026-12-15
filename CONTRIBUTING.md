# Contributing to DarkLive

Bug reports, Live-version findings and pull requests are welcome.

## Set up

```bash
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive
cd DarkLive
uv venv -p 3.11 .venv
uv pip install -p .venv -e "./mcp_server[dev,audio]"
```

Run the tests (no Ableton needed — a simulated `Live` package lives in `tests/live_stub`):

```bash
.venv/bin/python -m pytest -q tests          # Windows: .venv\Scripts\python -m pytest -q tests
```

With Live running and DarkLive enabled as a Control Surface:

```bash
.venv/bin/python tests/integration_check.py --scenario beat --scenario arrangement --no-play
```

It creates temporary `LB_` tracks and deletes them again. `tests/live_dev.py sync` hot-reloads
handler modules into a running Live; changes to `server.py`, `dispatcher.py` or `config.py` need a
Live restart. MCP-side changes need a restart of the AI app.

## Layout

- `remote_script/DarkLive/` — the Remote Script inside Live. **Standard library only** (Live's
  Python 3.11), Windows and macOS.
- `mcp_server/darklive_mcp/` — the MCP server.
- Handlers (`remote_script/DarkLive/handlers/*.py`) and tools (`mcp_server/darklive_mcp/tools/*.py`)
  are discovered automatically: add a file, never edit a registry list.
- Specs: [ARCHITECTURE.md](docs/ARCHITECTURE.md), [PROTOCOL.md](docs/PROTOCOL.md), limits of the
  Live API: [LIVE_API_NOTES.md](docs/LIVE_API_NOTES.md).

## Rules for changes

- Check every new Live Object Model call against a dump of the real API
  (`tests/dump_live_api.py`) and on a running Live before relying on it.
- Use the shared resolvers in `remote_script/DarkLive/resolve.py` for track/device/parameter
  arguments; do not write new ones in a handler.
- Tool names: `live_<area>_<verb>`. Every bridge command needs a tool or a `COVERED_BY` entry in
  `installers/gen_tools_doc.py`.
- Tools return errors (`bridge_call` / `tool_error`), they never raise.
- Anything that deletes takes `confirm=false` by default and only previews.
- After changing tools or commands, regenerate the reference:
  `.venv/bin/python installers/gen_tools_doc.py` (`tests/test_consistency.py` fails on a stale
  `docs/TOOLS.md`). A new tool with required arguments needs a `SAMPLE_ARGS` entry there.
- Add tests next to the change and note it under *Unreleased* in [CHANGELOG.md](CHANGELOG.md).

## Reporting a bug

Use the issue template. Include the output of `live_status` (it shows both versions), your OS,
Live version and edition, the MCP client, and the DarkLive lines from Live's `Log.txt`
([where to find it](docs/TROUBLESHOOTING.md#where-is-logtxt)). Remove tokens before posting.

Security problems: see [SECURITY.md](SECURITY.md), not public issues.
