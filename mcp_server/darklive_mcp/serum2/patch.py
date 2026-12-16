"""Build a full Serum 2 patch from a human description and write it as a VST3 preset.

``build_patch(spec)`` starts from Serum's "- Init -" (shipped as ``init_state.json``, Serum
2.0.23 format, which newer Serum versions migrate) or from a factory/user ``.SerumPreset``
(``spec["base"]``) and applies the sections of ``spec``::

    {"name": "Dark Pad",
     "osc": {"A": {"wavetable": "DM - OSCAR", "level": "-6 dB", "octave": -1,
                   "unison": 4, "detune": 0.15, "wt_pos": "40 %", "warp": "sync",
                   "warp_amount": 0.3},
             "B": {...}, "C": {...}, "noise": {"sample": "AC hum1"}, "sub": {"shape": "square"}},
     "filter": {"1": {"type": "MG Low 24", "cutoff": "800 Hz", "res": 30, "input": ["A", "B"]}},
     "env": {"1": {"attack": "5 ms", "decay": "400 ms", "sustain": "-6 dB", "release": "1.2 s"}},
     "lfo": {"1": {"shape": "sine", "rate": "1/4"}},
     "mod": [{"source": "LFO 1", "dest": "A Fine", "amount": 10, "bipolar": true}],
     "fx": {"main": [{"type": "distortion", "mode": "downsample", "drive": 40},
                     {"type": "delay", "time": "310 ms", "feedback": 40, "mix": 25},
                     {"type": "reverb", "type_": "hall", "size": 70, "mix": 30}],
            "bus1": [...], "bus2": [...]},
     "global": {"mono": true, "legato": true, "porta": "60 ms", "poly": 4},
     "voice": {"random_detune": 10, "voices": [{"detune": -5}, {"detune": 5}]},
     "macros": {"1": {"name": "CUTOFF", "value": 50}},
     "routing": {"B": {"to": "filter", "balance": "F2", "bus1": 40}},
     "raw": {"Global0": {"kParamOversampling": 2.0}}}

Values: plain numbers are Serum's own units (``docs/SERUM2_STATE.md``); strings with units are
converted ("800 Hz", "20 ms", "-6 dB", "30 %", "10 ct", "1/8T", "2 Hz"). Unknown names fail with
the list of accepted ones, so a typo never silently does nothing.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
import struct
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from . import codec, schema as S

DEFAULT = "default"


class PatchError(ValueError):
    """A patch description that cannot be applied (message says what to fix)."""


# ======================================================================================
# shipped data
# ======================================================================================

_CACHE: dict[str, Any] = {}


def _data(name: str) -> Any:
    if name not in _CACHE:
        text = resources.files(__package__).joinpath(name).read_text(encoding="utf-8")
        _CACHE[name] = json.loads(text)
    return _CACHE[name]


def init_state() -> dict[str, Any]:
    """Deep copy of the shipped "- Init -" state."""
    return copy.deepcopy(_data("init_state.json"))


def known_params(module: str) -> dict[str, Any]:
    return _data("params.json")["modules"].get(module, {})


# ======================================================================================
# Serum content folder (Tables, Samples, Impulses, Effect Chains, Presets)
# ======================================================================================

def content_folders() -> list[Path]:
    """Candidate "Serum 2 Presets" folders, existing ones only (DARKLIVE_SERUM2_CONTENT first)."""
    names = []
    override = os.environ.get("DARKLIVE_SERUM2_CONTENT")
    if override:
        names.append(override)
    names += ["~/Documents/Xfer/Serum 2 Presets", "%PUBLIC%/Documents/Xfer/Serum 2 Presets",
              "%PUBLIC%/Xfer/Serum 2 Presets",
              "/Library/Audio/Presets/Xfer Records/Serum 2 Presets"]
    found = []
    for name in names:
        path = Path(os.path.expandvars(os.path.expanduser(name)))
        if "%" not in str(path) and path.is_dir() and path not in found:
            found.append(path)
    return found


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#&]", "", str(text).lower())


def find_content(kind: str, name: str, suffixes: tuple[str, ...]) -> tuple[Path, Path]:
    """``(file, root)`` for ``name`` under ``<content>/<kind>`` (exact relative path, then file
    name, then a unique substring match). Raises PatchError when missing or ambiguous."""
    roots = [folder / kind for folder in content_folders() if (folder / kind).is_dir()]
    if not roots:
        raise PatchError("Serum 2 content folder '%s' not found (set DARKLIVE_SERUM2_CONTENT "
                         "to your 'Serum 2 Presets' folder)" % kind)
    wanted = str(name).replace("\\", "/").strip().strip("/")
    for root in roots:
        direct = root / wanted
        if direct.is_file():
            return direct, root
        for suffix in suffixes:
            if (root / (wanted + suffix)).is_file():
                return root / (wanted + suffix), root
    key = _norm(Path(wanted).stem if Path(wanted).suffix.lower() in suffixes else wanted)
    exact, partial = [], []
    for root in roots:
        for path in root.rglob("*"):
            if path.suffix.lower() not in suffixes or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            stem = _norm(path.stem)
            if stem == key or _norm(rel[:-len(path.suffix)]) == key:
                exact.append((path, root))
            elif key and (key in stem or key in _norm(rel)):
                partial.append((path, root))
    hits = exact or partial
    if len(hits) == 1 or (exact and hits):
        return hits[0]
    if not hits:
        raise PatchError("no %s file matches %r in %s" % (kind, name, roots[0]))
    sample = ", ".join(p.relative_to(r).as_posix() for p, r in hits[:8])
    raise PatchError("%r matches %d %s files (%s...): give more of the name" %
                     (name, len(hits), kind, sample))


def audio_info(path: Path) -> dict[str, int]:
    """numChannels / numFrames / sampleRate of a WAV or FLAC file (header only)."""
    with open(path, "rb") as handle:
        head = handle.read(12)
        if head[:4] == b"fLaC":
            handle.seek(4)
            block = handle.read(4 + 34)
            info = block[4:]
            packed = int.from_bytes(info[10:18], "big")
            rate = packed >> 44
            channels = ((packed >> 41) & 0x7) + 1
            frames = packed & 0xFFFFFFFFF
            return {"numChannels": channels, "numFrames": frames, "sampleRate": rate}
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise PatchError("%s is not a WAV or FLAC file" % path.name)
        channels = rate = align = 0
        while True:
            chunk = handle.read(8)
            if len(chunk) < 8:
                break
            cid, size = chunk[:4], struct.unpack("<I", chunk[4:])[0]
            if cid == b"fmt ":
                fmt = handle.read(size)
                channels, rate = struct.unpack("<HI", fmt[2:8])
                align = struct.unpack("<H", fmt[12:14])[0]
                size = 0
            elif cid == b"data":
                if not align:
                    break
                return {"numChannels": channels, "numFrames": size // align, "sampleRate": rate}
            handle.seek(size + (size & 1), 1)
    raise PatchError("%s has no audio data" % path.name)


# ======================================================================================
# values and units
# ======================================================================================

_NUM = re.compile(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)\s*([a-z%#/.]*)\s*$", re.I)
_INF = re.compile(r"^\s*([-+]?)(?:inf(?:inity)?|\u221e)\s*([a-z%]*)\s*$", re.I)
_TRUE = {"on", "true", "yes", "1", "enabled"}
_FALSE = {"off", "false", "no", "0", "disabled"}


def _split(value: Any) -> tuple[float, str]:
    if isinstance(value, bool):
        return (1.0 if value else 0.0), ""
    if isinstance(value, (int, float)):
        return float(value), ""
    text = str(value).strip()
    if text.lower() in _TRUE:
        return 1.0, ""
    if text.lower() in _FALSE:
        return 0.0, ""
    match = _INF.match(text)
    if match:
        return (-math.inf if match.group(1) == "-" else math.inf), match.group(2).lower()
    match = _NUM.match(text.replace(",", "."))
    if not match:
        raise PatchError("cannot read %r as a number" % value)
    return float(match.group(1)), match.group(2).lower()


def cutoff_from_hz(hz: float) -> float:
    if hz <= 0:
        raise PatchError("cutoff must be above 0 Hz")
    x = math.log2(hz / S.CUTOFF_BASE_HZ) * 12.0 / S.CUTOFF_SPAN_SEMIS
    return min(1.0, max(0.0, x))


def cutoff_to_hz(x: float) -> float:
    return S.CUTOFF_BASE_HZ * 2 ** (x * S.CUTOFF_SPAN_SEMIS / 12.0)


def convert(kind: str, value: Any, what: str = "") -> float:
    """Plain Serum value for ``value`` of a parameter of ``kind`` (see ``_KINDS``)."""
    try:
        number, unit = _split(value)
    except PatchError as error:
        raise PatchError("%s: %s" % (what, error) if what else str(error)) from None
    try:
        if kind == "cutoff":
            if unit in ("hz", "khz"):
                return cutoff_from_hz(number * (1000.0 if unit == "khz" else 1.0))
            if unit == "%":
                return number / 100.0
            return number
        if kind == "time":  # seconds
            return {"ms": number / 1000.0, "s": number, "sec": number}.get(unit, number)
        if kind == "ms":  # milliseconds
            return {"s": number * 1000.0, "sec": number * 1000.0}.get(unit, number)
        if kind == "sustain":  # amplitude = s ** 2
            if unit == "db":
                return min(1.0, 10 ** (number / 40.0))
            return number / 100.0 if unit == "%" else number
        if kind == "amp":  # linear amplitude
            if unit == "db":
                return 10 ** (number / 20.0)
            return number / 100.0 if unit == "%" else number
        if kind == "mainvol":  # dB = 10 log10(plain)
            if unit == "db":
                return 10 ** (number / 10.0)
            return number / 100.0 if unit == "%" else number
        if kind == "level":  # filter / FX output: dB = 40 log10(2 x), 0.5 = 0 dB
            if unit == "db":
                if number > S.LEVEL_MAX_DB + 1e-9:
                    raise PatchError("%s: %r is above the +%.2f dB maximum"
                                     % (what, value, S.LEVEL_MAX_DB))
                return 10 ** (number / 40.0) / 2.0
            return number / 100.0 if unit == "%" else number
        if kind == "unit":  # 0..1
            return number / 100.0 if unit == "%" else number
        if kind == "wtpos":  # 1..256
            return 1.0 + number / 100.0 * 255.0 if unit == "%" else number
        if kind == "hz":
            return number * 1000.0 if unit == "khz" else number
        if kind == "bool":
            return 1.0 if number else 0.0
    except OverflowError:
        raise PatchError("%s: value %r out of range" % (what, value)) from None
    if math.isinf(number):
        raise PatchError("%s: %r is not a value (-inf only means silence for a level in dB)"
                         % (what, value))
    return number


#: (module, kParam suffix) -> unit kind; anything else takes the number as it is
_KINDS = {
    ("Osc", "Volume"): "amp", ("Osc", "Enable"): "bool", ("WTOsc", "TablePos"): "wtpos",
    ("WTOsc", "Warp"): "unit", ("WTOsc", "Warp2"): "unit", ("WTOsc", "WarpVar"): "unit",
    ("WTOsc", "WarpVar2"): "unit", ("Osc", "Detune"): "unit",
    ("VoiceFilter", "Freq"): "cutoff", ("VoiceFilter", "Enable"): "bool",
    ("VoiceFilter", "LevelOut"): "level",
    ("Env", "Attack"): "time", ("Env", "Hold"): "time", ("Env", "Decay"): "time",
    ("Env", "Release"): "time", ("Env", "Sustain"): "sustain",
    ("LFO", "Rise"): "time", ("LFO", "Delay"): "time",
    ("Global", "MasterVolume"): "mainvol", ("Global", "PortamentoTime"): "time",
    ("Global", "MonoToggle"): "bool", ("Global", "Legato"): "bool",
    ("Global", "PortaAlways"): "bool", ("Global", "PortaScaled"): "bool",
    ("FXDelay", "TimeL"): "time", ("FXDelay", "TimeR"): "time", ("FXDelay", "Freq"): "hz",
    ("FXReverb", "PreDelay"): "time",
    ("FXReverb", "Delay"): "ms", ("FXEQ", "Freq1"): "hz", ("FXEQ", "Freq2"): "hz",
    ("FXChorus", "Filt"): "hz", ("FXPhaser", "Freq"): "hz", ("FXUtils", "HPF"): "hz",
    ("FXUtils", "LPF"): "hz", ("FXUtils", "LFXover"): "hz", ("FXComp", "Attack"): "ms",
    ("FXComp", "Release"): "ms", ("FXComp", "XoverHi"): "hz", ("FXComp", "XoverLow"): "hz",
    ("FXFilter", "Freq"): "cutoff", ("FXConv", "Predelay"): "time", ("FXBode", "Range"): "hz",
    ("FXSplit", "Freq"): "hz", ("FXSplit3", "Freq"): "hz", ("FXSplit3", "Freq2"): "hz",
}
for _m in ("OscNoise", "OscSub"):
    _KINDS[(_m, "Volume")] = "amp"
    _KINDS[(_m, "Enable")] = "bool"
for _fx in S.FX_TYPES:
    _KINDS.setdefault((_fx, "LevelOut"), "level")


def _string_param(module: str, param: str) -> bool:
    """True when Serum stores ``kParam<param>`` of ``module`` as a string."""
    key = {"Osc": "Oscillator"}.get(module, module)
    return param in S.STRING_PARAMS.get(key, ())


def check_types(body: dict[str, Any]) -> None:
    """Refuse a state Serum would drop: a string (or a non-finite number) in a numeric kParam.

    Serum 2.0.23 loads a state with one wrong-typed value as Init, without any message.
    """
    bad: list[str] = []

    def walk(node: Any, parent: str, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "plainParams" and isinstance(value, dict):
                    module = re.sub(r"\d+$", "", parent)
                    for name, item in value.items():
                        where = "%s.%s" % (path, name)
                        if isinstance(item, str):
                            if not name.startswith("kParam") or \
                                    name[6:] not in S.STRING_PARAMS.get(module, ()):
                                bad.append("%s = %r (needs a number)" % (where, item))
                        elif isinstance(item, bool) or not isinstance(item, (int, float)):
                            bad.append("%s = %r (needs a number)" % (where, item))
                        elif not math.isfinite(item):
                            bad.append("%s = %r (not finite)" % (where, item))
                else:
                    walk(value, key, "%s.%s" % (path, key) if path else key)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, parent, "%s[%d]" % (path, index))

    walk(body, "", "")
    if bad:
        raise PatchError("Serum would ignore the whole patch: %s%s"
                         % ("; ".join(bad[:6]), " (+%d more)" % (len(bad) - 6)
                            if len(bad) > 6 else ""))


def _enum_values(module: str, param: str) -> list[str]:
    short = module[2:] if module.startswith("FX") and module != "FX" else module
    values = list(S.ENUMS.get("%s.%s" % (short, param), []))
    if param == "Type" and module in ("VoiceFilter", "FXFilter"):
        values = list(S.FILTER_TYPES)
    for value in known_params(module).get(param, {}).get("values", []):
        if value not in values:
            values.append(value)
    return values


def _enum(module: str, param: str, value: Any, warnings: list[str]) -> str:
    values = _enum_values(module, param)
    text = str(value).strip()
    if param == "Type" and module in ("VoiceFilter", "FXFilter"):
        alias = S.FILTER_TYPE_ALIASES.get(_norm(text))
        if alias:
            return alias
    key = _norm(text)
    for candidate in values:
        bare = candidate[1:] if candidate.startswith("k") and candidate[1:2].isupper() else candidate
        if key in (_norm(candidate), _norm(bare)) or key == _norm(bare.replace("_", "")):
            return candidate
    if values:
        warnings.append("%s %s: %r is not a value seen in Serum's files (%s); written as given"
                        % (module, param, text, ", ".join(values)))
    return text


def _value(module: str, param: str, value: Any, warnings: list[str]) -> Any:
    """Plain value for ``kParam<param>`` of ``module`` (enum strings stay strings)."""
    if isinstance(value, str) and value.strip() and _enum_values(module, param):
        return _enum(module, param, value, warnings)
    if isinstance(value, str) and value.strip() and _string_param(module, param):
        return value.strip()  # a string parameter whose values we have no list for
    what = "%s %s" % (module, param)
    result = float(convert(_KINDS.get((module, param), "plain"), value, what))
    if not math.isfinite(result):
        raise PatchError("%s: %r is not a finite number" % (what, value))
    return result


# ======================================================================================
# parameter names
# ======================================================================================

def _key(name: Any) -> str:
    return re.sub(r"[\s_\-./>]", "", str(name).lower())


def resolve_param(module: str, name: str, aliases: dict[str, str]) -> str:
    """kParam suffix for ``name`` (alias, kParam name or a name seen in presets)."""
    text = str(name).strip()
    if text.startswith("kParam") and len(text) > 6:
        return text[6:]
    key = _key(text)
    if key in aliases:
        return aliases[key]
    for known in known_params(module):
        if _key(known) == key:
            return known
    accepted = sorted(set(aliases) | {k[0].lower() + k[1:] for k in known_params(module)})
    raise PatchError("%s: unknown parameter %r (accepted: %s; or a raw kParam name)" %
                     (module, name, ", ".join(accepted)))


# ======================================================================================
# state helpers
# ======================================================================================

def _pp(module: dict[str, Any]) -> dict[str, Any]:
    params = module.get("plainParams")
    if not isinstance(params, dict):
        params = {}
        module["plainParams"] = params
    return params


def _finalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: (DEFAULT if k == "plainParams" and v == {} else _finalize(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [_finalize(v) for v in value]
    return value


def _index(text: Any, count: int, what: str) -> int:
    match = re.search(r"(\d+)", str(text))
    if not match or not 1 <= int(match.group(1)) <= count:
        raise PatchError("%s must be 1..%d, got %r" % (what, count, text))
    return int(match.group(1)) - 1


def _set_many(module: str, target: dict[str, Any], values: dict[str, Any],
              aliases: dict[str, str], warnings: list[str], skip: set[str] = frozenset()) -> list:
    done = []
    for name, value in values.items():
        if _key(name) in skip:
            continue
        param = resolve_param(module, name, aliases)
        target["kParam" + param] = _value(module, param, value, warnings)
        done.append(param)
    return done


# ======================================================================================
# base: Init or a .SerumPreset
# ======================================================================================

_CONTROLLER_ONLY = {"ClipPlayer", "Filter", "GranularOsc", "MultiSampleOsc", "Osc", "SerumGUI",
                    "SpectralOsc", "WTOsc", "arpBankDisplayName", "clipBankDisplayName",
                    "presetAuthor", "presetDescription", "presetName", "presetHasBeenEdited",
                    "fileType", "presetComment"}


@dataclass
class State:
    processor_header: dict[str, Any]
    processor: dict[str, Any]
    controller_header: dict[str, Any]
    controller: dict[str, Any]
    base: str = "init"
    warnings: list[str] = field(default_factory=list)


def load_base(base: str | None) -> State:
    init = init_state()
    state = State(init["processor_header"], init["processor"], init["controller_header"],
                  init["controller"])
    if not base or _norm(base) in ("init", "default"):
        return state
    path = Path(os.path.expandvars(os.path.expanduser(str(base))))
    if not path.is_file():
        path, _root = find_content("Presets", str(base), (".serumpreset",))
    try:
        header, body = codec.decode(path.read_bytes())
    except codec.StateError as error:
        raise PatchError("cannot read %s: %s" % (path.name, error)) from None
    version = header.get("version", body.get("version"))
    product_version = header.get("productVersion", body.get("productVersion"))
    proc, ctrl = state.processor, state.controller
    for key, value in body.items():
        if key in _CONTROLLER_ONLY:
            continue
        if isinstance(value, dict) and "displayName" in value and key in ctrl:
            ctrl[key] = {"displayName": value["displayName"]}
            value = {k: v for k, v in value.items() if k != "displayName"}
        proc[key] = value
    for key in ("ClipPlayer", "Filter", "GranularOsc", "MultiSampleOsc", "Osc", "SpectralOsc",
                "WTOsc", "arpBankDisplayName", "clipBankDisplayName"):
        if key in body and key in ctrl:
            ctrl[key] = body[key]
    for key in ("presetName", "presetAuthor", "presetDescription"):
        if key in header or key in body:
            ctrl[key] = header.get(key, body.get(key))
            state.controller_header[key] = ctrl[key]
    for target in (proc, ctrl, state.processor_header, state.controller_header):
        if version is not None:
            target["version"] = float(version)
        if product_version:
            target["productVersion"] = product_version
    proc["component"] = "processor"
    state.base = path.stem
    return state


# ======================================================================================
# sections
# ======================================================================================

def _osc_section(state: State, osc: dict[str, Any]) -> list[str]:
    proc, warnings, done = state.processor, state.warnings, []
    for slot_name, values in osc.items():
        slot = S.OSC_SLOTS.get(_key(slot_name).replace("osc", "") or "?")
        if slot is None:
            raise PatchError("osc: unknown oscillator %r (A, B, C, noise, sub)" % slot_name)
        if not isinstance(values, dict):
            values = {"on": values}
        module = proc["Oscillator%d" % slot]
        params = _pp(module)
        label = S.OSC_LABEL[slot]
        keys = {_key(k): k for k in values}
        if "on" not in keys and "enable" not in keys and slot != 0:
            params["kParamEnable"] = 1.0
        if slot <= 2:
            wt = module["WTOsc%d" % slot]
            wt_params = _pp(wt)
            table = next((values[keys[k]] for k in ("wavetable", "table", "wt") if k in keys),
                         None)
            if table is not None:
                path, root = find_content("Tables", str(table), (".wav",))
                wt.update(audio_info(path))
                wt["relativePathToWT"] = path.relative_to(root).as_posix()
                wt.setdefault("flex", {})
                done.append("%s wavetable %s" % (label, wt["relativePathToWT"]))
            for name, value in values.items():
                key = _key(name)
                if key in ("wavetable", "table", "wt", "params"):
                    continue
                if key in S.WT_ALIASES or (key not in S.OSC_ALIASES and
                                           any(_key(k) == key for k in known_params("WTOsc"))):
                    param = resolve_param("WTOsc", name, S.WT_ALIASES)
                    if param in ("Warp", "Warp2") and isinstance(value, str) and \
                            not _NUM.match(value.replace(",", ".")):
                        param = "WarpMenu" if param == "Warp" else "WarpMenu2"  # "warp": "sync"
                    wt_params["kParam" + param] = _value("WTOsc", param, value, warnings)
                else:
                    param = resolve_param("Osc", name, S.OSC_ALIASES)
                    params["kParam" + param] = _value("Osc", param, value, warnings)
                done.append("%s %s" % (label, name))
        else:
            sub_key = "NoiseOsc3" if slot == 3 else "SubOsc4"
            inner = module[sub_key]
            inner_params = _pp(inner)
            outer_module = "OscNoise" if slot == 3 else "OscSub"
            inner_module = "NoiseOsc" if slot == 3 else "SubOsc"
            inner_aliases = S.NOISE_ALIASES if slot == 3 else S.SUB_ALIASES
            sample = next((values[keys[k]] for k in ("sample", "noise", "file") if k in keys),
                          None) if slot == 3 else None
            if sample is not None:
                path, root = find_content("Samples/Factory Non-Tonal/Noises", str(sample),
                                          (".wav", ".flac"))
                inner.update(audio_info(path))
                inner["relativePathToNoiseSample"] = path.relative_to(root).as_posix()
                done.append("Noise sample %s" % inner["relativePathToNoiseSample"])
            for name, value in values.items():
                key = _key(name)
                if key in ("sample", "noise", "file", "params"):
                    continue
                if key in inner_aliases or (key not in S.OSC_ALIASES and any(
                        _key(k) == key for k in known_params(inner_module))):
                    param = resolve_param(inner_module, name, inner_aliases)
                    inner_params["kParam" + param] = _value(inner_module, param, value,
                                                            warnings)
                else:
                    param = resolve_param(outer_module, name, S.OSC_ALIASES)
                    params["kParam" + param] = _value(outer_module, param, value, warnings)
                done.append("%s %s" % (label, name))
        raw = values.get(keys.get("params", ""), None)
        if isinstance(raw, dict):
            params.update(raw)
    return done


def _routing_slot(proc: dict[str, Any], name: Any) -> dict[str, Any]:
    slot = S.ROUTING_SLOTS.get(str(name).strip().lower())
    if slot is None:
        slot = S.ROUTING_SLOTS.get(_key(name).replace("osc", ""))
    if slot is None:
        raise PatchError("routing: unknown source %r (A, B, C, noise, sub, filter 1, filter 2)"
                         % name)
    return _pp(proc["RoutingSlot%d" % slot])


def _route_to_filter(proc: dict[str, Any], osc: Any, balance: float) -> None:
    params = _routing_slot(proc, osc)
    if str(osc).strip().lower() in ("a", "osc a"):
        params.pop("kParamRoutingDest", None)  # osc A goes to the filters by default
    else:
        params["kParamRoutingDest"] = "kRoutingDestFilter"
    if balance == -100.0:
        params.pop("kParamFilterBalance", None)  # default: Filter 1 only
    else:
        params["kParamFilterBalance"] = balance


def _filter_section(state: State, filters: dict[str, Any]) -> list[str]:
    proc, done = state.processor, []
    inputs: dict[str, set[int]] = {}
    for name, values in filters.items():
        index = _index(name, 2, "filter number")
        if not isinstance(values, dict):
            values = {"on": values}
        params = _pp(proc["VoiceFilter%d" % index])
        keys = {_key(k) for k in values}
        if not keys & {"on", "enable", "enabled"}:
            params["kParamEnable"] = 1.0
        for key_name, value in values.items():
            if _key(key_name) in ("input", "inputs", "route", "sources"):
                for osc in (value if isinstance(value, list) else [value]):
                    inputs.setdefault(str(osc).strip().lower(), set()).add(index)
        _set_many("VoiceFilter", params, values, S.FILTER_ALIASES, state.warnings,
                  skip={"input", "inputs", "route", "sources", "serial", "params"})
        if values.get("serial") and index == 0:
            _pp(proc["RoutingSlot5"])["kParamRoutingDest"] = "kRoutingDestFilter"
        raw = values.get("params")
        if isinstance(raw, dict):
            params.update(raw)
        done.append("Filter %d" % (index + 1))
    for osc, targets in inputs.items():
        balance = -100.0 if targets == {0} else 100.0 if targets == {1} else 0.0
        _route_to_filter(proc, osc, balance)
    return done


def _env_section(state: State, envs: dict[str, Any]) -> list[str]:
    done = []
    for name, values in envs.items():
        index = _index(name, 4, "envelope number")
        params = _pp(state.processor["Env%d" % index])
        _set_many("Env", params, values, S.ENV_ALIASES, state.warnings, skip={"params"})
        if isinstance(values.get("params"), dict):
            params.update(values["params"])
        done.append("Env %d" % (index + 1))
    return done


def lfo_rate(value: Any) -> tuple[float, dict[str, float]]:
    """``(plain rate, extra params)`` for "1/4", "1/8T", "1/16D", "2 bar", "3 Hz" or a number."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value), {}
    text = str(value).strip().lower().replace(" ", "")
    if text.endswith("hz"):
        return float(text[:-2]), {"kParamBeatSync": 0.0}
    extra = {}
    if text.endswith(("t", "triplet")):
        extra["kParamTriplets"] = 1.0
        text = text[:-7] if text.endswith("triplet") else text[:-1]
    elif text.endswith(("d", ".", "dotted")):
        extra["kParamDotted"] = 1.0
        text = text[:-6] if text.endswith("dotted") else text[:-1]
    text = {"bar": "1bar", "1/1": "1bar", "2/1": "2bar", "4/1": "4bar", "8/1": "8bar",
            "bars": "1bar"}.get(text, text).replace("bars", "bar")
    bands = S.LFO_SYNC_BANDS
    for i, (start, label) in enumerate(bands):
        if label.replace(" ", "") == text:
            end = bands[i + 1][0] if i + 1 < len(bands) else 1.0
            middle = (start + end) / 2.0
            return round(middle ** 4 * 100.0, 6), extra
    try:
        return float(text), extra
    except ValueError:
        names = ", ".join(label for _s, label in bands)
        raise PatchError("LFO rate %r: use a division (%s, add T/D for triplet/dotted), "
                         "'<n> Hz' or a plain number" % (value, names)) from None


def _lfo_section(state: State, lfos: dict[str, Any]) -> list[str]:
    done = []
    for name, values in lfos.items():
        index = _index(name, 10, "LFO number")
        module = state.processor["LFO%d" % index]
        params = _pp(module)
        skip = {"shape", "rate", "mode", "type", "params", "curve"}
        for key_name, value in values.items():
            key = _key(key_name)
            if key in ("shape", "curve"):
                if isinstance(value, dict):
                    module["curveData"] = value
                    params["kParamDefaultMode"] = 0.0
                else:
                    shape_key = str(value).strip().lower().replace("_", " ")
                    if shape_key in S.LFO_TYPES:
                        params["kParamType"] = S.LFO_TYPES[shape_key]
                        continue
                    if shape_key not in S.LFO_SHAPES:
                        raise PatchError("LFO %d shape %r: use %s, or a type (%s)" % (
                            index + 1, value, ", ".join(S.LFO_SHAPES), ", ".join(S.LFO_TYPES)))
                    curve = S.LFO_SHAPES[shape_key]
                    module["curveData"] = copy.deepcopy(curve) if curve else {}
                    if curve:
                        params["kParamDefaultMode"] = 0.0
                    else:
                        params.pop("kParamDefaultMode", None)
            elif key == "rate":
                rate, extra = lfo_rate(value)
                params["kParamRate"] = rate
                params.update(extra)
            elif key == "mode":
                mode_key = str(value).strip().lower()
                if mode_key not in S.LFO_MODES:
                    raise PatchError("LFO mode %r: use free, trig or env" % value)
                if S.LFO_MODES[mode_key] is None:
                    params.pop("kParamMode", None)
                else:
                    params["kParamMode"] = S.LFO_MODES[mode_key]
            elif key == "type":
                type_key = str(value).strip().lower()
                params["kParamType"] = S.LFO_TYPES.get(type_key, str(value))
        _set_many("LFO", params, values, S.LFO_ALIASES, state.warnings, skip=skip)
        if isinstance(values.get("params"), dict):
            params.update(values["params"])
        done.append("LFO %d" % (index + 1))
    return done


def _fx_type(name: Any) -> str:
    key = str(name).strip()
    if key in S.FX_TYPES:
        return key
    alias = S.FX_ALIASES.get(key.lower()) or S.FX_ALIASES.get(_key(key))
    if alias:
        return alias
    for full in S.FX_TYPES:
        if _key(full) == _key(key) or _key(full[2:]) == _key(key):
            return full
    raise PatchError("unknown FX type %r (%s)" % (name, ", ".join(sorted(S.FX_ALIASES))))


def _fx_entry(spec: dict[str, Any], warnings: list[str]) -> dict[str, Any]:
    spec = dict(spec)
    module: dict[str, Any] = {}
    fx_type = None
    preset = spec.pop("preset", None)
    if preset:
        path, _root = find_content("Effect Chains", str(preset), (".serumfx",))
        try:
            _header, body = codec.decode(path.read_bytes())
        except codec.StateError as error:
            raise PatchError("FX preset %s: %s" % (path.name, error)) from None
        fx_type = body.get("fxType") or next(k for k in body if k in S.FX_TYPES)
        module = copy.deepcopy(body.get(fx_type, {}))
    type_value = spec.pop("type", None) if "fx" not in spec else spec.pop("fx")
    if type_value is not None:
        named = _fx_type(type_value)
        if fx_type and named != fx_type:
            raise PatchError("FX preset %s is a %s, not a %s" % (preset, fx_type, named))
        fx_type = named
    if not fx_type:
        raise PatchError("every FX needs a 'type' (or a 'preset' from Effect Chains)")
    if "type_" in spec:  # "type" of the module itself (reverb type, filter type...)
        spec["mode" if fx_type == "FXDistortion" else "type"] = spec.pop("type_")
    params = _pp(module)
    if fx_type == "FXConv" and "relativePathToIR" not in module:
        ir = spec.pop("ir", None) or spec.pop("impulse", None) or "Long/Digital Chamber"
        path, root = find_content("Impulses", str(ir), (".flac", ".wav"))
        module.update(audio_info(path))
        module["relativePathToIR"] = path.relative_to(root).as_posix()
    elif fx_type == "FXConv":
        spec.pop("ir", None)
    aliases = dict(S.FX_COMMON_ALIASES)
    aliases.update(S.FX_ALIASES_BY_TYPE.get(fx_type, {}))
    raw = spec.pop("params", None)
    bypass = spec.pop("bypass", None)
    if fx_type == "FXDelay":
        _delay_times(spec, params)
    _set_many(fx_type, params, spec, aliases, warnings)
    if isinstance(raw, dict):
        params.update(raw)
    if bypass is not None:
        params["kParamEnable"] = 0.0 if bypass else 1.0
    if fx_type in S.FX_LFOPHASOR:
        module.setdefault("lfophasor", 0.0)
    entry: dict[str, Any] = {fx_type: module}
    if fx_type == "FXDistortion":
        entry["flex"] = [{}, {}]
    if fx_type not in ("FXEQ", "FXChorus", "FXSplit", "FXSplit3", "FXSplitMS"):
        entry["kUIParamMixOrGain"] = 0.0
    entry["type"] = S.FX_TYPES[fx_type]
    return entry


_SYNC = re.compile(r"^\s*(\d+)\s*/\s*(\d+)\s*(d|dot|dotted|\.|t|trip|triplet)?\s*$", re.I)
_BARS = re.compile(r"^\s*(\d+)\s*bars?\s*(d|dot|dotted|\.|t|trip|triplet)?\s*$", re.I)


def delay_sync(value: Any) -> tuple[float, float] | None:
    """(kParamTime, kParamOffset) for a synced delay time such as "1/8D" or "1/4T", or None.

    Divisions: 1/128 ... 1/1 (or "1 bar"), "2 bars" (2/1), "4 bars" (4/1); a suffix D (or ".")
    makes it dotted (offset 1.5), T a triplet (offset 2/3).
    """
    if not isinstance(value, str):
        return None
    match = _SYNC.match(value) or _BARS.match(value)
    if not match:
        return None
    if match.re is _BARS:
        division, suffix = "%d/1" % int(match.group(1)), match.group(2)
    else:
        num, den = int(match.group(1)), int(match.group(2))
        division, suffix = ("%d/%d" % (num // den, 1) if den == 1 or num % den == 0
                            else "%d/%d" % (num, den)), match.group(3)
    if division not in S.DELAY_SYNC_TIMES:
        raise PatchError("delay time %r: synced times are %s (add D for dotted, T for triplet)"
                         % (value, ", ".join(S.DELAY_SYNC_TIMES)))
    suffix = (suffix or "").lower()
    offset = S.DELAY_OFFSET_DOTTED if suffix in ("d", "dot", "dotted", ".") else \
        S.DELAY_OFFSET_TRIPLET if suffix.startswith("t") else 1.0
    return S.DELAY_SYNC_TIMES[division], offset


def _delay_times(spec: dict[str, Any], params: dict[str, Any]) -> None:
    """Turn "time"/"timel"/"timer" of a delay into TimeL/R (+ OffsetL/R, BeatSync) in place.

    "time" sets both channels unless "timer" (or "right") is given too. A time in ms or s turns
    beat sync off; a division ("1/8", "1/8D", "1/4T") turns it on and sets the channel offset.
    """
    sides = {"L": None, "R": None}
    sync = None
    for key in list(spec):
        name = _key(key)
        if name in ("sync", "beatsync", "bpm"):
            sync = _split(spec.pop(key))[0] != 0.0
        elif name == "ms":
            sync = _split(spec.pop(key))[0] == 0.0
        elif name in ("time", "timel", "left"):
            sides["L"] = spec.pop(key)
            if name == "time":
                sides.setdefault("R", None)
                sides["both"] = True
        elif name in ("timer", "right"):
            sides["R"] = spec.pop(key)
    if sides.pop("both", False) and sides["R"] is None:
        sides["R"] = sides["L"]
    modes = set()
    for side in ("L", "R"):
        value = sides[side]
        if value is None:
            continue
        synced = delay_sync(value)
        if synced is not None:
            params["kParamTime" + side], offset = synced
            if offset == 1.0:
                params.pop("kParamOffset" + side, None)
            else:
                params["kParamOffset" + side] = offset
            modes.add("sync")
        else:
            number, unit = _split(value)
            if unit not in ("", "ms", "s", "sec"):
                raise PatchError("delay time %r: give ms/s (\"310 ms\") or a division "
                                 "(\"1/8\", \"1/8D\", \"1/4T\")" % value)
            if not unit:
                params["kParamTime" + side] = float(number)  # raw value, sync mode untouched
                continue
            params["kParamTime" + side] = _value("FXDelay", "TimeL", value, [])
            modes.add("ms")
    if modes == {"sync", "ms"}:
        raise PatchError("delay: one channel in ms and the other synced is not possible "
                         "(Serum has one BPM/MS switch)")
    if sync is not None and modes and modes != {"sync" if sync else "ms"}:
        raise PatchError("delay: sync=%s does not fit the time %s (a division needs BPM, ms/s "
                         "needs MS)" % (str(sync).lower(), "in ms" if sync else "as a division"))
    if sync is None and modes:
        sync = modes == {"sync"}
    if sync is False:
        params["kParamBeatSync"] = 0.0  # the BPM/MS switch: 0 = MS
    elif sync:
        params.pop("kParamBeatSync", None)  # default (absent) = BPM


def _fx_section(state: State, racks: dict[str, Any]) -> list[str]:
    done = []
    for rack_name, entries in racks.items():
        rack = S.FX_RACKS.get(str(rack_name).strip().lower())
        if rack is None:
            raise PatchError("fx: unknown rack %r (main, bus1, bus2)" % rack_name)
        if not isinstance(entries, list):
            raise PatchError("fx.%s must be a list of FX modules" % rack_name)
        if len(entries) > 16:
            raise PatchError("fx.%s: at most 16 modules per rack" % rack_name)
        module = state.processor["FXRack%d" % rack]
        module["FX"] = [_fx_entry(e if isinstance(e, dict) else {"type": e}, state.warnings)
                        for e in entries]
        done.append("FX %s: %s" % (S.FX_RACK_LABEL[rack],
                                   " > ".join(next(iter(e))[2:] for e in module["FX"])))
    return done


def _global_section(state: State, values: dict[str, Any]) -> list[str]:
    params = _pp(state.processor["Global0"])
    done = _set_many("Global", params, values, S.GLOBAL_ALIASES, state.warnings,
                     skip={"params"})
    if params.get("kParamMonoToggle") == 0.0:
        params.pop("kParamMonoToggle")
    if isinstance(values.get("params"), dict):
        params.update(values["params"])
    return ["Global " + ", ".join(done)] if done else []


def _voice_section(state: State, values: dict[str, Any]) -> list[str]:
    params = _pp(state.processor["VoicePanel0"])
    voices = None
    rest = {}
    for name, value in values.items():
        if _key(name) == "voices":
            voices = value
        elif _key(name) != "params":
            rest[name] = value
    done = _set_many("VoicePanel", params, rest, S.VOICE_ALIASES, state.warnings)
    if voices is not None:
        if not isinstance(voices, list) or len(voices) > 8:
            raise PatchError("voice.voices must be a list of up to 8 {detune, pan, cutoff, "
                             "env_time, mod1, mod2}")
        for n, voice in enumerate(voices, 1):
            for name, value in (voice or {}).items():
                column = S.VOICE_COLUMNS.get(_key(name))
                if column is None:
                    raise PatchError("voice %d: unknown column %r (%s)" % (
                        n, name, ", ".join(S.VOICE_COLUMNS)))
                params["kParamVoice%d%s" % (n, column)] = float(_split(value)[0])
        done.append("%d voices" % len(voices))
    if isinstance(values.get("params"), dict):
        params.update(values["params"])
    return ["Voice " + ", ".join(done)] if done else []


def _macro_section(state: State, macros: dict[str, Any]) -> list[str]:
    done = []
    for name, value in macros.items():
        index = _index(name, 8, "macro number")
        module = state.processor["Macro%d" % index]
        if isinstance(value, dict):
            if "name" in value:
                module["name"] = str(value["name"])
            if "value" in value:
                _pp(module)["kParamValue"] = float(_split(value["value"])[0])
        else:
            _pp(module)["kParamValue"] = float(_split(value)[0])
        done.append("Macro %d" % (index + 1))
    return done


def _routing_section(state: State, routing: dict[str, Any]) -> list[str]:
    done = []
    for source, values in routing.items():
        params = _routing_slot(state.processor, source)
        if not isinstance(values, dict):
            values = {"to": values}
        for name, value in values.items():
            param = resolve_param("RoutingSlot", name, S.ROUTING_ALIASES)
            if param == "RoutingDest":
                dest = S.ROUTING_DEST.get(str(value).strip().lower())
                if dest is None:
                    raise PatchError("routing %s: 'to' must be one of %s" % (
                        source, ", ".join(S.ROUTING_DEST)))
                params["kParamRoutingDest"] = dest
            elif param == "FilterBalance" and isinstance(value, str) and \
                    _key(value) in ("f1", "filter1", "f2", "filter2", "both"):
                params["kParamFilterBalance"] = {"f1": -100.0, "filter1": -100.0, "f2": 100.0,
                                                 "filter2": 100.0, "both": 0.0}[_key(value)]
            else:
                params["kParam" + param] = float(_split(value)[0])
        done.append("Routing %s" % source)
    return done


# ---------------------------------------------------------------------------------- mod --

def parse_source(value: Any) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    key = re.sub(r"\s+", " ", str(value).strip().lower().replace("_", " "))
    key = re.sub(r"^(lfo|env|macro)(\d)", r"\1 \2", key)
    key = {"envelope 1": "env 1", "envelope 2": "env 2", "envelope 3": "env 3",
           "envelope 4": "env 4"}.get(key, key)
    if key in S.MOD_SOURCES:
        return S.MOD_SOURCES[key]
    raise PatchError("unknown mod source %r (env 1-4, lfo 1-10, macro 1-8, velocity, note, "
                     "mod wheel, aftertouch, or a number)" % value)


def _dest_fx(state: State, rack: int | None, position: int | None, fx_type: str | None,
             param_text: str) -> tuple[str, int, int, str]:
    candidates = []
    for r in ([rack] if rack is not None else [0, 1, 2]):
        for pos, entry in enumerate(state.processor["FXRack%d" % r].get("FX", [])):
            name = next(iter(entry))
            if (position is None or pos == position) and (fx_type is None or name == fx_type):
                candidates.append((r, pos, name))
    if not candidates:
        raise PatchError("mod dest: no such FX module in the patch (add it under 'fx' first)")
    r, pos, name = candidates[0]
    aliases = dict(S.FX_COMMON_ALIASES)
    aliases.update(S.FX_ALIASES_BY_TYPE.get(name, {}))
    param = resolve_param(name, param_text, aliases)
    ids = {v: k for k, v in S.FX_PARAMS.get(name, {}).items()}
    if param not in ids:
        raise PatchError("mod dest: %s %s cannot be modulated (modulatable: %s)" % (
            name[2:], param, ", ".join(S.FX_PARAMS.get(name, {}).values())))
    return name, r * 100 + pos, ids[param], param


def parse_dest(state: State, value: Any) -> tuple[str, int, int, str]:
    """``(destModuleTypeString, destModuleID, destModuleParamID, kParam suffix)``."""
    if isinstance(value, dict):
        return (value["module"], int(value.get("id", 0)), int(value["param_id"]),
                str(value["param"]).replace("kParam", ""))
    text = re.sub(r"\s+", " ", str(value).strip())
    low = text.lower().replace(">", " ")

    def lookup(table: dict[int, str], module: str, rest: str, aliases: dict[str, str]):
        param = resolve_param(module, rest, aliases)
        ids = {v: k for k, v in table.items()}
        if param not in ids:
            raise PatchError("mod dest %r: %s cannot be modulated" % (value, param))
        return ids[param], param

    match = re.match(r"^(?:osc\s*)?(a|b|c|noise|sub)\s+(.+)$", low)
    if match and not low.startswith("sub osc>"):
        slot = S.OSC_SLOTS[match.group(1)]
        rest = match.group(2)
        key = _key(rest)
        if key in ("filterbalance", "balance", "bus1", "bus2"):
            pid, param = lookup(S.ROUTING_PARAMS, "RoutingSlot", rest, S.ROUTING_ALIASES)
            return "RoutingSlot", slot, pid, param
        if slot <= 2 and (key in S.WT_ALIASES or key in ("wtpos",)):
            pid, param = lookup(S.WTOSC_PARAMS, "WTOsc", rest, S.WT_ALIASES)
            return "WTOsc", slot, pid, param
        if slot == 3 and key in ("pitch", "color", "noisepitch", "fine", "phase",
                                 "randomphase", "randphase"):
            key = {"pitch": "color", "phase": "initialphase", "randphase": "randomphase"}.get(
                key, key)
            pid, param = lookup(S.NOISEOSC_PARAMS, "NoiseOsc", key, S.NOISE_ALIASES)
            return "NoiseOsc", slot, pid, param
        pid, param = lookup(S.OSC_PARAMS, "Osc", rest, S.OSC_ALIASES)
        return "Oscillator", slot, pid, param
    match = re.match(r"^filter\s*([12])\s+(.+)$", low)
    if match:
        rest = match.group(2)
        if _key(rest) in ("bus1", "bus2"):
            pid, param = lookup(S.ROUTING_PARAMS, "RoutingSlot", rest, S.ROUTING_ALIASES)
            return "RoutingSlot", 4 + int(match.group(1)), pid, param
        pid, param = lookup(S.FILTER_PARAMS, "VoiceFilter", rest, S.FILTER_ALIASES)
        return "VoiceFilter", int(match.group(1)) - 1, pid, param
    match = re.match(r"^env(?:elope)?\s*([1-4])\s+(.+)$", low)
    if match:
        pid, param = lookup(S.ENV_PARAMS, "Env", match.group(2), S.ENV_ALIASES)
        return "Env", int(match.group(1)) - 1, pid, param
    match = re.match(r"^lfo\s*(10|[1-9])\s+(.+)$", low)
    if match:
        pid, param = lookup(S.LFO_PARAMS, "LFO", match.group(2), S.LFO_ALIASES)
        return "LFO", int(match.group(1)) - 1, pid, param
    match = re.match(r"^macro\s*([1-8])$", low)
    if match:
        return "Macro", int(match.group(1)) - 1, 0, "Value"
    match = re.match(r"^fx\s*(main|bus\s*1|bus\s*2)\s*(\d+)\s+(.+)$", low)
    if match:
        rack = S.FX_RACKS[match.group(1).replace(" ", "")]
        return _dest_fx(state, rack, int(match.group(2)) - 1, None, match.group(3))
    match = re.match(r"^(?:(main|bus\s*1|bus\s*2)\s+)?([a-z/+]+)\s+(.+)$", low)
    if match:
        try:
            fx_type = _fx_type(match.group(2))
        except PatchError:
            fx_type = None
        if fx_type:
            rack = S.FX_RACKS[match.group(1).replace(" ", "")] if match.group(1) else None
            return _dest_fx(state, rack, None, fx_type, match.group(3))
    if _key(low) in ("envscaling", "envtimescaling", "lfoscaling", "lfotimescaling"):
        pid, param = lookup(S.VOICEPANEL_PARAMS, "VoicePanel", low, S.VOICE_ALIASES)
        return "VoicePanel", 0, pid, param
    aliases = dict(S.GLOBAL_ALIASES, tuning="MasterTuning", maintuning="MasterTuning",
                   mastertuning="MasterTuning", a4="MasterTuning")
    try:
        pid, param = lookup(S.GLOBAL_PARAMS, "Global", low, aliases)
        return "Global", 0, pid, param
    except PatchError:
        pass
    raise PatchError("unknown mod dest %r: use e.g. 'A Fine', 'B WT Pos', 'Sub Level', "
                     "'Filter 1 Cutoff', 'Env 2 Decay', 'LFO 1 Rate', 'Macro 3', "
                     "'Delay Wet', 'FX main 2 mix', 'A Bus1', 'Main Vol', 'Porta Time'"
                     % value)


_PITCH_UNITS = {"st": 1.0, "semi": 1.0, "semis": 1.0, "semitone": 1.0, "semitones": 1.0,
                "ct": 0.01, "cent": 0.01, "cents": 0.01, "oct": 12.0, "octave": 12.0,
                "octaves": 12.0}


def mod_amount(dest_type: str, param: str, value: Any, bipolar: bool = False,
               what: str = "mod") -> float:
    """kParamAmount (-100..100 % of the dest span) for an amount, also in st / ct / oct.

    A pitch amount is the shift at the source's maximum: "-12 st" on Semi moves the pitch down
    12 semitones. With ``bipolar`` it is the peak of the swing (Serum spreads a bipolar amount
    over both sides, so "±1 st" needs twice the unipolar amount).
    """
    number, unit = _split(value)
    if unit in ("", "%"):
        amount = number
    elif unit in _PITCH_UNITS:
        span = S.PITCH_SPAN_ST.get((dest_type, param))
        if span is None:
            raise PatchError("%s: %r needs a pitch destination (Osc Coarse ±64 st, Semi ±12 st, "
                             "Octave ±4 oct, Fine ±100 ct); %s %s takes a %% amount%s"
                             % (what, value, dest_type, param,
                                " (its range in st is not known)" if param == "MasterTuning"
                                else ""))
        amount = number * _PITCH_UNITS[unit] / span * 100.0 * (2.0 if bipolar else 1.0)
        if abs(amount) > 100.0 + 1e-9:
            limit = span / (2.0 if bipolar else 1.0)
            raise PatchError("%s: %r is beyond the range of %s %s (at most ±%g st%s)"
                             % (what, value, dest_type, param, limit,
                                " bipolar" if bipolar else ""))
        amount = max(-100.0, min(100.0, amount))
    else:
        raise PatchError("%s: amount %r: use %% (or a plain number), or st / ct / oct for pitch"
                         % (what, value))
    if not math.isfinite(amount) or not -100.0 <= amount <= 100.0:
        raise PatchError("%s: amount must be -100..100 (%% of the dest range), got %r"
                         % (what, value))
    return amount


def _mod_section(state: State, mods: list[Any]) -> list[str]:
    proc, done = state.processor, []
    free = [i for i in range(64) if not isinstance(proc["ModSlot%d" % i].get("source"), list)
            or "destModuleTypeString" not in proc["ModSlot%d" % i]]
    for n, mod in enumerate(mods):
        if not isinstance(mod, dict):
            raise PatchError("mod[%d] must be {source, dest, amount, bipolar?, ...}" % n)
        if "slot" in mod:
            slot = _index(mod["slot"], 64, "mod slot")
            if slot in free:
                free.remove(slot)
        elif free:
            slot = free.pop(0)
        else:
            raise PatchError("all 64 mod matrix slots are used")
        source = parse_source(mod.get("source", 0))
        aux = parse_source(mod["aux"]) if mod.get("aux") not in (None, "", "none") else 0
        dest_type, dest_id, param_id, param = parse_dest(state, mod.get("dest"))
        params: dict[str, Any] = {}
        amount = mod_amount(dest_type, param, mod.get("amount", 100),
                            bool(mod.get("bipolar")), "mod[%d] %s" % (n, mod.get("dest")))
        params["kParamAmount"] = amount
        if mod.get("bipolar"):
            params["kParamBipolar"] = 1.0
        for name, kparam in (("curve", "kParamCurveIn"), ("curve_out", "kParamCurveOut"),
                             ("out", "kParamOut"), ("smooth_rise", "kParamSmoothRise"),
                             ("smooth_fall", "kParamSmoothFall")):
            if mod.get(name) is not None:
                params[kparam] = float(_split(mod[name])[0])
        if mod.get("aux_invert"):
            params["kParamAuxInverted"] = 1.0
        if mod.get("bypass"):
            params["kParamBypass"] = 1.0
        proc["ModSlot%d" % slot] = {
            "destModuleID": dest_id, "destModuleParamID": param_id,
            "destModuleParamName": "kParam" + param, "destModuleTypeString": dest_type,
            "plainParams": params, "source": [source, aux]}
        if source in S.UNVERIFIED_SOURCES or aux in S.UNVERIFIED_SOURCES:
            state.warnings.append("mod source code 18 (aftertouch) is read from presets, "
                                  "not confirmed in the Serum GUI")
        done.append("Mod %d: %s > %s" % (slot + 1, mod.get("source"), mod.get("dest")))
    return done


def _raw_section(state: State, raw: dict[str, Any]) -> list[str]:
    done = []
    for module_name, values in raw.items():
        target = state.controller if module_name.startswith("controller.") else state.processor
        key = module_name.split(".", 1)[1] if module_name.startswith("controller.") else \
            module_name
        if key not in target:
            raise PatchError("raw: no module %r in the state" % module_name)
        module = target[key]
        if not isinstance(values, dict) or not isinstance(module, dict):
            target[key] = values
        else:
            for name, value in values.items():
                if name.startswith("kParam"):
                    if isinstance(value, bool):
                        value = 1.0 if value else 0.0
                    elif isinstance(value, int):
                        value = float(value)
                    _pp(module)[name] = value
                else:
                    module[name] = value
        done.append("raw %s" % module_name)
    return done


# ======================================================================================
# build
# ======================================================================================

_SECTIONS = ("base", "name", "author", "description", "osc", "filter", "env", "lfo", "fx",
             "mod", "global", "voice", "macros", "routing", "raw")


@dataclass
class Patch:
    processor: bytes
    controller: bytes
    state: State
    applied: list[str]

    @property
    def vstpreset(self) -> bytes:
        return codec.build_vstpreset(self.processor, self.controller)

    def serum_preset(self) -> bytes:
        """The same sound as a ``.SerumPreset`` file (Serum's own browser can open it)."""
        body = dict(self.state.processor)
        body.pop("component", None)
        for key, value in self.state.controller.items():
            if key in body and isinstance(value, dict) and isinstance(body[key], dict):
                body[key] = {**body[key], **value}
            elif key not in body and value is not None and key != "component":
                body[key] = value
        body["fileType"] = "SerumPreset"
        header = {k: v for k, v in self.state.controller_header.items() if k != "component"}
        header["fileType"] = "SerumPreset"
        header["tags"] = body.get("tags", [])
        return codec.encode(header, _finalize(body))


def build_patch(spec: dict[str, Any] | None) -> Patch:
    """Apply a patch description to Init (or ``spec["base"]``); see the module docstring."""
    spec = dict(spec or {})
    unknown = [k for k in spec if k not in _SECTIONS]
    if unknown:
        raise PatchError("unknown patch section(s) %s (accepted: %s)" % (
            ", ".join(map(repr, unknown)), ", ".join(_SECTIONS)))
    state = load_base(spec.get("base"))
    applied: list[str] = []
    for section, handler in (("osc", _osc_section), ("filter", _filter_section),
                             ("env", _env_section), ("lfo", _lfo_section),
                             ("fx", _fx_section), ("mod", _mod_section),
                             ("global", _global_section), ("voice", _voice_section),
                             ("macros", _macro_section), ("routing", _routing_section),
                             ("raw", _raw_section)):
        value = spec.get(section)
        if value is None:
            continue
        if section == "mod":
            if not isinstance(value, list):
                raise PatchError("mod must be a list of {source, dest, amount, ...}")
        elif not isinstance(value, dict):
            raise PatchError("%s must be an object" % section)
        else:
            for item in value.values() if section in ("filter", "env", "lfo") else ():
                if not isinstance(item, (dict, bool)):
                    raise PatchError("%s entries must be objects" % section)
        applied += handler(state, value)
    name = spec.get("name")
    for key, value in (("presetName", name), ("presetAuthor", spec.get("author")),
                       ("presetDescription", spec.get("description"))):
        if value is not None:
            state.controller[key] = str(value)
            state.controller_header[key] = str(value)
    check_types(state.processor)
    processor = codec.encode(state.processor_header, _finalize(state.processor))
    controller = codec.encode(state.controller_header, _finalize(state.controller))
    return Patch(processor, controller, state, applied)


# ======================================================================================
# describe (state -> readable summary)
# ======================================================================================

def _label_source(code: int) -> str:
    if code in S.SOURCE_LABEL:
        return S.SOURCE_LABEL[code]
    if code in S.GUESSED_SOURCES:
        return "source %d (%s)" % (code, S.GUESSED_SOURCES[code])
    return "source %d" % code


def _db(amplitude: float, power: float = 20.0) -> str:
    if amplitude <= 0:
        return "-inf dB"
    return "%.1f dB" % (power * math.log10(amplitude))


def _ms(seconds: float) -> str:
    return "%.0f ms" % (seconds * 1000.0) if seconds < 1 else "%.2f s" % seconds


def _sync_label(time: float, offset: float | None) -> str:
    name = min(S.DELAY_SYNC_TIMES, key=lambda k: abs(math.log(S.DELAY_SYNC_TIMES[k] /
                                                              max(time, 1e-6))))
    name = {"1/1": "1 bar", "2/1": "2 bars", "4/1": "4 bars"}.get(name, name)
    if offset is not None and abs(offset - S.DELAY_OFFSET_DOTTED) < 0.01:
        return name + " dotted"
    if offset is not None and abs(offset - S.DELAY_OFFSET_TRIPLET) < 0.01:
        return name + " triplet"
    if offset not in (None, 1.0):
        return "%s x%.3g" % (name, offset)
    return "~" + name if not any(abs(time - v) < 1e-4 for v in S.DELAY_SYNC_TIMES.values()) \
        else name


def _fx_units(fx_type: str, params: dict[str, Any]) -> dict[str, str]:
    units = {}
    if isinstance(params.get("kParamLevelOut"), (int, float)):
        units["level"] = _db(2.0 * params["kParamLevelOut"], 40.0)
    if fx_type == "FXDelay":
        synced = params.get("kParamBeatSync", 1.0) != 0.0
        units["sync"] = "BPM" if synced else "MS"
        for side in ("L", "R"):
            time = params.get("kParamTime" + side)
            if isinstance(time, (int, float)):
                units["time" + side] = _sync_label(time, params.get("kParamOffset" + side)) \
                    if synced else _ms(time)
    return units


def describe_state(body: dict[str, Any]) -> dict[str, Any]:
    """Readable summary of a decoded processor state or preset body."""
    out: dict[str, Any] = {}
    for slot in range(5):
        module = body.get("Oscillator%d" % slot) or {}
        params = module.get("plainParams")
        params = params if isinstance(params, dict) else {}
        enabled = params.get("kParamEnable", 1.0 if slot == 0 else 0.0)
        if not enabled:
            continue
        entry = {k[6:]: v for k, v in params.items()}
        wt = module.get("WTOsc%d" % slot)
        if isinstance(wt, dict):
            entry["wavetable"] = wt.get("relativePathToWT")
            if isinstance(wt.get("plainParams"), dict):
                entry.update({k[6:]: v for k, v in wt["plainParams"].items()})
        if isinstance(entry.get("Volume"), (int, float)):
            entry["Volume_db"] = _db(entry["Volume"])
        out.setdefault("osc", {})[S.OSC_LABEL[slot]] = entry
    for index in range(2):
        params = (body.get("VoiceFilter%d" % index) or {}).get("plainParams")
        if isinstance(params, dict) and params.get("kParamEnable"):
            entry = {k[6:]: v for k, v in params.items() if k != "kParamEnable"}
            if isinstance(entry.get("Freq"), (int, float)):
                entry["Freq_hz"] = round(cutoff_to_hz(entry["Freq"]), 1)
            if isinstance(entry.get("LevelOut"), (int, float)):
                entry["LevelOut_db"] = _db(2.0 * entry["LevelOut"], 40.0)
            out.setdefault("filter", {})[str(index + 1)] = entry
    for rack in range(3):
        fx = (body.get("FXRack%d" % rack) or {}).get("FX") or []
        if fx:
            entries = []
            for e in fx:
                fx_type = next(iter(e))
                params = (e[fx_type] or {}).get("plainParams")
                params = params if isinstance(params, dict) else {}
                entries.append({"type": fx_type[2:], **{k[6:]: v for k, v in params.items()},
                                **({"units": _fx_units(fx_type, params)}
                                   if _fx_units(fx_type, params) else {})})
            out.setdefault("fx", {})[S.FX_RACK_LABEL[rack]] = entries
    mods = []
    for slot in range(64):
        module = body.get("ModSlot%d" % slot) or {}
        if "destModuleTypeString" not in module:
            continue
        params = module.get("plainParams") if isinstance(module.get("plainParams"), dict) \
            else {}
        source = module.get("source") or [0, 0]
        span = S.PITCH_SPAN_ST.get((module["destModuleTypeString"],
                                    module.get("destModuleParamName", "")[6:]))
        pitch = {}
        if span and isinstance(params.get("kParamAmount", 0.0), (int, float)):
            shift = params.get("kParamAmount", 0.0) / 100.0 * span
            if params.get("kParamBipolar"):
                shift /= 2.0
            pitch = {"amount_pitch": ("±" if params.get("kParamBipolar") else "") + (
                "%g ct" % round(abs(shift) * 100 if params.get("kParamBipolar") else shift * 100, 2)
                if span <= 2 else "%g st" % round(abs(shift) if params.get("kParamBipolar")
                                                  else shift, 3))}
        mods.append({"slot": slot + 1, "source": _label_source(source[0]),
                     **pitch,
                     **({"aux": _label_source(source[1])} if source[1:2] and source[1] else {}),
                     "dest": "%s %d %s" % (module["destModuleTypeString"],
                                           module["destModuleID"],
                                           module.get("destModuleParamName", "")[6:]),
                     "amount": params.get("kParamAmount", 0.0),
                     **({"bipolar": True} if params.get("kParamBipolar") else {})})
    if mods:
        out["mod"] = mods
    for index in range(4):
        params = (body.get("Env%d" % index) or {}).get("plainParams")
        if isinstance(params, dict) and params:
            entry = {k[6:]: v for k, v in params.items()}
            units = {name.lower(): _ms(entry[name]) for name in ("Attack", "Hold", "Decay",
                                                                 "Release")
                     if isinstance(entry.get(name), (int, float))}
            if isinstance(entry.get("Sustain"), (int, float)):
                units["sustain"] = _db(entry["Sustain"], 40.0)
            if units:
                entry["units"] = units
            out.setdefault("env", {})[str(index + 1)] = entry
    for key, label in (("Global0", "global"), ("VoicePanel0", "voice")):
        params = (body.get(key) or {}).get("plainParams")
        if isinstance(params, dict) and params:
            out[label] = {k[6:]: v for k, v in params.items()}
    glob = out.get("global") or {}
    if isinstance(glob.get("PortamentoTime"), (int, float)):
        glob["PortamentoTime_ms"] = _ms(glob["PortamentoTime"])
    if isinstance(glob.get("MasterVolume"), (int, float)):
        glob["MasterVolume_db"] = _db(glob["MasterVolume"], 10.0)
    macros = {}
    for index in range(8):
        module = body.get("Macro%d" % index) or {}
        params = module.get("plainParams") if isinstance(module.get("plainParams"), dict) \
            else {}
        if module.get("name") or params:
            macros[str(index + 1)] = {k: v for k, v in (
                ("name", module.get("name")), ("value", params.get("kParamValue"))) if v}
    if macros:
        out["macros"] = macros
    for index in range(10):
        module = body.get("LFO%d" % index) or {}
        params = module.get("plainParams") if isinstance(module.get("plainParams"), dict) \
            else {}
        if params or module.get("curveData"):
            entry = {k[6:]: v for k, v in params.items()}
            if module.get("curveData"):
                entry["points"] = module["curveData"].get("numPoints")
            out.setdefault("lfo", {})[str(index + 1)] = entry
    return out


# ======================================================================================
# files
# ======================================================================================

def patch_folder() -> Path:
    """Where generated patches are written (DARKLIVE_SERUM_PATCH_DIR overrides)."""
    override = os.environ.get("DARKLIVE_SERUM_PATCH_DIR")
    if override:
        return Path(os.path.expandvars(os.path.expanduser(override)))
    return Path.home() / "Documents" / "DarkLive" / "Serum 2 Patches"


def safe_name(name: str | None) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name or "DarkLive Patch")).strip(" .")
    return text[:80] or "DarkLive Patch"


def write_patch(patch: Patch, name: str | None = None,
                folder: str | Path | None = None) -> dict[str, str]:
    """Write ``<name>.vstpreset`` (what Live loads) and ``<name>.SerumPreset`` (Serum's own
    browser); returns their paths."""
    target = Path(os.path.expandvars(os.path.expanduser(str(folder)))) if folder else \
        patch_folder()
    target.mkdir(parents=True, exist_ok=True)
    stem = safe_name(name or patch.state.controller.get("presetName"))
    vst = target / (stem + ".vstpreset")
    vst.write_bytes(patch.vstpreset)
    serum = target / (stem + ".SerumPreset")
    serum.write_bytes(patch.serum_preset())
    return {"vstpreset": str(vst), "serum_preset": str(serum)}
