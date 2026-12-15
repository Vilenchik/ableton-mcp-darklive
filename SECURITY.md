# Security policy

## Supported versions

Only the latest release gets security fixes.

## Reporting a vulnerability

Please **do not open a public issue**. Report it privately through GitHub:
**Security → Report a vulnerability** on this repository. Include what an attacker can do, the
setup (local or LAN mode, `allow_eval`, token set or not) and steps to reproduce. You will get an
answer within 7 days.

## What DarkLive exposes

The Remote Script inside Ableton Live opens a TCP port (default `127.0.0.1:9879`). Anything that
can talk to it can change the open Live set, so these protections are on by default:

- **Localhost only.** The port listens on `127.0.0.1` unless you switch to LAN mode.
- **Token.** The installer writes a random token into the Remote Script's `config.json` and the
  MCP client's settings; it is compared in constant time. A connection that does not send it
  within a few seconds is closed and does not hold a client slot.
- **LAN mode needs a token.** With a host other than loopback and no token the Remote Script
  refuses to start the server.
- **No code execution by default.** `live_eval_python` runs only with `allow_eval: true` **and** a
  token set.
- **`read_only` mode** refuses every command that changes the set.
- **Destructive tools preview first** and act only with `confirm=true`; every change is one undo
  step in Live.

In scope: authentication bypass, reaching eval without `allow_eval`, reading or writing files
outside what a command documents, crashes of Live caused by crafted messages. Out of scope:
anything that needs the token or local access to the machine already.

Keep the token private: do not paste `config.json`, `~/.darklive/config.json` or your MCP client
config into issues. Details on LAN mode: [docs/NETWORK.md](docs/NETWORK.md).
