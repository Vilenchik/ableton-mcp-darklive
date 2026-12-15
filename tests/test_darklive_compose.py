"""DarkLive composition tools: generators, harmony, theory,
motifs, MIDI files and the sound check — end to end through the MCP app and the fake Live."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

import Live
from live_stub_ext import mixer_meters

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))

from darklive_mcp import midifile  # noqa: E402
from darklive_mcp.client import BridgeClient  # noqa: E402
from darklive_mcp.server import create_app  # noqa: E402
from darklive_mcp.tools.compose import transform_phrase  # noqa: E402
from DarkLive.handlers import automation as automation_module  # noqa: E402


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


@pytest.fixture
def app(tcp_bridge):
    client = BridgeClient(host="127.0.0.1", port=tcp_bridge.port, timeout=5.0)
    try:
        yield create_app(client)
    finally:
        client.close()


@pytest.fixture
def fresh_recorder():
    """automation.record keeps its pass in module state: isolate the test."""
    automation_module._RECORDER.update(current=None, last=None)
    yield
    automation_module._RECORDER.update(current=None, last=None)


def clip_notes(app, track, slot):
    result = call_tool(app, "live_clip_get_notes", {"track": track, "slot": slot})
    return [tuple(row[:4]) for row in result["notes"]]


# --------------------------------------------------------------------------- generators

def test_euclid_writes_a_tresillo_into_an_empty_slot(app, song):
    assert not song.tracks[0].clip_slots[2].has_clip
    result = call_tool(app, "live_compose_euclid",
                       {"pulses": 3, "steps": 8, "pitch": 36, "repeat": 2,
                        "track": "Bass", "slot": 2})
    assert result["layers"] == [{"pattern": "x..x..x.", "name": "tresillo"}]
    assert result["written"]["created"] is True
    starts = [row[1] for row in clip_notes(app, "Bass", 2)]
    assert starts == [0.0, 0.75, 1.5, 2.0, 2.75, 3.5]


def test_euclid_layers_return_notes_without_a_target(app):
    result = call_tool(app, "live_compose_euclid", {"layers": [
        {"pulses": 4, "steps": 16, "pitch": "C1"},
        {"pulses": 2, "steps": 16, "pitch": 38, "rotation": 4}]})
    assert [layer["pattern"] for layer in result["layers"]] == [
        "x...x...x...x...", "....x.......x..."]
    assert len(result["notes"]) == 6 and result["notes"][0][0] in ("C1", 38)
    error = call_tool(app, "live_compose_euclid", {"pulses": 9, "steps": 8})
    assert error["type"] == "bad_args"


def test_tintinnabuli_voice_from_a_clip(app):
    source = clip_notes(app, "Bass", 0)
    result = call_tool(app, "live_compose_process",
                       {"technique": "tintinnabuli", "triad": "A minor", "track": "Bass",
                        "slot": 0})
    assert result["triad_used"] == "A minor"
    assert len(result["notes"]) == len(source)
    assert all(row[0] % 12 in (9, 0, 4) for row in result["notes"])


def test_additive_process_from_given_notes(app):
    result = call_tool(app, "live_compose_process",
                       {"technique": "additive", "repetitions_per_stage": 1,
                        "notes": [[60, 0, 1], [62, 1, 1], [63, 2, 1]]})
    assert len(result["notes"]) == 1 + 2 + 3
    assert call_tool(app, "live_compose_process", {"technique": "nope", "notes": [[60, 0, 1]]}
                     )["type"] == "bad_args"


# --------------------------------------------------------------------------- harmony

def test_harmony_explore_actions(app):
    neighbors = call_tool(app, "live_harmony_explore", {"action": "neighbors", "chord": "C"})
    assert {k: v["chord"] for k, v in neighbors["neighbors"].items()} == {
        "P": "C minor", "L": "E minor", "R": "A minor"}
    path = call_tool(app, "live_harmony_explore",
                     {"action": "path", "chord": "C minor", "to_chord": "Ab major"})
    assert path["found"] and path["path"][0] == "C minor" and path["path"][-1] == "Ab major"
    classified = call_tool(app, "live_harmony_explore",
                           {"action": "classify", "chords": ["C", "Cm", "Ab", "Abm"]})
    assert "hexatonic" in classified["classification"]
    mediants = call_tool(app, "live_harmony_explore", {"action": "mediants", "chord": "Am"})
    assert len(mediants["cinematic_picks"]) == 2
    assert call_tool(app, "live_harmony_explore", {"action": "neighbors", "chord": "H#"}
                     )["type"] == "bad_args"


# --------------------------------------------------------------------------- theory

def test_theory_check_and_next_chord(app):
    check = call_tool(app, "live_theory_check", {"track": "Bass", "slot": 0})
    assert check["scale"]["top_match"]["key"]
    assert "issue_count" in check["issues"]
    nxt = call_tool(app, "live_theory_next_chord",
                    {"track": "Bass", "slot": 0, "key": "A minor", "style": "modal"})
    assert nxt["key"] == "A minor" and nxt["suggestions"]
    assert all("midi_pitches" in s for s in nxt["suggestions"])


def test_harmonize_writes_a_bass_line(app, song):
    melody = clip_notes(app, "Bass", 0)
    result = call_tool(app, "live_theory_harmonize",
                       {"track": "Bass", "slot": 0, "key": "A minor", "parts": ["bass"],
                        "target_track": "Bass", "target_slot": 3})
    assert result["written"]["created"] is True
    assert len(clip_notes(app, "Bass", 3)) == len(melody)
    returned = call_tool(app, "live_theory_harmonize", {"track": "Bass", "slot": 0})
    assert set(returned["parts"]) == {"bass", "tenor", "alto"}
    assert call_tool(app, "live_theory_harmonize",
                     {"track": "Bass", "slot": 0, "parts": ["soprano"]})["type"] == "bad_args"


def test_countermelody_stays_in_range(app):
    melody = clip_notes(app, "Bass", 0)
    result = call_tool(app, "live_theory_countermelody",
                       {"track": "Bass", "slot": 0, "range_low": 60, "range_high": 79})
    assert len(result["notes"]) == len(melody)
    assert all(60 <= row[0] <= 79 for row in result["notes"])


def test_empty_source_clip_is_an_invalid_state(app):
    call_tool(app, "live_clip_create", {"track": "Bass", "slot": 3, "length": 4})
    result = call_tool(app, "live_theory_check", {"track": "Bass", "slot": 3})
    assert result["type"] == "invalid_state"


# --------------------------------------------------------------------------- motifs

def test_transform_phrase_keeps_the_rhythm():
    phrase = [{"pitch": 60, "start_time": 4.0, "duration": 1.0, "velocity": 100},
              {"pitch": 63, "start_time": 5.0, "duration": 0.5, "velocity": 90},
              {"pitch": 67, "start_time": 5.5, "duration": 1.5, "velocity": 80}]
    inv = transform_phrase(phrase, "inversion")
    assert [n["pitch"] for n in inv] == [60, 57, 53]
    assert [n["start_time"] for n in inv] == [0.0, 1.0, 1.5]
    retro = transform_phrase(phrase, "retrograde")
    assert [(n["pitch"], n["start_time"]) for n in retro] == [(67, 0.0), (63, 1.5), (60, 2.0)]
    aug = transform_phrase(phrase, "augmentation")
    assert [n["duration"] for n in aug] == [2.0, 1.0, 3.0]
    assert [n["pitch"] for n in transform_phrase(phrase, "register_shift_down")] == [48, 51, 55]


def test_motif_tools(app):
    found = call_tool(app, "live_motif_find",
                      {"clips": [{"track": "Bass", "slot": 0}, {"track": "Bass", "slot": 1}],
                       "summary_only": True})
    assert found["clips"] == 2 and "motifs" in found
    from_intervals = call_tool(app, "live_motif_transform",
                               {"transformation": "inversion", "intervals": [3, 4, -2],
                                "reference_pitch": 60})
    assert [row[0] for row in from_intervals["notes"]] == [60, 57, 53, 55]
    written = call_tool(app, "live_motif_transform",
                        {"transformation": "retrograde", "track": "Bass", "slot": 0,
                         "target_track": "Bass", "target_slot": 2})
    assert written["written"]["added"] >= 1


# --------------------------------------------------------------------------- MIDI files

def test_midifile_reads_running_status_and_zero_velocity_offs():
    track = (b"\x00\x90\x3c\x64"      # note on C4
             b"\x60\x3e\x50"          # running status: note on D4 at tick 96
             b"\x60\x3c\x00"          # running status, velocity 0 = C4 off at 192
             b"\x00\x3e\x00"          # D4 off at 192
             b"\x00\xff\x2f\x00")
    data = (b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big")
            + (96).to_bytes(2, "big") + b"MTrk" + len(track).to_bytes(4, "big") + track)
    parsed = midifile.read(data)
    notes = [(n["pitch"], n["start_time"], n["duration"], n["velocity"])
             for n in parsed["tracks"][0]["notes"]]
    assert notes == [(60, 0.0, 2.0, 100), (62, 1.0, 1.0, 80)]
    with pytest.raises(midifile.MidiFileError):
        midifile.read(b"RIFF....")


def test_midi_export_then_import_round_trips(app, tmp_path):
    original = clip_notes(app, "Bass", 0)
    out = tmp_path / "bass.mid"
    exported = call_tool(app, "live_midi_export",
                         {"track": "Bass", "slot": 0, "file_path": str(out)})
    assert exported["notes"] == len(original) and exported["tempo"] == 124.0
    assert call_tool(app, "live_midi_export", {"track": "Bass", "slot": 0,
                                               "file_path": str(out)})["type"] == "invalid_state"
    inspected = call_tool(app, "live_midi_inspect", {"file_path": str(out)})
    assert inspected["tempo"] == 124.0 and inspected["tracks"][1]["notes"] == len(original)
    imported = call_tool(app, "live_midi_import",
                         {"file_path": str(out), "track": "Bass", "slot": 2})
    assert imported["imported"] == len(original)
    copy = clip_notes(app, "Bass", 2)
    assert [(p, round(s, 3), round(d, 3), v) for p, s, d, v in copy] == \
        [(p, round(s, 3), round(d, 3), v) for p, s, d, v in original]
    assert call_tool(app, "live_midi_import", {"file_path": str(tmp_path / "none.mid"),
                                               "track": "Bass", "slot": 2})["type"] == "not_found"


# --------------------------------------------------------------------------- sound check

def test_check_sound_cleans_up_its_scene(app, song):
    meters = mixer_meters.install(Live)
    try:
        scenes_before = len(song.scenes)
        meters.set_meters(song.tracks[0], 0.6, 0.6, 0.6)
        alive = call_tool(app, "live_device_check_sound", {"track": "Bass", "seconds": 0.3})
        assert alive["alive"] is True and alive["peak"] >= 0.6
        assert len(song.scenes) == scenes_before
        assert not song.is_playing
        meters.set_meters(song.tracks[0], 0.0, 0.0, 0.0)
        silent = call_tool(app, "live_device_check_sound", {"track": "Bass", "seconds": 0.3})
        assert silent["alive"] is False and "hint" in silent
        assert len(song.scenes) == scenes_before
    finally:
        meters.uninstall()


def test_check_sound_leaves_the_arrangement_state_as_it_was(app, song):
    song.back_to_arranger = False
    call_tool(app, "live_device_check_sound", {"track": "Bass", "seconds": 0.3})
    assert song.back_to_arranger is False
    song.back_to_arranger = True          # tracks already followed Session clips: keep that
    call_tool(app, "live_device_check_sound", {"track": "Bass", "seconds": 0.3})
    assert song.back_to_arranger is True


def test_automation_record_presses_back_to_arrangement_first(app, song, fresh_recorder):
    song.back_to_arranger = True
    result = call_tool(app, "live_automation_record",
                       {"track": "Bass", "parameter": "volume",
                        "points": [[0, "-30 dB"], [4, "0 dB"]]})
    assert "error" not in result, result
    assert "back_to_arrangement" in result
    assert song.back_to_arranger is False
    automation_module._RECORDER.update(current=None, last=None)
    song.back_to_arranger = False
    quiet = call_tool(app, "live_automation_record",
                      {"track": "Bass", "parameter": "volume",
                       "points": [[0, "-30 dB"], [4, "0 dB"]]})
    assert "back_to_arrangement" not in quiet
    call_tool(app, "live_automation_record", {"action": "stop"})
