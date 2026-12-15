"""DarkLive additions: take lanes, mix-parameter
synonyms, side-chain property probing and the two-step confirmation of destructive tools."""

import asyncio
import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
for _p in (str(_TESTS.parent / "mcp_server"), str(_TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import Live  # noqa: E402

from live_stub import factory  # noqa: E402

from fake_bridge import FakeBridge  # noqa: E402
from darklive_mcp.client import BridgeClient  # noqa: E402
from darklive_mcp.server import create_app  # noqa: E402

from DarkLive.handlers import routing as routing_module  # noqa: E402


def run(bridge, cmd, **args):
    response = bridge.dispatch({"id": "t", "cmd": cmd, "args": args})
    assert response["ok"], response
    return response["result"]


def fail(bridge, cmd, **args):
    response = bridge.dispatch({"id": "t", "cmd": cmd, "args": args})
    assert not response["ok"], response
    return response["error"]


def call_tool(app, name, args=None):
    result = asyncio.run(app.call_tool(name, args or {}))
    content = getattr(result, "content", None)
    if content is None:
        content = result[0] if isinstance(result, tuple) else result
    text = "\n".join(b.text for b in content if getattr(b, "type", None) == "text")
    try:
        return json.loads(text)
    except ValueError:
        return text


# --------------------------------------------------------------------------
# take lanes
# --------------------------------------------------------------------------

def test_take_lanes_create_rename_list_and_midi_clip(bridge, song):
    assert run(bridge, "takes.list", track="Bass")["lanes"] == []
    created = run(bridge, "takes.create", track="Bass", name="Comp A")
    assert created["lane"] == {"index": 0, "name": "Comp A", "clip_count": 0}
    run(bridge, "takes.rename", track="Bass", lane="Comp A", name="Best")
    made = run(bridge, "takes.create_clip", track="Bass", lane=0, start="2.1.1", length=4)
    assert made["kind"] == "midi" and made["start"] == 4.0
    assert made["lane"]["name"] == "Best" and made["lane"]["clip_count"] == 1
    listing = run(bridge, "takes.list", track="Bass", include_clips=True)
    assert listing["lanes"][0]["clips"][0]["start_time"] == 4.0


def test_take_clip_needs_the_right_argument_for_the_track_kind(bridge, song):
    run(bridge, "takes.create", track="Bass")
    assert fail(bridge, "takes.create_clip", track="Bass", lane=0, start=0)["type"] == "bad_args"
    run(bridge, "takes.create", track="Vocals")
    error = fail(bridge, "takes.create_clip", track="Vocals", lane=0, start=0, length=4)
    assert error["type"] == "bad_args" and "file_path" in error["message"]
    assert fail(bridge, "takes.rename", track="Bass", lane=5, name="x")["type"] == "not_found"


# --------------------------------------------------------------------------
# parameter synonyms and side-chain probing
# --------------------------------------------------------------------------

def test_mix_synonyms_find_dry_wet_and_valhalla_mix(bridge, song):
    got = run(bridge, "devices.get_parameter", track="Vocals", device="Reverb", parameter="Mix")
    assert got["name"] == "Dry/Wet"
    factory.add_device(song.tracks[1], "ValhallaSupermassive", kind="audio_effect",
                       params=[("Mix", 0.5), ("Delay", 0.3)])
    got = run(bridge, "devices.get_parameter", track="Vocals", device="ValhallaSupermassive",
              parameter="Dry/Wet")
    assert got["name"] == "Mix"


def test_sidechain_prefix_probes_both_property_names():
    class Old(object):
        available_input_routing_types = ()

    class New(object):
        available_sidechain_input_routing_types = ()

    assert routing_module.sidechain_prefix(Old()) == "input"
    assert routing_module.sidechain_prefix(New()) == "sidechain_input"
    assert routing_module.sidechain_prefix(object()) is None


# --------------------------------------------------------------------------
# two-step confirmation of destructive tools
# --------------------------------------------------------------------------

@pytest.fixture()
def fake_app():
    server = FakeBridge().start()
    client = BridgeClient(host=server.host, port=server.port, timeout=5.0)
    try:
        yield create_app(client), server
    finally:
        client.close()
        server.stop()


@pytest.mark.parametrize("tool, args, delete_cmd, preview_cmd", [
    ("live_tracks_delete", {"track": "Bass"}, "tracks.delete", "tracks.get"),
    ("live_device_delete", {"track": "Bass", "device": "Operator"}, "devices.delete",
     "devices.get"),
    ("live_clip_delete", {"track": "Bass", "slot": 0}, "clips.delete", "clips.get"),
    ("live_scene_delete", {"scene": 1}, "scenes.delete", "scenes.get"),
    ("live_arrangement_delete_clip", {"clip": "song.tracks[0].arrangement_clips[0]"},
     "arrangement.delete_clip", "clips.get"),
    ("live_arrangement_delete_clip", {"track": "Bass", "index": 0}, "arrangement.delete_clip",
     "arrangement.list"),
    ("live_cue_delete", {"cue": "Drop"}, "cues.delete", "cues.list"),
    ("live_automation_clear", {"track": "Bass", "slot": 0, "all": True}, "automation.clear",
     "automation.list"),
])
def test_delete_tools_ask_first_and_delete_only_with_confirm(fake_app, tool, args, delete_cmd,
                                                             preview_cmd):
    app, fake = fake_app
    fake.set_result(preview_cmd, {"name": "the target"})
    first = call_tool(app, tool, args)
    assert first["confirm_required"] is True and first["found"] == {"name": "the target"}
    assert delete_cmd not in [r["cmd"] for r in fake.requests]
    call_tool(app, tool, dict(args, confirm=True))
    assert [r for r in fake.requests if r["cmd"] == delete_cmd]


def test_delete_preview_reports_a_missing_target_as_an_error(fake_app):
    app, fake = fake_app
    fake.set_error("tracks.get", "not_found", "no track named 'Nope'")
    result = call_tool(app, "live_tracks_delete", {"track": "Nope"})
    assert result["type"] == "not_found" and "confirm_required" not in result


# --------------------------------------------------------------------------
# read-only mode
# --------------------------------------------------------------------------

def test_read_only_mode_refuses_changes_but_allows_reading(bridge, song):
    bridge.config.read_only = True
    try:
        error = fail(bridge, "tracks.delete", track="Bass")
        assert error["type"] == "forbidden" and "read-only" in error["message"]
        assert run(bridge, "tracks.list")
        assert song.tracks[0].name == "Bass"
    finally:
        bridge.config.read_only = False
