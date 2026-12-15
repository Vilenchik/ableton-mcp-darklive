"""live_chain_apply: recipe validation, dry run, and a real build on the stub set over TCP."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

import Live
from live_stub_ext import routing as routing_ext

_TESTS = Path(__file__).resolve().parent
for _path in (str(_TESTS.parent / "mcp_server"), str(_TESTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from darklive_mcp.client import BridgeClient  # noqa: E402
from darklive_mcp.server import create_app  # noqa: E402
from darklive_mcp.tools.chains import normalize_recipe  # noqa: E402

_APP = create_app(BridgeClient(host="127.0.0.1", port=9, timeout=10.0))


def tool(tool_name, **args):
    result = asyncio.run(_APP.call_tool(tool_name, args))
    content = getattr(result, "content", None)
    if content is None:
        content = result[0] if isinstance(result, tuple) else result
    return json.loads("\n".join(b.text for b in content if getattr(b, "type", None) == "text"))


@pytest.fixture()
def real_routing():
    uninstall = routing_ext.install(Live)
    try:
        yield routing_ext
    finally:
        uninstall()


def by_name(song, name):
    return [t for t in song.tracks if t.name == name][0]


# --------------------------------------------------------------------------- recipe format

def test_normalize_recipe_accepts_lists_dicts_and_bare_names():
    plan, problems = normalize_recipe(["Saturator", {"plugin": "Pro-Q 4", "expose": ["Output Level"]}])
    assert problems == []
    assert [s["_source"] for s in plan["steps"]] == ["device", "plugin"]
    plan, problems = normalize_recipe({"name": "Dark bass", "track_type": "midi",
                                       "devices": [{"device": "Operator"}]})
    assert problems == [] and plan["name"] == "Dark bass" and plan["track_type"] == "midi"


@pytest.mark.parametrize("recipe,needle", [
    ([], "no devices"),
    ({"devices": [{"device": "EQ Eight", "plugin": "Pro-Q 4"}]}, "exactly one"),
    ([{"device": "EQ Eight", "params": ["Gain"]}], "params must be a dict"),
    ([{"device": "EQ Eight", "expose": ["Gain"]}], "expose only applies"),
    ([{"device": "EQ Eight", "colour": "red"}], "unknown keys colour"),
    ({"devices": ["Reverb"], "track_type": "group"}, "track_type"),
    ([{"device": "Compressor", "sidechain": True}], "sidechain must be"),
])
def test_bad_recipes_are_rejected_before_touching_live(recipe, needle):
    result = tool("live_chain_apply", recipe=recipe)
    assert result["type"] == "bad_args" and needle in result["error"], result


def test_non_list_recipe_is_a_problem():
    assert "must be a list" in normalize_recipe(42)[1][0]


def test_dry_run_shows_the_plan():
    result = tool("live_chain_apply", dry_run=True, recipe={"name": "Vocal", "devices": [
        {"device": "EQ Eight", "params": {"1 Frequency A": "120 Hz"}},
        {"plugin": "Pro-Q 4", "expose": ["Band 1 Frequency", "Output Level"]},
        {"device": "Compressor", "sidechain": "Kick"}]})
    assert result["dry_run"] is True and result["ok"] is True and result["recipe"] == "Vocal"
    assert [s["source"] for s in result["steps"]] == ["device", "plugin", "device"]
    assert result["steps"][1]["expose"] == 2 and result["steps"][2]["sidechain"] == "Kick"


# --------------------------------------------------------------------------- real build

def test_chain_is_built_on_a_new_track_and_failures_are_reported(tcp_bridge, song):
    _APP.bridge.switch(host="127.0.0.1", port=tcp_bridge.port, token="")
    result = tool("live_chain_apply", new_track="audio", track_name="LB Chain", recipe={
        "name": "test chain", "devices": [
            {"device": "Saturator", "params": {"Param 1": 0.25}, "name": "Sat"},
            {"device": "EQ Eight", "params": {"Param 2": 0.75, "Nope": 1}},
            {"device": "No Such Device", "optional": True},
            {"device": "Utility", "active": False},
        ]})
    track = by_name(song, "LB Chain")
    assert result["created_track"]["type"] == "audio"
    assert [d.name for d in track.devices] == ["Sat", "EQ Eight", "Utility"]
    assert track.devices[0].parameters[1].value == 0.25
    assert track.devices[1].parameters[2].value == 0.75  # the good one still lands
    assert track.devices[2].is_active is False
    assert result["ok"] is False
    assert len(result["problems"]) == 1 and "Nope" in result["problems"][0]
    assert result["notes"] and "No Such Device" in result["notes"][0]
    steps = {s["step"]: s for s in result["steps"]}
    assert steps[2]["failed"][0]["parameter"] == "Nope"
    assert steps[1]["device"]["path"].endswith(".devices[0]")


def test_existing_compressor_gets_its_side_chain(tcp_bridge, song, real_routing):
    _APP.bridge.switch(host="127.0.0.1", port=tcp_bridge.port, token="")
    tool("live_tracks_create", type="audio", name="LB Kick")
    tool("live_tracks_create", type="audio", name="LB Bass")
    bass = by_name(song, "LB Bass")
    real_routing.add_compressor(bass)
    result = tool("live_chain_apply", track="LB Bass", recipe=[
        {"use": "Compressor", "params": {"Ratio": 0.5}, "sidechain": "LB Kick"}])
    assert result["ok"] is True, result
    assert result["steps"][0]["via"] == "existing"
    assert result["steps"][0]["sidechain"]["source"] == "LB Kick"
    assert bass.devices[0].parameters[2].value == 0.5


def test_stop_on_error_stops(tcp_bridge, song):
    _APP.bridge.switch(host="127.0.0.1", port=tcp_bridge.port, token="")
    tool("live_tracks_create", type="audio", name="LB Stop")
    result = tool("live_chain_apply", track="LB Stop", stop_on_error=True, recipe=[
        "No Such Device", "Utility"])
    assert result["ok"] is False and len(result["steps"]) == 1
    assert len(by_name(song, "LB Stop").devices) == 0


# --------------------------------------------------------------------------- properties

@pytest.mark.parametrize("properties,needle", [
    ({}, "non-empty dict"),
    (["unison_mode"], "non-empty dict"),
    ({"unison_mode": None}, "must be a number"),
    ({"unison_mode": ["classic"]}, "must be a number"),
])
def test_bad_properties_are_rejected(properties, needle):
    result = tool("live_chain_apply", recipe=[{"device": "Wavetable", "properties": properties}])
    assert result["type"] == "bad_args" and needle in result["error"], result
    dry = tool("live_chain_apply", dry_run=True,
               recipe=["Utility", {"device": "Wavetable", "properties": properties}])
    assert dry["ok"] is False and needle in dry["problems"][0], dry


def test_dry_run_counts_properties():
    result = tool("live_chain_apply", dry_run=True, recipe=[
        {"device": "Wavetable", "properties": {"unison_mode": "classic", "poly_voices": 7},
         "params": {"Volume": "-6 dB"}}])
    assert result["ok"] is True and result["steps"][0]["properties"] == 2


def test_properties_are_set_before_params(tcp_bridge, song):
    from live_stub_ext import device_classes as classes_ext
    classes = classes_ext.install(Live)
    _APP.bridge.switch(host="127.0.0.1", port=tcp_bridge.port, token="")
    tool("live_tracks_create", type="midi", name="LB Props")
    wavetable = classes.add_wavetable(by_name(song, "LB Props"))
    result = tool("live_chain_apply", track="LB Props", recipe=[
        {"use": 0, "properties": {"oscillator_1_wavetable_category": "collection",
                                  "oscillator_1_wavetable_index": "Bells",
                                  "unison_mode": "Classic", "poly_voices": 7}}])
    assert result["ok"] is True, result
    assert wavetable.oscillator_1_wavetable_index == 1 and int(wavetable.unison_mode) == 1
    assert result["steps"][0]["properties"]["oscillator_1_wavetable_index"] == "Bells"
    bad = tool("live_chain_apply", track="LB Props", recipe=[
        {"use": 0, "properties": {"no_such_property": 1}}])
    assert bad["ok"] is False and "properties" in bad["problems"][0]
    assert "properties_error" in bad["steps"][0]
