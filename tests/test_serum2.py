"""Serum 2 state codec and patch builder (darklive_mcp.serum2)."""

from __future__ import annotations

import json
import os
import struct
import wave
from pathlib import Path

import pytest

from darklive_mcp.serum2 import codec
from darklive_mcp.serum2 import patch as P
from darklive_mcp.tools.chains import normalize_recipe

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "remote_script" / "DarkLive" / "plugin_maps" / "serum2_vst3.json"


def _proc(built: P.Patch) -> dict:
    return codec.decode(built.processor)[1]


# --------------------------------------------------------------------------- codec

def test_cbor_round_trip_keeps_float_widths_and_order():
    value = {"b": 1.5, "a": 0.1, "n": -3, "s": "x", "l": [None, True, False, 2 ** 40],
             "raw": b"\x00\x01", "big": 1e300}
    data = codec.cbor_dumps(value)
    assert codec.cbor_loads(data) == value
    assert list(codec.cbor_loads(data)) == ["b", "a", "n", "s", "l", "raw", "big"]
    assert b"\xfa" + struct.pack(">f", 1.5) in data  # exact -> float32
    assert b"\xfb" + struct.pack(">d", 0.1) in data  # inexact -> float64


def test_template_state_round_trips_byte_identical():
    template = json.loads(MAP.read_text(encoding="utf-8"))["template_state"]
    for part in ("processor", "controller"):
        data = bytes.fromhex(template[part])
        header, raw_size, fmt, frame = codec.parse_container(data)
        raw = codec.zstd_decompress(frame, raw_size)
        body = codec.cbor_loads(raw)
        assert codec.cbor_dumps(body) == raw
        assert codec.build_container(header, raw, fmt, frame) == data


def test_raw_block_zstd_without_zstandard(monkeypatch):
    monkeypatch.setattr(codec, "_zstd", None)
    raw = bytes(range(256)) * 700  # > one 128 KiB block
    frame = codec.zstd_compress(raw)
    assert codec.zstd_decompress(frame, len(raw)) == raw
    header, body = codec.decode(codec.encode({"component": "processor"}, {"x": 1.0}))
    assert body == {"x": 1.0} and header["component"] == "processor"


def test_container_errors():
    with pytest.raises(codec.StateError):
        codec.decode(b"nope")
    legacy = codec.MAGIC + struct.pack("<Q", 3) + b"{}\x00" + b"\x00" * 16
    with pytest.raises(codec.StateError, match="legacy"):
        codec.decode(legacy)


def test_vstpreset_round_trip():
    data = codec.build_vstpreset(b"PROC", b"CONT")
    parsed = codec.parse_vstpreset(data)
    assert parsed["class_id"] == codec.SERUM2_CLASS_ID
    assert parsed["chunks"] == {"Comp": b"PROC", "Cont": b"CONT"}


def _preset_folder() -> Path | None:
    folders = [f / "Presets" for f in P.content_folders() if (f / "Presets").is_dir()]
    return folders[0] if folders else None


@pytest.mark.skipif(_preset_folder() is None, reason="Serum 2 presets not installed")
def test_factory_presets_round_trip():
    files = sorted(_preset_folder().rglob("*.SerumPreset"))[:60]
    assert files
    for path in files:
        data = path.read_bytes()
        header, raw_size, fmt, frame = codec.parse_container(data)
        raw = codec.zstd_decompress(frame, raw_size)
        assert codec.cbor_dumps(codec.cbor_loads(raw)) == raw, path.name


# --------------------------------------------------------------------------- units

@pytest.mark.parametrize("kind, value, expected", [
    ("cutoff", "425 Hz", 0.5), ("cutoff", "9.843 kHz", 0.9), ("cutoff", 0.3, 0.3),
    ("time", "500 ms", 0.5), ("time", "2 s", 2.0), ("sustain", "-12 dB", 0.5),
    ("amp", "-12 dB", 0.2512), ("mainvol", "-3 dB", 0.5012), ("wtpos", "100 %", 256.0),
    ("unit", "30 %", 0.3), ("hz", "1.2 kHz", 1200.0), ("bool", "on", 1.0),
    ("plain", "10 ct", 10.0),
])
def test_unit_conversions(kind, value, expected):
    assert P.convert(kind, value) == pytest.approx(expected, abs=2e-3)


def test_lfo_rates():
    assert P.lfo_rate("3 Hz") == (3.0, {"kParamBeatSync": 0.0})
    rate, extra = P.lfo_rate("1/4")
    assert 0.49 < (rate / 100) ** 0.25 < 0.56 and extra == {}
    assert P.lfo_rate("1/8T")[1] == {"kParamTriplets": 1.0}
    assert P.lfo_rate("1/16D")[1] == {"kParamDotted": 1.0}
    assert P.lfo_rate("2 bar")[0] < P.lfo_rate("bar")[0]
    with pytest.raises(P.PatchError, match="division"):
        P.lfo_rate("sometimes")


# --------------------------------------------------------------------------- patches

FULL = {
    "name": "Test Patch",
    "osc": {"A": {"level": "-6 dB", "unison": 3, "warp": "sync", "warp_amount": "30 %"},
            "B": {"octave": -1, "fine": "7 ct"}, "sub": {"shape": "square"}},
    "filter": {"1": {"type": "MG Low 24", "cutoff": "800 Hz", "res": 30,
                     "input": ["A", "B"]}},
    "env": {"2": {"attack": 0, "decay": "600 ms", "sustain": 0}},
    "lfo": {"1": {"shape": "sine", "rate": "1/4"}, "2": {"shape": "chaos", "mode": "free"}},
    "mod": [{"source": "LFO 1", "dest": "A Fine", "amount": 10, "bipolar": True},
            {"source": "LFO 1", "dest": "B Fine", "amount": 10, "bipolar": True},
            {"source": "Env 2", "dest": "Filter 1 Cutoff", "amount": 45},
            {"source": "Macro 1", "dest": "Reverb Wet", "amount": 50},
            {"source": "velocity", "dest": "A WT Pos", "amount": 20, "aux": "mod wheel"}],
    "fx": {"main": [{"type": "distortion", "mode": "downsample", "drive": 40, "mix": 60},
                    {"type": "delay", "time": "310 ms", "feedback": 35, "mix": 20},
                    {"type": "reverb", "type_": "hall", "size": 70, "mix": 30}],
           "bus1": [{"type": "chorus", "mix": 50}]},
    "global": {"mono": True, "legato": True, "porta": "60 ms", "poly": 4},
    "voice": {"random_detune": 10, "voices": [{"detune": -5}, {"pan": 20}]},
    "macros": {"1": {"name": "SPACE", "value": 30}},
    "routing": {"sub": {"to": "direct", "bus1": 40}},
}


def test_full_patch_sections():
    built = P.build_patch(FULL)
    proc = _proc(built)
    assert proc["Oscillator0"]["plainParams"]["kParamVolume"] == pytest.approx(0.5012, 1e-3)
    assert proc["Oscillator0"]["WTOsc0"]["plainParams"]["kParamWarpMenu"] == "kSync"
    assert proc["Oscillator0"]["WTOsc0"]["plainParams"]["kParamWarp"] == pytest.approx(0.3)
    assert proc["Oscillator1"]["plainParams"]["kParamEnable"] == 1.0
    assert proc["Oscillator4"]["SubOsc4"]["plainParams"]["kParamShape"] == "kSquare"
    f1 = proc["VoiceFilter0"]["plainParams"]
    assert f1["kParamEnable"] == 1.0 and f1["kParamType"] == "MgL24"
    assert P.cutoff_to_hz(f1["kParamFreq"]) == pytest.approx(800, rel=1e-3)
    assert proc["RoutingSlot1"]["plainParams"]["kParamRoutingDest"] == "kRoutingDestFilter"
    assert proc["RoutingSlot0"]["plainParams"] == "default"  # A -> Filter 1 is the default
    assert proc["LFO0"]["curveData"]["numPoints"] == 5
    assert proc["LFO0"]["plainParams"]["kParamDefaultMode"] == 0.0
    assert proc["LFO1"]["plainParams"]["kParamType"] == "Lorenz"
    main = proc["FXRack0"]["FX"]
    assert [e["type"] for e in main] == [0, 4, 6]
    assert main[0]["FXDistortion"]["plainParams"]["kParamMode"] == "kDownsample"
    assert main[0]["flex"] == [{}, {}]
    delay = main[1]["FXDelay"]["plainParams"]
    assert delay["kParamBeatSync"] == 0.0 and delay["kParamTimeL"] == delay["kParamTimeR"] == 0.31
    assert main[2]["FXReverb"]["plainParams"]["kParamType"] == "kHall"
    assert proc["FXRack1"]["FX"][0]["FXChorus"]["lfophasor"] == 0.0
    slots = [proc["ModSlot%d" % i] for i in range(5)]
    assert slots[0]["source"] == [6, 0] and slots[0]["destModuleTypeString"] == "Oscillator"
    assert (slots[0]["destModuleID"], slots[0]["destModuleParamID"]) == (0, 5)
    assert slots[0]["plainParams"] == {"kParamAmount": 10.0, "kParamBipolar": 1.0}
    assert slots[1]["destModuleID"] == 1
    assert (slots[2]["source"], slots[2]["destModuleTypeString"],
            slots[2]["destModuleParamName"]) == ([3, 0], "VoiceFilter", "kParamFreq")
    assert (slots[3]["destModuleTypeString"], slots[3]["destModuleID"],
            slots[3]["destModuleParamID"]) == ("FXReverb", 2, 1)
    assert slots[4]["source"] == [16, 1] and slots[4]["destModuleTypeString"] == "WTOsc"
    assert proc["ModSlot5"]["plainParams"] == "default"
    glob = proc["Global0"]["plainParams"]
    assert glob == {"kParamMonoToggle": 1.0, "kParamLegato": 1.0,
                    "kParamPortamentoTime": pytest.approx(0.06), "kParamPolyCount": 4.0}
    voice = proc["VoicePanel0"]["plainParams"]
    assert voice["kParamGlobalRandomOscDetune"] == 10.0 and voice["kParamVoice2Pan"] == 20.0
    assert proc["Macro0"]["name"] == "SPACE"
    assert proc["RoutingSlot4"]["plainParams"]["kParamRoutingDest"] == "kRoutingDestDirect"
    header, ctrl = codec.decode(built.controller)
    assert header["presetName"] == ctrl["presetName"] == "Test Patch"
    assert header["version"] == 9.0 and header["productVersion"] == "2.0.23"


def test_files_and_describe(tmp_path):
    built = P.build_patch(FULL)
    files = P.write_patch(built, "My / Patch", tmp_path)
    vst = Path(files["vstpreset"])
    assert vst.name == "My _ Patch.vstpreset"
    chunks = codec.parse_vstpreset(vst.read_bytes())["chunks"]
    assert set(chunks) == {"Comp", "Cont"}
    header, preset = codec.decode(Path(files["serum_preset"]).read_bytes())
    assert header["fileType"] == preset["fileType"] == "SerumPreset"
    assert preset["FXRack0"]["displayName"] == "" and "component" not in preset
    summary = P.describe_state(_proc(built))
    assert [fx["type"] for fx in summary["fx"]["main"]] == ["Distortion", "Delay", "Reverb"]
    assert summary["mod"][0]["source"] == "LFO 1" and summary["mod"][0]["bipolar"]
    assert summary["filter"]["1"]["Freq_hz"] == pytest.approx(800, rel=1e-3)
    assert set(summary["osc"]) == {"A", "B", "Sub"}


def test_empty_patch_is_init():
    proc = _proc(P.build_patch({}))
    init = P.init_state()["processor"]
    assert proc == init


@pytest.mark.parametrize("spec, message", [
    ({"oscs": {}}, "unknown patch section"),
    ({"osc": {"D": {}}}, "unknown oscillator"),
    ({"osc": {"A": {"levl": 1}}}, "unknown parameter 'levl'"),
    ({"filter": {"3": {}}}, "filter number"),
    ({"mod": [{"source": "LFO 11", "dest": "A Fine"}]}, "unknown mod source"),
    ({"mod": [{"source": "LFO 1", "dest": "Nowhere"}]}, "unknown mod dest"),
    ({"mod": [{"source": "LFO 1", "dest": "Delay Wet"}]}, "no such FX module"),
    ({"mod": [{"source": "LFO 1", "dest": "A Fine", "amount": 300}]}, "-100..100"),
    ({"fx": {"main": [{"type": "wobbler"}]}}, "unknown FX type"),
    ({"fx": {"side": []}}, "unknown rack"),
    ({"lfo": {"1": {"shape": "blob"}}}, "shape"),
    ({"raw": {"Nothing0": {}}}, "no module"),
])
def test_patch_errors(spec, message):
    with pytest.raises(P.PatchError, match=message):
        P.build_patch(spec)


def test_unknown_enum_value_warns():
    built = P.build_patch({"fx": {"main": [{"type": "reverb", "type_": "cathedral"}]}})
    assert any("cathedral" in w for w in built.state.warnings)


@pytest.mark.parametrize("dest, expected", [
    ("Osc B Semi", ("Oscillator", 1, 4, "Pitch")),
    ("C WT Pos", ("WTOsc", 2, 6, "TablePos")),
    ("Noise Pitch", ("NoiseOsc", 3, 0, "Color")),
    ("Sub Level", ("Oscillator", 4, 1, "Volume")),
    ("Filter 2 Res", ("VoiceFilter", 1, 4, "Reso")),
    ("Env 3 Release", ("Env", 2, 4, "Release")),
    ("LFO 10 Rate", ("LFO", 9, 0, "Rate")),
    ("Macro 8", ("Macro", 7, 0, "Value")),
    ("A Bus1", ("RoutingSlot", 0, 1, "FXBus1Level")),
    ("Filter 1 Bus2", ("RoutingSlot", 5, 2, "FXBus2Level")),
    ("Main Vol", ("Global", 0, 0, "MasterVolume")),
    ("Porta Time", ("Global", 0, 3, "PortamentoTime")),
    ("Master Tuning", ("Global", 0, 1, "MasterTuning")),
    ("LFO Scaling", ("VoicePanel", 0, 59, "GlobalScalingLfoTime")),
])
def test_mod_destinations(dest, expected):
    state = P.load_base(None)
    assert P.parse_dest(state, dest) == expected


def test_fx_destinations_by_rack_and_position():
    state = P.load_base(None)
    P._fx_section(state, {"main": [{"type": "eq"}], "bus2": [{"type": "delay"}]})
    assert P.parse_dest(state, "FX bus2 1 feedback") == ("FXDelay", 200, 9, "Feedback")
    assert P.parse_dest(state, "EQ Gain1") == ("FXEQ", 0, 5, "Gain1")


def _wav(path: Path, frames: int, channels: int = 1, rate: int = 44100) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"\x00\x00" * frames * channels)


def test_content_lookup_and_audio_info(tmp_path, monkeypatch):
    tables = tmp_path / "Tables" / "S2 Tables" / "Analog"
    tables.mkdir(parents=True)
    _wav(tables / "DM - OSCAR.wav", 4096, 2, 48000)
    _wav(tables / "Other.wav", 2048)
    monkeypatch.setenv("DARKLIVE_SERUM2_CONTENT", str(tmp_path))
    path, root = P.find_content("Tables", "dm oscar", (".wav",))
    assert path.relative_to(root).as_posix() == "S2 Tables/Analog/DM - OSCAR.wav"
    assert P.audio_info(path) == {"numChannels": 2, "numFrames": 4096, "sampleRate": 48000}
    with pytest.raises(P.PatchError, match="no Tables file"):
        P.find_content("Tables", "nothing like it", (".wav",))
    proc = _proc(P.build_patch({"osc": {"B": {"wavetable": "S2 Tables/Analog/DM - OSCAR"}}}))
    wt = proc["Oscillator1"]["WTOsc1"]
    assert wt["relativePathToWT"] == "S2 Tables/Analog/DM - OSCAR.wav"
    assert (wt["numFrames"], wt["numChannels"], wt["sampleRate"]) == (4096, 2, 48000)


def test_base_preset_is_split_into_processor_and_controller(tmp_path):
    init = P.init_state()
    body = dict(init["processor"])
    body.pop("component")
    body.update({k: v for k, v in init["controller"].items()
                 if k not in body and k != "component"})
    body["FXRack0"] = {"FX": [], "plainParams": "default", "displayName": "Main FX"}
    body["Global0"] = {"plainParams": {"kParamMonoToggle": 1.0}}
    body.update({"fileType": "SerumPreset", "presetName": "Base", "version": 5.0,
                 "productVersion": "2.0.13"})
    preset = tmp_path / "Base.SerumPreset"
    preset.write_bytes(codec.encode({"fileType": "SerumPreset", "presetName": "Base",
                                     "version": 5.0, "productVersion": "2.0.13"}, body))
    built = P.build_patch({"base": str(preset), "global": {"legato": True}})
    proc = _proc(built)
    header, ctrl = codec.decode(built.controller)
    assert proc["Global0"]["plainParams"] == {"kParamMonoToggle": 1.0, "kParamLegato": 1.0}
    assert "displayName" not in proc["FXRack0"] and ctrl["FXRack0"]["displayName"] == "Main FX"
    assert "presetName" not in proc and ctrl["presetName"] == "Base"
    assert proc["version"] == 5.0 and header["productVersion"] == "2.0.13"
    assert built.state.base == "Base"


# --------------------------------------------------------------------------- chains

def test_chain_step_with_patch_is_validated():
    plan, problems = normalize_recipe([{"plugin": "Serum 2",
                                        "patch": {"global": {"mono": True}}}])
    assert problems == [] and plan["steps"][0]["patch"]
    _plan, problems = normalize_recipe([{"plugin": "Serum 2", "patch": {"osc": {"Q": {}}}}])
    assert "unknown oscillator" in problems[0]
    _plan, problems = normalize_recipe([{"device": "Utility", "patch": {}}])
    assert "Serum 2 plugin step" in problems[0]
