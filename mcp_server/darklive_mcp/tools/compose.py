"""Composition tools: generators, neo-Riemannian harmony, theory help, motifs, MIDI files and a
"does this instrument make sound" check.

The musical logic lives in ``darklive_mcp/compose``; here it
reads notes from Live clips through the bridge and, when a target clip is given, writes the
result back with ``notes.add`` / ``notes.replace``. Without a target the notes come back as
``[[pitch, start, duration, velocity], ...]`` for live_clip_add_notes.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any

from . import bridge_call, drop_none, tool_error
from .. import midifile
from ..client import BridgeClient
from ..compose import generative, harmony, motif_engine, theory_engine, theory_tools
from ..config import config_dir
from .clips import address_args, clip_address
from .samples import _local_file

Ref = str | int
Pitch = str | int

_NOTE_PAGE = 2000
_MAX_NOTES = 8000
_MAX_MOTIF_CLIPS = 16
_TRANSFORMS = ("inversion", "retrograde", "augmentation", "diminution", "fragmentation",
               "register_shift_up", "register_shift_down")
_SAFE_NAME = re.compile(r"[^A-Za-z0-9 _.()\-]+")


def _is_error(value: Any) -> bool:
    return isinstance(value, dict) and "error" in value and "type" in value


def _lp_error(result: Any, cmd: str) -> dict[str, Any] | None:
    """compose functions answer ``{"error", "code"}``: turn that into a tool error."""
    if isinstance(result, dict) and "error" in result and "type" not in result:
        kind = "invalid_state" if result.get("code") == "STATE_ERROR" else "bad_args"
        return tool_error(str(result["error"]), type=kind, cmd=cmd)
    return None


def _compact(notes: list[dict[str, Any]]) -> list[list[Any]]:
    return [[n["pitch"], round(float(n["start_time"]), 4), round(float(n["duration"]), 4),
             int(n.get("velocity", 100))] for n in notes]


def _shift(notes: list[dict[str, Any]], at: float) -> list[dict[str, Any]]:
    if not at:
        return notes
    return [dict(n, start_time=float(n["start_time"]) + at) for n in notes]


def _has_target(track: Any, slot: Any, clip: Any) -> bool:
    return track is not None or clip is not None


def register(mcp: Any, bridge: BridgeClient) -> None:
    """Register the composition tools on the MCP app."""

    def read_notes(track: Any, slot: Any, clip: Any, cmd: str) -> Any:
        """Unmuted notes of one clip as compose note dicts, or an error dict."""
        error = clip_address(track, slot, clip, cmd)
        if error:
            return error
        rows: list[Any] = []
        offset: Any = 0
        while True:
            page = bridge_call(bridge, "notes.get",
                               dict(address_args(track, slot, clip), offset=offset,
                                    limit=_NOTE_PAGE))
            if _is_error(page) or not isinstance(page, dict):
                return page
            rows.extend(page.get("notes") or [])
            offset = page.get("next_offset")
            if not offset or len(rows) >= _MAX_NOTES:
                break
        notes = [{"pitch": int(r[0]), "start_time": float(r[1]), "duration": float(r[2]),
                  "velocity": int(r[3]), "mute": bool(r[4]) if len(r) > 4 else False}
                 for r in rows]
        notes = [n for n in notes if not n["mute"]]
        if not notes:
            return tool_error("the clip has no (unmuted) notes", type="invalid_state", cmd=cmd)
        return notes

    def write_notes(notes: list[dict[str, Any]], track: Any, slot: Any, clip: Any,
                    at: float, replace: bool, cmd: str) -> Any:
        """Write ``notes`` to the target clip (created when the slot is empty)."""
        if not notes:
            return tool_error("nothing to write: the result has no notes", cmd=cmd)
        if clip is None and track is None:
            return tool_error("pass track (+ slot) or clip to write the result", cmd=cmd)
        specs = [{"pitch": n["pitch"], "start": round(float(n["start_time"]) + at, 6),
                  "duration": max(0.01, round(float(n["duration"]), 6)),
                  "velocity": max(1, min(127, int(n.get("velocity", 100))))} for n in notes]
        args = dict(address_args(track, slot, clip), notes=specs, create=True, extend=True)
        if replace:
            return bridge_call(bridge, "notes.replace", args)
        return bridge_call(bridge, "notes.add", args)

    def finish(result: dict[str, Any], notes: list[dict[str, Any]], track: Any, slot: Any,
               clip: Any, at: float, replace: bool, cmd: str) -> Any:
        """Write when a target is given, else return the notes compactly."""
        if _has_target(track, slot, clip):
            written = write_notes(notes, track, slot, clip, at, replace, cmd)
            if _is_error(written):
                return written
            result["written"] = {k: written.get(k) for k in
                                 ("clip", "name", "length", "added", "created", "extended_to",
                                  "merged") if written.get(k) is not None}
        else:
            result["notes"] = _compact(_shift(notes, at))
        return result

    # ------------------------------------------------------------------ generators

    @mcp.tool()
    def live_compose_euclid(
        pulses: int | None = None,
        steps: int = 16,
        rotation: int = 0,
        pitch: Pitch = 36,
        velocity: int = 100,
        step_duration: float = 0.25,
        layers: list[dict[str, Any]] | None = None,
        repeat: int = 1,
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Euclidean rhythm (Bjorklund): spread `pulses` hits as evenly as possible over
        `steps` — or several stacked layers for polyrhythmic drums/percussion.

        Args:
            pulses, steps (1..64), rotation, pitch, velocity, step_duration (beats; 0.25 =
                16ths): one rhythm; rotation shifts it left by that many steps. pitch:
                number or name ("C1", "kick" on a Drum Rack).
            layers: instead, a list of {pulses, steps, pitch, rotation?, velocity?,
                step_duration?} — e.g. kick 4/16, snare 2/16 rotated 4, hat 7/16.
            repeat: tile the pattern this many times (1..64).
            track + slot / clip: write into this clip (created in an empty slot); omitted =
                return the notes. at: start offset in beats. replace: clear the clip's notes
                in the written range first (notes.replace) instead of adding.

        Returns: {pattern(s): [1,0,0,1,...], name? ("tresillo"...), length, notes | written}

        Gotchas: known rhythms (tresillo 3/8, cinquillo 5/8 ...) are named. Hits are one
        step long; shorten them afterwards with live_clip_modify_notes if needed.
        """
        cmd = "compose.euclid"
        if not 1 <= repeat <= 64:
            return tool_error("repeat must be 1..64", cmd=cmd)
        specs = layers if layers else [{"pulses": pulses, "steps": steps, "rotation": rotation,
                                        "pitch": pitch, "velocity": velocity,
                                        "step_duration": step_duration}]
        if not layers and pulses is None:
            return tool_error("pass pulses (and steps) or layers", cmd=cmd)
        notes: list[dict[str, Any]] = []
        info = []
        length = 0.0
        for index, spec in enumerate(specs):
            if not isinstance(spec, dict) or "pulses" not in spec:
                return tool_error(f"layer {index}: needs pulses, steps, pitch", cmd=cmd)
            try:
                p, s = int(spec["pulses"]), int(spec.get("steps", 16))
                rot = int(spec.get("rotation", 0))
                dur = float(spec.get("step_duration", 0.25))
                vel = int(spec.get("velocity", 100))
            except (TypeError, ValueError) as exc:
                return tool_error(f"layer {index}: {exc}", cmd=cmd)
            if not 1 <= s <= 64 or not 0 <= p <= s or dur <= 0 or not 1 <= vel <= 127:
                return tool_error(f"layer {index}: need 1 <= steps <= 64, 0 <= pulses <= steps, "
                                  "step_duration > 0, velocity 1..127", cmd=cmd)
            pattern = generative.gen.bjorklund(p, s)
            if rot:
                pattern = generative.gen.rotate_pattern(pattern, rot)
            span = s * dur
            for r in range(repeat):
                notes.extend({"pitch": spec.get("pitch", 36), "start_time": r * span + i * dur,
                              "duration": dur, "velocity": vel}
                             for i, hit in enumerate(pattern) if hit)
            length = max(length, span * repeat)
            info.append(drop_none(pattern="".join("x" if h else "." for h in pattern),
                                  name=generative.gen.identify_rhythm(p, s)))
        notes.sort(key=lambda n: n["start_time"])
        result: dict[str, Any] = {"layers": info, "length": round(length, 4)}
        return finish(result, notes, track, slot, clip, at, replace, cmd)

    @mcp.tool()
    def live_compose_process(
        technique: str,
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        notes: list[list[Any]] | None = None,
        triad: str | None = None,
        position: str = "nearest",
        voices: int = 2,
        shift_amount: float = 0.125,
        total_length: float = 16.0,
        direction: str = "forward",
        repetitions_per_stage: int = 2,
        velocity: int = 80,
        target_track: Ref | None = None,
        target_slot: Ref | None = None,
        target_clip: str | None = None,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Process a melody with a minimalist technique.

        technique:
            "tintinnabuli" (Arvo Pärt): a second voice on the nearest/above/below tone of
                `triad` ("A minor") for every melody note — eerie, bell-like pads.
            "phase_shift" (Steve Reich): `voices` copies of the pattern, each drifting by
                `shift_amount` beats per repetition, over `total_length` beats.
            "additive" (Philip Glass): build the phrase note by note ("forward"), take it
                apart ("backward") or "both"; `repetitions_per_stage` each.

        Args:
            track + slot / clip: the source MIDI clip — or `notes` as [[pitch, start,
                duration, velocity?], ...].
            target_track + target_slot / target_clip: write the result there (created if
                empty); omitted = return the notes. at, replace: as live_compose_euclid.

        Returns: {technique, ..., notes | written}
        """
        cmd = "compose.process"
        if notes:
            try:
                melody = [{"pitch": int(n[0]), "start_time": float(n[1]),
                           "duration": float(n[2]),
                           "velocity": int(n[3]) if len(n) > 3 else 100} for n in notes]
            except (TypeError, ValueError, IndexError):
                return tool_error("notes must be [[pitch, start, duration, velocity?], ...] with "
                                  "numeric pitches", cmd=cmd)
        else:
            melody = read_notes(track, slot, clip, cmd)
            if _is_error(melody):
                return melody
        melody.sort(key=lambda n: (n["start_time"], n["pitch"]))
        try:
            if technique == "tintinnabuli":
                if not triad:
                    return tool_error('tintinnabuli needs triad, e.g. "A minor"', cmd=cmd)
                out = generative.generate_tintinnabuli(melody, triad, position, velocity)
            elif technique == "phase_shift":
                out = generative.generate_phase_shift(melody, voices, shift_amount,
                                                      total_length)
            elif technique == "additive":
                out = generative.generate_additive_process(melody, direction,
                                                           repetitions_per_stage)
            else:
                return tool_error("technique must be tintinnabuli, phase_shift or additive",
                                  cmd=cmd)
        except (ValueError, KeyError, TypeError) as exc:
            return tool_error(str(exc), cmd=cmd)
        error = _lp_error(out, cmd)
        if error:
            return error
        result_notes = out.pop("notes")
        out["technique"] = technique
        return finish(out, result_notes, target_track, target_slot, target_clip, at, replace,
                      cmd)

    # ------------------------------------------------------------------ harmony

    @mcp.tool()
    def live_harmony_explore(
        action: str,
        chord: str | None = None,
        to_chord: str | None = None,
        chords: list[str] | None = None,
        depth: int = 1,
        max_steps: int = 4,
    ) -> Any:
        """Neo-Riemannian harmony (triads on the Tonnetz) — the dark, cinematic chord moves.

        action:
            "neighbors": P (parallel: C → Cm), L (leading-tone: C → Em), R (relative: C → Am)
                of `chord`; depth 2..3 adds compound moves (PL, PRL ...).
            "path": shortest P/L/R path from `chord` to `to_chord` (max_steps 1..6) with
                smooth voice leading for each step.
            "classify": name the pattern of a progression `chords` (hexatonic PL cycle,
                octatonic PR cycle, diatonic LR ...).
            "mediants": chromatic mediants of `chord` (a third away, 0-1 common tones).

        Chords: "C", "C major", "Am", "F# minor", "Bb". Pitch names in the answer use
        C4 = MIDI 60 (Live calls that note C3).

        Returns: the analysis dict for the action.
        """
        cmd = "compose.harmony"
        try:
            if action == "neighbors":
                out = harmony.navigate_tonnetz(chord or "", depth)
            elif action == "path":
                out = harmony.find_voice_leading_path(chord or "", to_chord or "", max_steps)
            elif action == "classify":
                out = harmony.classify_progression(chords or [])
            elif action == "mediants":
                out = harmony.suggest_chromatic_mediants(chord or "")
            else:
                return tool_error("action must be neighbors, path, classify or mediants",
                                  cmd=cmd)
        except (ValueError, KeyError, TypeError) as exc:
            return tool_error(str(exc), cmd=cmd)
        return _lp_error(out, cmd) or out

    # ------------------------------------------------------------------ theory

    @mcp.tool()
    def live_theory_next_chord(
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        key: str | None = None,
        style: str = "common_practice",
    ) -> Any:
        """Suggest chords that can follow the last chord of a MIDI clip.

        Args:
            track + slot / clip: the chord clip.
            key: "A minor", "D phrygian" ...; omitted = detected from the notes.
            style: "common_practice", "modal" (bVII, bIII — darkwave/post-punk), "pop", "jazz".

        Returns: {key, last_chord (Roman numeral), style, suggestions: [{figure,
        chord_name, pitches, midi_pitches, quality}]} — midi_pitches go straight into
        live_clip_add_notes; pitch names use C4 = 60.
        """
        cmd = "theory.next_chord"
        notes = read_notes(track, slot, clip, cmd)
        if _is_error(notes):
            return notes
        out = theory_tools.suggest_next_chord(notes, key=key, style=style)
        return _lp_error(out, cmd) or out

    @mcp.tool()
    def live_theory_check(
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        key: str | None = None,
        strict: bool = False,
    ) -> Any:
        """Identify the scale/mode of a MIDI clip and list theory issues.

        Scale: ranked matches among major, minor, dorian, phrygian, lydian, mixolydian,
        locrian and phrygian dominant, with confidence. Issues: out-of-key notes, parallel
        fifths/octaves and voice crossing between chords; `strict` adds hidden fifths,
        unresolved dominants and leaps over a fifth.

        Args:
            track + slot / clip: the clip. key: check against this key instead of the
                detected one.

        Returns: {scale: {top_match, alternatives, pitch_class_weights}, issues: {key,
        issue_count, errors, warnings, issues: [{type, severity, beat, detail}]}}

        Gotchas: dark genres break these rules on purpose (parallel fifths are a power-chord
        sound); treat issues as information, not errors.
        """
        cmd = "theory.check"
        notes = read_notes(track, slot, clip, cmd)
        if _is_error(notes):
            return notes
        scale = theory_tools.identify_scale(notes)
        issues = theory_tools.detect_theory_issues(notes, key=key, strict=strict)
        return _lp_error(scale, cmd) or _lp_error(issues, cmd) or {"scale": scale,
                                                                   "issues": issues}

    @mcp.tool()
    def live_theory_harmonize(
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        key: str | None = None,
        voices: int = 4,
        parts: list[str] | None = None,
        target_track: Ref | None = None,
        target_slot: Ref | None = None,
        target_clip: str | None = None,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Harmonize a melody: chords under every melody note (hymn style, melody on top).

        Args:
            track + slot / clip: the melody clip.
            key: omitted = detected. voices: 4 (bass + tenor + alto) or 2 (bass only).
            parts: which voices to write, default all new ones: ["bass", "tenor", "alto"].
                Use ["bass"] to write a bass line to a bass track.
            target_track + target_slot / target_clip: write the chosen parts there (one clip);
                omitted = return them. at, replace: as live_compose_euclid.

        Returns: {key, voices, chords?, parts: {bass: [[pitch, start, dur, vel]], ...} |
        written}
        """
        cmd = "theory.harmonize"
        if voices not in (2, 4):
            return tool_error("voices must be 2 or 4", cmd=cmd)
        notes = read_notes(track, slot, clip, cmd)
        if _is_error(notes):
            return notes
        out = theory_tools.harmonize_melody(notes, key=key, voices=voices)
        error = _lp_error(out, cmd)
        if error:
            return error
        available = [p for p in ("bass", "tenor", "alto") if p in out]
        chosen = parts or available
        unknown = [p for p in chosen if p not in available]
        if unknown:
            return tool_error(f"unknown parts {unknown}; available: {available}", cmd=cmd)
        result: dict[str, Any] = {"key": out.get("key"), "voices": voices}
        if "chord_sequence" in out:
            result["chords"] = out["chord_sequence"][:64]
        merged = [n for p in chosen for n in out[p]]
        if _has_target(target_track, target_slot, target_clip):
            return finish(result, merged, target_track, target_slot, target_clip, at, replace,
                          cmd)
        result["parts"] = {p: _compact(_shift(out[p], at)) for p in chosen}
        return result

    @mcp.tool()
    def live_theory_countermelody(
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        key: str | None = None,
        species: int = 1,
        range_low: Pitch = 48,
        range_high: Pitch = 72,
        seed: int = 0,
        target_track: Ref | None = None,
        target_slot: Ref | None = None,
        target_clip: str | None = None,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Write a countermelody to a melody with species-counterpoint rules (contrary motion,
        consonances on strong beats, no parallel fifths/octaves).

        Args:
            track + slot / clip: the melody clip. key: omitted = detected.
            species: 1 (note against note) or 2 (two notes per melody note).
            range_low, range_high: MIDI pitch range of the new voice (numbers).
            seed: change it for a different line.
            target_track + target_slot / target_clip: write there; omitted = return notes.

        Returns: {key, species, range, seed, notes | written}
        """
        cmd = "theory.countermelody"
        if species not in (1, 2):
            return tool_error("species must be 1 or 2", cmd=cmd)
        try:
            low, high = int(range_low), int(range_high)
        except (TypeError, ValueError):
            return tool_error("range_low and range_high must be MIDI numbers", cmd=cmd)
        notes = read_notes(track, slot, clip, cmd)
        if _is_error(notes):
            return notes
        out = theory_tools.generate_countermelody(notes, key=key, species=species,
                                                  range_low=low, range_high=high, seed=seed)
        error = _lp_error(out, cmd)
        if error:
            return error
        counter = out.pop("counter_notes", None) or out.pop("notes", [])
        out.pop("counter_note_count", None)
        return finish(out, counter, target_track, target_slot, target_clip, at, replace, cmd)

    # ------------------------------------------------------------------ motifs

    @mcp.tool()
    def live_motif_find(clips: list[Any], limit: int = 20, summary_only: bool = False) -> Any:
        """Find recurring melodic interval patterns (motifs) across MIDI clips, ranked by
        salience, with where they occur, fatigue risk and development ideas.

        Args:
            clips: up to 16 clips — paths/names ("Lead A") or {"track": .., "slot": ..}.
            limit: motifs to return (1..200). summary_only: id, kind, salience, fatigue
                and count only.

        Returns: {motifs: [{motif_id, kind, intervals, salience, fatigue_risk,
        occurrences: [{track (= index in `clips`), ...}], ...}], total, clips}
        """
        cmd = "motif.find"
        if not clips or len(clips) > _MAX_MOTIF_CLIPS:
            return tool_error(f"clips must list 1..{_MAX_MOTIF_CLIPS} clips", cmd=cmd)
        if not 1 <= limit <= 200:
            return tool_error("limit must be 1..200", cmd=cmd)
        by_clip: dict[int, list[dict[str, Any]]] = {}
        for index, ref in enumerate(clips):
            if isinstance(ref, dict):
                notes = read_notes(ref.get("track"), ref.get("slot"), ref.get("clip"), cmd)
            else:
                notes = read_notes(None, None, str(ref), cmd)
            if _is_error(notes):
                return dict(notes, clip_index=index)
            by_clip[index] = notes
        motifs = motif_engine.detect_motifs(by_clip)
        page = motifs[:limit]
        if summary_only:
            rows = [{"motif_id": m.motif_id, "kind": m.kind, "intervals": m.intervals,
                     "salience": m.salience, "fatigue_risk": m.fatigue_risk,
                     "occurrence_count": len(m.occurrences)} for m in page]
        else:
            rows = [m.to_dict() for m in page]
        return {"motifs": rows, "total": len(motifs), "clips": len(clips)}

    @mcp.tool()
    def live_motif_transform(
        transformation: str,
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        intervals: list[int] | None = None,
        reference_pitch: int = 60,
        target_track: Ref | None = None,
        target_slot: Ref | None = None,
        target_clip: str | None = None,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Transform a phrase: inversion, retrograde, augmentation (x2 longer), diminution
        (x2 shorter), fragmentation (first half), register_shift_up / _down (an octave).

        Args:
            track + slot / clip: the source phrase (its rhythm is kept) — or `intervals`
                (semitone steps from live_motif_find) starting at `reference_pitch`.
            target_track + target_slot / target_clip: write there; omitted = return notes.

        Returns: {transformation, notes | written}
        """
        cmd = "motif.transform"
        if transformation not in _TRANSFORMS:
            return tool_error(f"transformation must be one of {', '.join(_TRANSFORMS)}",
                              cmd=cmd)
        if intervals is not None:
            unit = motif_engine.MotifUnit(motif_id="input", kind="melodic",
                                          intervals=[int(i) for i in intervals], rhythm=[],
                                          representative_pitches=[reference_pitch])
            notes = motif_engine.transform_motif(unit, transformation, reference_pitch)
        else:
            source = read_notes(track, slot, clip, cmd)
            if _is_error(source):
                return source
            notes = transform_phrase(source, transformation)
        return finish({"transformation": transformation}, notes, target_track, target_slot,
                      target_clip, at, replace, cmd)

    # ------------------------------------------------------------------ MIDI files

    @mcp.tool()
    def live_midi_inspect(file_path: str) -> Any:
        """Read a .mid file on this machine: tempo, time signature and per track the name,
        note count, pitch range, length and detected key.

        Returns: {path, format, tempo, time_signature, tracks: [{index, name, notes, range,
        length, key?}]}
        """
        cmd = "midi.inspect"
        data = read_midi(file_path, cmd)
        if _is_error(data):
            return data
        path, parsed = data
        tracks = []
        for t in parsed["tracks"]:
            row: dict[str, Any] = {"index": t["index"], "name": t["name"],
                                   "notes": len(t["notes"])}
            if t["notes"]:
                pitches = [n["pitch"] for n in t["notes"]]
                row["range"] = [min(pitches), max(pitches)]
                row["length"] = round(max(n["start_time"] + n["duration"]
                                          for n in t["notes"]), 3)
                if len(t["notes"]) >= 4:
                    key = theory_engine.detect_key(t["notes"])
                    row["key"] = f"{key['tonic_name']} {key['mode'].replace('_', ' ')}"
            tracks.append(row)
        return {"path": path, "format": parsed["format"], "tempo": parsed["tempo"],
                "time_signature": parsed["time_signature"], "tracks": tracks}

    @mcp.tool()
    def live_midi_import(
        file_path: str,
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        file_track: Ref | None = None,
        transpose: int = 0,
        at: float = 0.0,
        replace: bool = False,
    ) -> Any:
        """Load the notes of a .mid file on this machine into a MIDI clip.

        Args:
            file_path: the .mid file (absolute path or file:// URL).
            track + slot / clip: target clip; an empty slot gets a new clip, track alone
                uses its first empty slot.
            file_track: only this track of the file (index or name); default all merged.
            transpose: semitones. at: start offset (beats). replace: overwrite the clip's
                notes in that range.

        Returns: {path, tempo (of the file — not applied to Live), imported, written}
        """
        cmd = "midi.import"
        if track is None and clip is None:
            return tool_error("pass track (+ slot) or clip for the target", cmd=cmd)
        data = read_midi(file_path, cmd)
        if _is_error(data):
            return data
        path, parsed = data
        chosen = parsed["tracks"]
        if file_track is not None:
            chosen = [t for t in chosen if t["index"] == file_track
                      or (isinstance(file_track, str) and t["name"].lower()
                          == file_track.strip().lower())]
            if not chosen:
                names = [t["name"] or str(t["index"]) for t in parsed["tracks"]]
                return tool_error(f"no file track {file_track!r}; tracks: {names}",
                                  type="not_found", cmd=cmd)
        notes = [dict(n, pitch=max(0, min(127, n["pitch"] + transpose)))
                 for t in chosen for n in t["notes"]]
        if not notes:
            return tool_error("the file (track) has no notes", type="invalid_state", cmd=cmd)
        result = {"path": path, "tempo": parsed["tempo"], "imported": len(notes)}
        return finish(result, notes, track, slot, clip, at, replace, cmd)

    @mcp.tool()
    def live_midi_export(
        track: Ref | None = None,
        slot: Ref | None = None,
        clip: str | None = None,
        file_path: str | None = None,
        overwrite: bool = False,
    ) -> Any:
        """Save a MIDI clip's notes as a .mid file (song tempo and time signature included).

        Args:
            track + slot / clip: the clip.
            file_path: where to write; omitted = ~/.darklive/midi/<clip name>.mid.
            overwrite: replace an existing file.

        Returns: {path, notes, tempo, length}
        """
        cmd = "midi.export"
        notes = read_notes(track, slot, clip, cmd)
        if _is_error(notes):
            return notes
        info = bridge_call(bridge, "clips.get",
                           dict(address_args(track, slot, clip), detail="minimal"))
        name = str(info.get("name") or "clip") if isinstance(info, dict) else "clip"
        transport = bridge_call(bridge, "transport.get", {})
        tempo, signature = 120.0, (4, 4)
        if isinstance(transport, dict) and not _is_error(transport):
            tempo = float(transport.get("tempo") or 120.0)
            match = re.match(r"(\d+)/(\d+)", str(transport.get("signature") or ""))
            if match:
                signature = (int(match.group(1)), int(match.group(2)))
        if file_path:
            target = Path(os.path.expandvars(os.path.expanduser(file_path.strip().strip("\"'"))))
        else:
            safe = _SAFE_NAME.sub("_", name).strip() or "clip"
            target = config_dir() / "midi" / f"{safe}.mid"
        if target.suffix.lower() not in (".mid", ".midi"):
            target = target.with_suffix(".mid")
        if target.exists() and not overwrite:
            return tool_error(f"{target} exists — pass overwrite=true or another file_path",
                              type="invalid_state", cmd=cmd)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(midifile.write([{"name": name, "notes": notes}], tempo,
                                              signature))
        except OSError as exc:
            return tool_error(f"cannot write {target}: {exc}", type="invalid_state", cmd=cmd)
        return {"path": str(target), "notes": len(notes), "tempo": tempo,
                "length": round(max(n["start_time"] + n["duration"] for n in notes), 3)}

    def read_midi(file_path: str, cmd: str) -> Any:
        local = _local_file(file_path or "")
        if not local:
            return tool_error(f"no such file on this machine: {file_path!r}", type="not_found",
                              cmd=cmd)
        try:
            with open(local, "rb") as handle:
                return local, midifile.read(handle.read())
        except (OSError, midifile.MidiFileError, IndexError) as exc:
            return tool_error(f"cannot read {local} as MIDI: {exc}", cmd=cmd)

    # ------------------------------------------------------------------ sound check

    @mcp.tool()
    def live_device_check_sound(
        track: Ref,
        pitch: Pitch = 60,
        velocity: int = 100,
        seconds: float = 0.8,
        threshold: float = 0.02,
    ) -> Any:
        """Check that a MIDI track's instrument really makes sound: play one test note from a
        temporary clip and read the track meter.

        Works for VST/AU (Serum 2 ...) that load fine but stay silent (no preset, wrong
        output, a muted chain). Use it after loading an instrument or a preset.

        Args:
            track: the MIDI track (index, name or path).
            pitch: note number or name ("C3" = 60, a Drum Rack pad name). velocity 1..127.
            seconds: how long to hold and listen (0.3..4).
            threshold: meter level (0..1, Live's meter scale) that counts as sound.

        Returns: {track, alive, peak, threshold, samples, hint?}

        Gotchas: creates a temporary scene at the end of the Session, fires the clip there
        and deletes the scene again; transport and Arrangement playback are restored as they
        were (Back to Arrangement is pressed when every track followed it before). Muted tracks, a
        silent attack (slow pads: raise `seconds`) or a send-only output read as silent.
        """
        cmd = "device.check_sound"
        if not 1 <= velocity <= 127 or not 0.3 <= seconds <= 4 or not 0 < threshold < 1:
            return tool_error("velocity 1..127, seconds 0.3..4, threshold 0..1", cmd=cmd)
        transport = bridge_call(bridge, "transport.get", {})
        if _is_error(transport):
            return transport
        was_playing = bool(transport.get("is_playing"))
        followed = bridge_call(bridge, "lom.get", {"path": "song", "prop": "back_to_arranger"})
        tempo = float(transport.get("tempo") or 120.0)
        scene = bridge_call(bridge, "scenes.create", {"index": -1, "name": "_DarkLive check"})
        if _is_error(scene):
            return scene
        index = scene.get("index")
        peak = 0.0
        samples = 0
        try:
            beats = max(0.25, seconds * tempo / 60.0)
            added = bridge_call(bridge, "notes.add", {
                "track": track, "slot": index, "create": True,
                "notes": [{"pitch": pitch, "start": 0, "duration": beats,
                           "velocity": velocity}]})
            if _is_error(added):
                return added
            fired = bridge_call(bridge, "clips.fire", {"track": track, "slot": index,
                                                       "launch_quantization": "none"})
            if _is_error(fired):
                return fired
            started = time.perf_counter()
            while time.perf_counter() - started < seconds + 0.2:
                snap = bridge_call(bridge, "mixer.meters", {"track": track,
                                                            "include_cpu": False})
                if isinstance(snap, dict) and not _is_error(snap):
                    for row in snap.get("tracks") or []:
                        values = [row.get(k) for k in ("level", "left", "right", "peak")]
                        peak = max([peak] + [float(v) for v in values
                                             if isinstance(v, (int, float))])
                    samples += 1
                time.sleep(0.05)
        finally:
            bridge_call(bridge, "clips.stop", {"track": track, "slot": index,
                                               "quantized": False})
            bridge_call(bridge, "scenes.delete", {"scene": index})
            if not was_playing:
                bridge_call(bridge, "transport.stop", {})
            if followed is False:  # every track followed the Arrangement before: restore that
                bridge_call(bridge, "lom.set", {"path": "song", "prop": "back_to_arranger",
                                                "value": False})
        result: dict[str, Any] = {"track": track, "alive": peak >= threshold,
                                  "peak": round(peak, 4), "threshold": threshold,
                                  "samples": samples}
        if not result["alive"]:
            result["hint"] = ("no level on the track meter: check that an instrument is loaded "
                              "and has a sound (preset), the track is not muted, its output "
                              "goes to Master, and the note is in the instrument's range")
        return result


def transform_phrase(notes: list[dict[str, Any]], transformation: str) -> list[dict[str, Any]]:
    """Rhythm-keeping transformations of a real phrase (sorted note dicts)."""
    notes = sorted(notes, key=lambda n: (n["start_time"], n["pitch"]))
    first = notes[0]["start_time"]
    end = max(n["start_time"] + n["duration"] for n in notes)
    out = [dict(n, start_time=n["start_time"] - first) for n in notes]
    if transformation == "inversion":
        axis = notes[0]["pitch"]
        out = [dict(n, pitch=max(0, min(127, 2 * axis - n["pitch"]))) for n in out]
    elif transformation == "retrograde":
        span = end - first
        out = [dict(n, start_time=round(span - n["start_time"] - n["duration"], 6))
               for n in out]
    elif transformation in ("augmentation", "diminution"):
        factor = 2.0 if transformation == "augmentation" else 0.5
        out = [dict(n, start_time=n["start_time"] * factor, duration=n["duration"] * factor)
               for n in out]
    elif transformation == "fragmentation":
        half = (end - first) / 2.0
        out = [n for n in out if n["start_time"] < half - 1e-9] or out[:1]
    elif transformation in ("register_shift_up", "register_shift_down"):
        step = 12 if transformation.endswith("up") else -12
        out = [dict(n, pitch=max(0, min(127, n["pitch"] + step))) for n in out]
    return sorted(out, key=lambda n: (n["start_time"], n["pitch"]))
