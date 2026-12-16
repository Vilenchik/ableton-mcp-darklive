"""Device chains from a recipe: ``live_chain_apply``.

One call builds a whole device chain on a track: loads each device in order (built-in device,
browser preset or plug-in, optionally exposed through a DarkLive plug-in rack), sets its
parameters in Live's units, turns side-chains on and reports what did not work — without
stopping at the first problem. The recipes of the dark-electronics skill
(``references/recipes/*.json``) are this format.

Everything runs through existing bridge commands (``tracks.create``, ``devices.insert``,
``browser.load``, ``plugin_racks.expose``, ``devices.get``, ``devices.set_properties``,
``devices.set_parameters`` / ``devices.set_parameter``, ``devices.set_state``, ``routing.route``), so no Remote Script
change is needed.
"""

from __future__ import annotations

import asyncio
import re
import time as _time
from typing import Any

from . import bridge_call, drop_none, tool_error
from ..client import BridgeClient
from ..serum2.patch import PatchError, build_patch

#: Keys a step may carry.
_STEP_KEYS = {"device", "plugin", "query", "use", "category", "plugin_format", "expose",
              "params", "properties", "normalized", "sidechain", "sidechain_channel", "name", "active",
              "note", "optional", "patch"}
#: Exactly one of these says where the device comes from.
_SOURCES = ("device", "plugin", "query", "use")
_LOAD_TIMEOUT = 75.0
_EXPOSE_TIMEOUT = 45.0
_EXPOSE_WAIT = 30.0
_DIRECT_DEVICE = re.compile(r"^song\.(?:tracks|return_tracks)\[\d+\]\.devices\[(\d+)\]$|"
                            r"^song\.master_track\.devices\[(\d+)\]$")


def _is_error(value: Any) -> bool:
    return isinstance(value, dict) and "error" in value and "type" in value


def _error_line(value: Any) -> str:
    if _is_error(value):
        return str(value.get("error"))
    return str(value)


def normalize_recipe(recipe: Any) -> tuple[dict[str, Any], list[str]]:
    """Return ``({name?, track_type?, track_name?, steps}, problems)`` for a recipe.

    A recipe is a list of steps or a dict with ``devices`` (or ``steps``) and optional
    ``name``, ``track_type`` ("midi"/"audio"), ``track_name``. A step is a dict; a bare string
    is short for ``{"device": "<name>"}``.
    """
    problems: list[str] = []
    meta: dict[str, Any] = {}
    if isinstance(recipe, list):
        raw_steps = recipe
    elif isinstance(recipe, dict):
        raw_steps = recipe.get("devices", recipe.get("steps"))
        for key in ("name", "track_type", "track_name", "description"):
            if recipe.get(key) is not None:
                meta[key] = recipe[key]
        unknown = set(recipe) - {"devices", "steps", "name", "track_type", "track_name",
                                 "description", "genre", "notes", "source"}
        if unknown:
            problems.append("recipe: unknown keys %s" % ", ".join(sorted(unknown)))
    else:
        return {"steps": []}, ["recipe must be a list of steps or a dict with 'devices'"]
    if not isinstance(raw_steps, list) or not raw_steps:
        return {**meta, "steps": []}, problems + ["recipe has no devices"]
    track_type = meta.get("track_type")
    if track_type is not None and track_type not in ("midi", "audio"):
        problems.append("recipe: track_type must be 'midi' or 'audio'")
    steps = []
    for number, raw in enumerate(raw_steps, 1):
        step = {"device": raw} if isinstance(raw, str) else raw
        if not isinstance(step, dict):
            problems.append("step %d: must be a dict or a device name" % number)
            continue
        label = "step %d" % number
        unknown = set(step) - _STEP_KEYS
        if unknown:
            problems.append("%s: unknown keys %s" % (label, ", ".join(sorted(unknown))))
        sources = [key for key in _SOURCES if step.get(key) not in (None, "")]
        if len(sources) != 1:
            problems.append("%s: give exactly one of device, plugin, query, use" % label)
            continue
        params = step.get("params")
        if params is not None and not isinstance(params, dict):
            problems.append("%s: params must be a dict {parameter: value}" % label)
            continue
        properties = step.get("properties")
        if properties is not None:
            problem = _properties_problem(properties)
            if problem:
                problems.append("%s: %s" % (label, problem))
                continue
        expose = step.get("expose")
        if expose is not None:
            if sources[0] != "plugin":
                problems.append("%s: expose only applies to plugin steps" % label)
                continue
            if not isinstance(expose, list) or not all(isinstance(p, str) and p.strip()
                                                       for p in expose):
                problems.append("%s: expose must be a list of parameter names" % label)
                continue
        patch = step.get("patch")
        if patch is not None:
            if sources[0] != "plugin" or "serum" not in str(step.get("plugin", "")).lower():
                problems.append("%s: patch only applies to a Serum 2 plugin step" % label)
                continue
            if not isinstance(patch, dict):
                problems.append("%s: patch must be a Serum 2 patch description" % label)
                continue
            try:
                build_patch(patch)  # validate now so dry_run reports typos
            except PatchError as error:
                problems.append("%s: patch: %s" % (label, error))
                continue
        sidechain = step.get("sidechain")
        if sidechain is not None and (isinstance(sidechain, bool)
                                      or not isinstance(sidechain, (str, int))):
            problems.append("%s: sidechain must be a track name or index" % label)
            continue
        steps.append({**step, "_source": sources[0], "_number": number})
    return {**meta, "steps": steps}, problems


def _properties_problem(properties: Any) -> str | None:
    """Why a step's ``properties`` is malformed (None when it is fine)."""
    if not isinstance(properties, dict) or not properties:
        return "properties must be a non-empty dict {property: value}"
    for name, value in properties.items():
        if not isinstance(name, str) or not name.strip():
            return "properties: names must be non-empty strings"
        if value is None or isinstance(value, (dict, list)):
            return "properties: %r must be a number, a boolean or a name" % name
    return None


def _step_label(step: dict[str, Any]) -> str:
    return str(step.get(step["_source"]))


def _device_ref(result: Any) -> dict[str, Any] | None:
    """{name, path} of the device a load/insert/expose result reports."""
    if not isinstance(result, dict) or _is_error(result):
        return None
    if result.get("device") and isinstance(result.get("device"), str):  # plugin_racks.expose
        return {"name": result.get("plugin") or result.get("rack_name"), "path": result["device"],
                "rack": result.get("rack")}
    if result.get("path") and result.get("name"):  # devices.insert / devices.get
        return {"name": result["name"], "path": result["path"]}
    for key in ("inserted", "changed"):  # browser.load
        devices = [d for d in result.get(key) or [] if isinstance(d, dict) and d.get("path")]
        if devices:
            return {"name": devices[-1].get("name"), "path": devices[-1]["path"]}
    return None


def _direct_index(path: str) -> int | None:
    match = _DIRECT_DEVICE.match(path or "")
    if not match:
        return None
    return int(match.group(1) if match.group(1) is not None else match.group(2))


def register(mcp: Any, bridge: BridgeClient) -> None:
    """Register the chain tools on the MCP app."""

    def call(cmd: str, args: dict[str, Any], timeout: float | None = None) -> Any:
        return bridge_call(bridge, cmd, args, timeout)

    async def acall(cmd: str, args: dict[str, Any], timeout: float | None = None) -> Any:
        return await asyncio.to_thread(call, cmd, args, timeout)

    async def load_step(step: dict[str, Any], track: str) -> tuple[Any, str]:
        source = step["_source"]
        if source == "use":
            return await acall("devices.get", {"track": track, "device": step["use"],
                                               "detail": "minimal"}), "existing"
        if source == "device":
            result = await acall("devices.insert", {"name": str(step["device"]).strip(),
                                                    "track": track, "index": -1,
                                                    "select": False})
            if not _is_error(result) or result.get("type") not in ("not_found", "unsupported"):
                return result, "insert"
            # not a native device name (a preset, a Max device ...): try the browser
            fallback = await acall("browser.load", drop_none(
                query=str(step["device"]), category=step.get("category"), track=track),
                _LOAD_TIMEOUT)
            return (fallback if not _is_error(fallback) else result), "browser"
        if source == "plugin" and (step.get("expose") or step.get("patch")):
            args = {"parameters": step.get("expose") or ["sound_design"], "track": track,
                    "plugin": step["plugin"], "replace": False, "new_track": False,
                    **drop_none(plugin_format=step.get("plugin_format"), name=step.get("name"),
                                editor_open=False)}
            if step.get("patch"):
                from .serum import build_files  # local: serum imports nothing from here
                try:
                    built = await asyncio.to_thread(build_files, step["patch"])
                except PatchError as error:
                    return tool_error("patch: %s" % error, cmd="chain.apply"), "patch"
                args["preset_file"] = built["files"]["vstpreset"]
            deadline = _time.monotonic() + _EXPOSE_WAIT
            while True:
                result = await acall("plugin_racks.expose", args, _EXPOSE_TIMEOUT)
                if _is_error(result) or not isinstance(result, dict) \
                        or result.get("status") != "indexing" or _time.monotonic() >= deadline:
                    return result, "expose"
                await asyncio.sleep(1.0)
        if source == "plugin":
            result = await acall("browser.load", drop_none(
                query=step["plugin"], category="plugin", track=track,
                plugin_format=step.get("plugin_format")), _LOAD_TIMEOUT)
            ref = _device_ref(result)
            if ref:  # never leave a plug-in window popping up during a build
                await acall("plugins.set", {"device": ref["path"], "editor_open": False})
            return result, "browser"
        return await acall("browser.load", drop_none(
            query=step["query"], category=step.get("category"), track=track,
            plugin_format=step.get("plugin_format")), _LOAD_TIMEOUT), "browser"

    async def set_params(path: str, params: dict[str, Any],
                         normalized: bool) -> tuple[dict[str, str], list[dict[str, Any]]]:
        """Set all at once; on failure set one by one to name the culprits."""
        if not params:
            return {}, []
        result = await acall("devices.set_parameters", {"device": path, "values": params,
                                                        "normalized": normalized})
        if not _is_error(result):
            done = {p.get("name"): p.get("display") for p in result.get("parameters", [])}
            return done, []
        done: dict[str, str] = {}
        failed: list[dict[str, Any]] = []
        for name, value in params.items():
            one = await acall("devices.set_parameter", {"device": path, "parameter": name,
                                                        "value": value,
                                                        "normalized": normalized})
            if _is_error(one):
                failed.append({"parameter": name, "value": value, "error": _error_line(one)})
            else:
                done[one.get("name") or name] = one.get("display")
        return done, failed

    @mcp.tool()
    async def live_chain_apply(
        recipe: dict[str, Any] | list[Any],
        track: str | int | None = None,
        new_track: bool | str = False,
        track_name: str | None = None,
        dry_run: bool = False,
        stop_on_error: bool = False,
    ) -> Any:
        """Build a device chain on a track from a recipe in one call: load each device in
        order, set its parameters in Live's units, turn on side-chains, report what failed.

        Recipe = a list of steps, or {"name", "track_type"?: "midi"|"audio", "track_name"?,
        "devices": [steps]}. A step (a bare string = {"device": name}):
            - where it comes from — exactly one of:
              "device": built-in Live device ("EQ Eight", "Saturator", "Compressor", "Roar",
                "Wavetable" ...; a non-native name falls back to a browser search),
              "plugin": plug-in name ("ValhallaVintageVerb", "Pro-Q 4", "Serum 2") — with
                "expose": [parameter names] it is loaded in a DarkLive rack that exposes
                them (big VST3s: Serum 2, Pro-Q 4, Neutron 5, Ozone 12 and their modules,
                Trash, Glitch2, RC-20 Retro Color v2, ShaperBox 3); Serum 2 also takes
                "patch": a full sound (FX rack, mod matrix, LFO shapes, wavetables,
                Global/Voice Control, macros) in live_serum_patch's format, exposed with
                "expose" or the "sound_design" set,
              "query": any browser item (preset, rack: "Dub Delay", "Kit-Core 909") with an
                optional "category" ("audio_effect", "instrument", "drum_kit", "sound" ...),
              "use": a device already on the track (name or index) — only configure it;
            - "properties": {property: value} — class-specific settings that are not
              parameters, as in live_device_properties(values=...), set BEFORE "params":
              Wavetable "oscillator_1_wavetable_category": "Basics",
              "oscillator_1_wavetable_index": "Saw", "unison_mode": "classic",
              "unison_voice_count": 4, "mono_poly": "mono"; Drift "voice_mode_index";
              Simpler "playback_mode"; Hybrid Reverb "ir_category_index" (category before
              the item that depends on it; all validated by Live before anything is written);
            - "params": {parameter: value} — values as in live_device_set_parameters:
              display text "-6 dB", "800 Hz", "30 %", "25L", item names "Low Pass", numbers;
            - "normalized": true = numbers are 0..1 (Valhalla plug-ins);
            - "sidechain": source track (Compressor only) + "sidechain_channel" ("Post FX", a drum pad
              "pad:Bass Drum", or "kick");
            - "name": rename the device; "active": false = load it switched off;
            - "plugin_format": "vst3"/"vst2"/"au"; "optional": true = a failure is a note,
              not a problem; "note": free text (ignored).

        Args:
            recipe: The recipe (see above).
            track: Target track (index, name, path); omitted = selected track.
            new_track: true / "midi" / "audio" = create the track first (true: the recipe's
                track_type, else MIDI when the first step is an instrument-ish source, else
                audio — pass the type to be sure).
            track_name: Name for the new track (default: recipe track_name / name).
            dry_run: Only validate the recipe and show the plan; Live is not touched.
            stop_on_error: Stop at the first failed step (default: carry on and report).

        Returns:
            {track, recipe?, ok, steps: [{step, source, via, device: {name, path},
             properties?: {property: value}, properties_error?, set: {parameter: display}, failed?: [{parameter, value, error}], sidechain?, error?}],
             problems: [one line each], created_track?}

        Gotchas:
            Devices are appended at the end of the chain in recipe order (Live keeps MIDI
            effects → instrument → audio effects). Side-chain works only on Compressor
            (Live API). A plug-in loaded with "expose" starts from its default sound.
            ShaperBox 3 values are 0..1 only (set "normalized": true); plug-in names and
            units: docs/PLUGINS.md.
            Each device operation is its own undo step.
        """
        cmd = "chain.apply"
        plan, problems = normalize_recipe(recipe)
        steps = plan["steps"]
        if isinstance(new_track, str):
            new_track = new_track.strip().lower()
            if new_track not in ("midi", "audio"):
                return tool_error("new_track must be true, 'midi' or 'audio'", cmd=cmd)
        if new_track and track is not None:
            return tool_error("pass either track or new_track, not both", cmd=cmd)
        if track_name is not None and not new_track:
            return tool_error("track_name only applies with new_track", cmd=cmd)
        if not steps or (problems and not dry_run):
            return tool_error("; ".join(problems) or "recipe has no devices", cmd=cmd)
        if dry_run:
            return {"dry_run": True, "ok": not problems, "recipe": plan.get("name"),
                    "steps": [prune({"step": s["_number"], "source": s["_source"],
                                     "item": _step_label(s),
                                     "expose": len(s["expose"]) if s.get("expose") else None,
                                     "patch": s["patch"].get("name", True)
                                     if s.get("patch") else None,
                                     "properties": len(s.get("properties") or {}) or None,
                                     "params": len(s.get("params") or {}) or None,
                                     "sidechain": s.get("sidechain")}) for s in steps],
                    "problems": problems}

        report: dict[str, Any] = {"recipe": plan.get("name")}
        if new_track:
            kind = new_track if isinstance(new_track, str) else plan.get("track_type") or (
                "midi" if _looks_like_instrument(steps[0]) else "audio")
            created = await acall("tracks.create", drop_none(
                type=kind, name=track_name or plan.get("track_name") or plan.get("name"),
                index=-1))
            if _is_error(created):
                return created
            track_ref = created.get("path")
            report["created_track"] = {"name": created.get("name"), "path": track_ref,
                                       "type": kind}
        else:
            info = await acall("tracks.get", {"track": "selected" if track is None else track,
                                              "detail": "minimal"})
            if _is_error(info):
                return info
            track_ref = info.get("path")
        report["track"] = track_ref

        results = []
        lines: list[str] = []
        for step in steps:
            entry: dict[str, Any] = {"step": step["_number"], "source": step["_source"],
                                     "item": _step_label(step)}
            optional = bool(step.get("optional"))
            loaded, via = await load_step(step, track_ref)
            entry["via"] = via
            ref = _device_ref(loaded)
            if ref is None:
                entry["error"] = _error_line(loaded) if _is_error(loaded) else \
                    "nothing was loaded (Live may still be loading it)"
                results.append(entry)
                line = "step %d (%s): %s" % (step["_number"], entry["item"], entry["error"])
                (report.setdefault("notes", []) if optional else lines).append(line)
                if stop_on_error and not optional:
                    break
                continue
            entry["device"] = {k: v for k, v in ref.items() if v is not None}
            path = ref["path"]
            if step.get("properties"):
                changed = await acall("devices.set_properties",
                                      {"device": path, "values": step["properties"]})
                if _is_error(changed):
                    entry["properties_error"] = _error_line(changed)
                    lines.append("step %d (%s): properties: %s" % (
                        step["_number"], entry["item"], _error_line(changed)))
                else:
                    entry["properties"] = {c.get("name"): c.get("value_name", c.get("value"))
                                           for c in changed.get("changed") or []}
            done, failed = await set_params(path, step.get("params") or {},
                                            bool(step.get("normalized")))
            if done:
                entry["set"] = done
            if failed:
                entry["failed"] = failed
                for f in failed:
                    lines.append("step %d (%s): %s = %r: %s" % (
                        step["_number"], entry["item"], f["parameter"], f["value"], f["error"]))
            state = drop_none(name=step.get("name") if step["_source"] != "plugin"
                              or not (step.get("expose") or step.get("patch")) else None,
                              active=step.get("active"))
            if state:
                changed = await acall("devices.set_state", {"device": path, **state})
                if _is_error(changed):
                    lines.append("step %d (%s): state: %s" % (step["_number"], entry["item"],
                                                              _error_line(changed)))
            if step.get("sidechain") is not None:
                index = _direct_index(path)
                routed = await acall("routing.route", drop_none(
                    source=step["sidechain"], destination=track_ref, method="sidechain",
                    channel=step.get("sidechain_channel"),
                    device=index if index is not None else None))
                if _is_error(routed):
                    entry["sidechain"] = {"error": _error_line(routed)}
                    lines.append("step %d (%s): side-chain from %r: %s" % (
                        step["_number"], entry["item"], step["sidechain"], _error_line(routed)))
                else:
                    entry["sidechain"] = {"source": step["sidechain"],
                                          "enabled": routed.get("sidechain_enabled", True)}
            results.append(entry)
            if stop_on_error and (failed or entry.get("properties_error")
                                  or entry.get("sidechain", {}).get("error")):
                break
        report = prune(report)
        report["steps"] = results
        report["problems"] = lines
        report["ok"] = not lines
        return report


_INSTRUMENT_HINTS = ("wavetable", "drift", "meld", "operator", "analog", "simpler", "sampler",
                     "serum", "drum rack", "kit", "tension", "collision", "electric", "bass",
                     "lead", "pad", "keys", "piano", "synth", "td-3")


def _looks_like_instrument(step: dict[str, Any]) -> bool:
    if step.get("category") in ("instrument", "sound", "drum_kit"):
        return True
    if step.get("category"):
        return False
    text = str(step.get(step["_source"], "")).lower()
    return any(hint in text for hint in _INSTRUMENT_HINTS) and "fx" not in text


def prune(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v not in (None, [], {})}
