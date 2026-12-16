"""Serum 2 full patch writing: oscillators + wavetables, filters, envelopes, LFO shapes, the
mod matrix, the FX rack (Main / Bus 1 / Bus 2), Global and Voice Control, macros.

Serum 2 keeps most of a sound outside its VST3 parameters (FX modules, mod-matrix routes,
LFO shapes, wavetables, Global/Voice settings), so DarkLive writes Serum's own state
(``darklive_mcp.serum2``: XferJson + zstd + CBOR, the format of ``.SerumPreset``) into a
``.vstpreset`` and loads it through the same generated rack as ``live_plugin_expose`` — the
exposed parameters then stay controllable and automatable. Schema: ``docs/SERUM2_STATE.md``.
"""

from __future__ import annotations

import asyncio
import os
import time as _time
from pathlib import Path
from typing import Any

from . import bridge_call, drop_none, tool_error
from ..client import BridgeClient
from ..serum2 import codec
from ..serum2.patch import PatchError, build_patch, describe_state, find_content, write_patch

_CALL_TIMEOUT = 45.0
_POLL_SECONDS = 1.0
_MAX_WAIT = 600.0


def _is_error(value: Any) -> bool:
    return isinstance(value, dict) and "error" in value and "type" in value


def build_files(patch: dict[str, Any], save_as: str | None = None,
                folder: str | None = None) -> dict[str, Any]:
    """Build + write a patch; ``{"files", "applied", "warnings"}`` (raises PatchError)."""
    built = build_patch(patch)
    try:
        files = write_patch(built, save_as or patch.get("name"), folder)
    except OSError as error:
        raise PatchError("cannot write the patch file: %s" % error) from None
    return {"files": files, "applied": built.applied, "warnings": built.state.warnings,
            "base": built.state.base}


def register(mcp: Any, bridge: BridgeClient) -> None:
    """Register the Serum 2 patch tools on the MCP app."""

    @mcp.tool()
    async def live_serum_patch(
        patch: dict[str, Any],
        track: str | int | None = None,
        new_track: bool = False,
        track_name: str | None = None,
        parameters: list[str] | None = None,
        values: dict[str, Any] | None = None,
        replace: bool = True,
        save_as: str | None = None,
        editor_open: bool | None = None,
        dry_run: bool = False,
        wait_seconds: float = 30.0,
    ) -> Any:
        """Write a COMPLETE Serum 2 sound — FX rack, mod matrix, LFO shapes, wavetables,
        Global/Voice Control, macros — and load it on a track, with its parameters exposed
        to Live. Use this for Serum 2 sound design instead of live_plugin_expose + knobs
        (those reach only VST3 parameters: no FX, no mod routes, no LFO shapes).

        patch (all sections optional; human names, values in Serum units or with units):
          {"name": "Dark Pad", "base": "init" | a .SerumPreset name/path to start from,
           "osc": {"A": {"wavetable": "DM - OSCAR", "level": "-6 dB", "octave": -1,
                         "semi": 0, "fine": "7 ct", "pan": 0, "unison": 4, "detune": 0.15,
                         "blend": 50, "width": 100, "wt_pos": "40 %", "warp": "sync",
                         "warp_amount": 0.3, "warp2": "fm (osc)", "random_phase": 100},
                   "B": {...}, "C": {...},   (B/C/noise/sub switch on when given)
                   "noise": {"sample": "AC hum1", "level": 0.2, "pitch": 0.5},
                   "sub": {"shape": "square", "octave": -1, "level": "-6 dB"}},
           "filter": {"1": {"type": "MG Low 24", "cutoff": "800 Hz", "res": 30,
                            "drive": 20, "mix": 100, "input": ["A", "B", "sub"]},
                      "2": {...}},
           "env": {"1": {"attack": "5 ms", "hold": 0, "decay": "300 ms",
                         "sustain": "-6 dB", "release": "1.2 s"}, "2": ..., "3", "4"},
           "lfo": {"1": {"shape": "sine"|"triangle"|"square"|"saw up"|"saw down"|"chaos"|
                         "random", "rate": "1/4" | "1/8T" | "1/16D" | "2 bar" | "3 Hz",
                         "mode": "trig"|"free"|"env", "rise": "200 ms", "delay": 0,
                         "smooth": 0, "phase": 90}},
           "mod": [{"source": "LFO 1", "dest": "A Fine", "amount": 10, "bipolar": true},
                   {"source": "Env 2", "dest": "Filter 1 Cutoff", "amount": 40},
                   {"source": "Macro 1", "dest": "Reverb Wet", "amount": 60,
                    "aux": "Mod Wheel", "curve": 30}],
             sources: Env 1-4, LFO 1-10, Macro 1-8, Velocity, Note, Mod Wheel, Aftertouch;
             dests: "A|B|C <Level|Pan|Octave|Semi|Coarse|Fine|Unison|Detune|Blend|Width|WT Pos|
             Warp|Warp 2|Phase>", "Noise Level|Pitch", "Sub Level", "Filter 1|2 <Cutoff|Res|
             Drive|Var|Mix|Level>", "Env n <Attack..Release>", "LFO n <Rate|Smooth|Rise|
             Delay|Phase>", "Macro n", "<FX type> <param>" ("Delay Wet", "Reverb Size"),
             "FX main|bus1|bus2 <n> <param>", "A Bus1", "Main Vol", "Porta Time",
             "Master Tuning", "Env Scaling", "LFO Scaling". amount = -100..100 % of the dest
             span (Fine: 10 bipolar = ±10 ct), or for pitch dests "-12 st", "+7 st", "50 ct",
             "1 oct": Coarse ±64 st, Semi ±12 st (span 24: "-12 st" = -50 %), Octave ±4 oct,
             Fine ±100 ct; bipolar = peak of the swing. Not for Master Tuning (span unknown).
           "fx": {"main": [{"type": "distortion", "mode": "downsample", "drive": 40,
                            "mix": 70},
                           {"type": "delay", "time": "310 ms", "feedback": 40, "mix": 20,
                            "level": "+3 dB"},
                           {"type": "reverb", "type_": "hall", "size": 70, "mix": 30}],
                  "bus1": [...], "bus2": [...]},
             types: distortion, flanger, phaser, chorus, delay, comp, reverb, eq, filter,
             hyper, bode, convolve ("ir": "Long/Digital Chamber"), utility, split;
             "preset": "Delay/Normal - 310ms, 9 Repeats" loads a Serum Effect Chain file;
             "params": {"kParamX": v} raw; "bypass": true. "level" in dB (0 dB = 0.5,
             max +12 dB). Delay "time" sets both channels unless "timer" is given:
             "310 ms" (sync off) or a division "1/8", "1/8D" (dotted), "1/4T" (triplet),
             "1 bar", "2 bars", "4 bars" (sync on); "sync": true|false sets the BPM/MS
             switch explicitly.
           "global": {"mono": true, "legato": true, "poly": 8, "porta": "60 ms",
                      "porta_curve": 50, "always": true, "scaled": false, "bend_up": 2,
                      "bend_down": -12, "volume": "-3 dB", "transpose": -12, "tuning": 432,
                      "quality": 2, "swing": 0},
           "voice": {"random_detune": 10, "random_pan": 20, "random_cutoff": 5,
                     "random_env": 5, "env_scaling": 50, "lfo_scaling": 50,
                     "voices": [{"detune": -5, "pan": -20, "cutoff": 3}, ...]},  (Voice Control)
           "macros": {"1": {"name": "CUTOFF", "value": 50}},
           "routing": {"B": {"to": "filter"|"direct"|"none", "balance": "F1"|"F2"|"both",
                             "bus1": 40, "bus2": 0}, "filter 1": {"bus1": 30}},
           "raw": {"Global0": {"kParamOversampling": 2.0}}}
        Values: numbers are Serum's plain units (cutoff 0..1, times in s, %, ct); strings
        convert ("800 Hz", "20 ms", "-6 dB", "-inf dB", "30 %"). Unknown names fail with the
        list of accepted ones; a value that is not a number where Serum needs one fails before
        anything is written (Serum would load such a patch as Init).

        Args:
            patch: The patch description (above).
            track: Target track (index, name, path); omitted = selected track.
            new_track: Create a new MIDI track for it.
            track_name: Name for the new track (default: the patch name).
            parameters: Parameters/groups to expose (as live_plugin_expose; default
                ["sound_design"], max 128).
            values: After loading, set exposed parameters by display text
                ({"Filter 1 Freq": "900 Hz"}) — for tweaks Live should own (automation).
            replace: Replace Serum (or the DarkLive rack) already on the track.
            save_as: File name for the patch (default: patch name). Files go to
                ~/Documents/DarkLive/Serum 2 Patches (DARKLIVE_SERUM_PATCH_DIR): a .vstpreset
                (Live) and a .SerumPreset (open it in Serum's browser).
            editor_open: true/false opens/closes the Serum window after loading.
            dry_run: Only build and check the patch and write the files; Live is not touched.
            wait_seconds: How long to wait while Live indexes a new rack file (0..600).

        Returns:
            {status, track, device (Serum path for live_device_*), rack, exposed_count,
             applied: [what was written], warnings?, files: {vstpreset, serum_preset},
             set?: {parameter: display}, problems?}

        Gotchas:
            Live's API cannot read Serum's current sound: a new patch replaces it. FX-rack
            parameters reach Live only as "FX Main Param n" slots. State format: Serum 2.0.23
            (newer versions migrate it). One undo step for the load.
        """
        cmd = "serum.patch"
        if not isinstance(patch, dict):
            return tool_error("patch must be an object (see the tool description)", cmd=cmd)
        if new_track and track is not None:
            return tool_error("pass either track or new_track, not both", cmd=cmd)
        if not 0 <= wait_seconds <= _MAX_WAIT:
            return tool_error(f"wait_seconds must be 0..{_MAX_WAIT:g}", cmd=cmd)
        if values is not None and not isinstance(values, dict):
            return tool_error("values must be {parameter: value}", cmd=cmd)
        try:
            built = await asyncio.to_thread(build_files, patch, save_as)
        except PatchError as error:
            return tool_error(str(error), cmd=cmd)
        except Exception as error:  # a tool never raises
            return tool_error("could not build the patch: %s" % error, cmd=cmd,
                              type="internal")
        report: dict[str, Any] = {"applied": built["applied"], "files": built["files"]}
        if built["base"] != "init":
            report["base"] = built["base"]
        if built["warnings"]:
            report["warnings"] = built["warnings"]
        if dry_run:
            return {"dry_run": True, **report}
        args = {**drop_none(track=track, track_name=track_name or (
                    patch.get("name") if new_track else None)),
                "parameters": parameters or ["sound_design"], "plugin": "Serum 2",
                "preset_file": built["files"]["vstpreset"], "replace": replace,
                "new_track": new_track, "name": "Serum 2 Rack"}
        deadline = _time.monotonic() + wait_seconds
        while True:
            result = await asyncio.to_thread(bridge_call, bridge, "plugin_racks.expose", args,
                                             _CALL_TIMEOUT)
            if _is_error(result) or not isinstance(result, dict):
                return {**result, **report} if isinstance(result, dict) else result
            if result.get("status") != "indexing":
                break
            if _time.monotonic() >= deadline:
                return {**result, "timed_out": True, **report}
            await asyncio.sleep(_POLL_SECONDS)
        out = {k: result.get(k) for k in ("status", "track", "device", "rack", "rack_name",
                                          "exposed_count", "state", "missing", "problems")
               if result.get(k) not in (None, [], {})}
        missing = out.get("missing") or []
        fx_slots = [m for m in missing if str(m).startswith("FX ") and " Param " in str(m)]
        if fx_slots:  # Serum renames its generic FX slots once FX modules are loaded
            rest = [m for m in missing if m not in fx_slots]
            if rest:
                out["missing"] = rest
            else:
                out.pop("missing")
            out["fx_slots_note"] = ("%d FX Param slots now carry the FX modules' own "
                                    "parameters (shown as 'Parameter #n')" % len(fx_slots))
        out.update(report)
        device = result.get("device")
        if device and editor_open is not None:
            window = await asyncio.to_thread(bridge_call, bridge, "plugins.set",
                                             {"device": device, "editor_open": editor_open})
            if isinstance(window, dict) and "editor_open" in window:
                out["editor_open"] = window["editor_open"]
        if device and values:
            changed = await asyncio.to_thread(bridge_call, bridge, "devices.set_parameters",
                                              {"device": device, "values": values})
            if _is_error(changed):
                out.setdefault("problems", []).append("values: %s" % changed.get("error"))
            else:
                out["set"] = {p.get("name"): p.get("display")
                              for p in changed.get("parameters", [])}
        return out

    @mcp.tool()
    def live_serum_describe(source: str, detail: str = "summary") -> Any:
        """Read a Serum 2 sound file and show what is in it: oscillators + wavetables,
        filters, FX racks with their settings, mod-matrix routes, LFOs, Global/Voice
        Control, macros. Use it to learn from a factory preset before writing a patch
        (sections map onto live_serum_patch), or to check a written patch.

        Args:
            source: A .SerumPreset / .vstpreset / .SerumFX path, or a factory/user preset
                name ("BA - Dual MG Bass") searched in the Serum 2 Presets folder.
            detail: "summary" (readable) or "raw" (the decoded state, large).

        Returns:
            {file, header: {presetName, presetAuthor, version, ...}, summary | state}
        """
        cmd = "serum.describe"
        try:
            path = Path(os.path.expandvars(os.path.expanduser(source.strip().strip("\"'"))))
            if not path.is_file():
                path, _root = find_content("Presets", source, (".serumpreset",))
            data = path.read_bytes()
            if data[:4] == b"VST3":
                chunks = codec.parse_vstpreset(data)["chunks"]
                header, body = codec.decode(chunks.get("Comp", b""))
                if chunks.get("Cont"):
                    ctrl_header, _ctrl = codec.decode(chunks["Cont"])
                    header = {**header, **{k: v for k, v in ctrl_header.items()
                                           if k.startswith("preset")}}
            else:
                header, body = codec.decode(data)
        except (PatchError, codec.StateError, OSError) as error:
            return tool_error(str(error), cmd=cmd)
        head = {k: v for k, v in header.items() if k != "hash"}
        if detail == "raw":
            return {"file": str(path), "header": head, "state": body}
        if detail != "summary":
            return tool_error("detail must be 'summary' or 'raw'", cmd=cmd)
        if header.get("fileType") == "SerumFX":
            fx_type = header.get("fxType")
            module = body.get(fx_type) or {}
            return {"file": str(path), "header": head, "fx": fx_type,
                    "params": module.get("plainParams")}
        return {"file": str(path), "header": head, "summary": describe_state(body)}
