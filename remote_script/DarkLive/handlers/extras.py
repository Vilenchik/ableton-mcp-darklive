"""DarkLive extras.

* Take lanes: list, create, rename, new clips (checked against the Live 12.4.5 API dump).

Not ported because the Python API has no way to do it (Live 12.4.5 dump, checked on 12.4.6):
clip/scene follow actions (no ``follow_action_*`` on Clip or Scene).
Removed after testing on Live 12.4.6: arrangement automation through a Session "carrier" clip
-- Live drops the envelope when the clip is duplicated onto a track with devices, and the copy
never becomes track automation.  Use automation.record.
Warp markers were already covered by ``clips.warp``.

LOM facts used here (docs/LIVE_API_DUMP_12.4.5.md):
* ``Track.take_lanes``, ``Track.create_take_lane()``, ``TakeLane.name`` (rw),
  ``TakeLane.arrangement_clips``, ``TakeLane.create_midi_clip(start, length)``,
  ``TakeLane.create_audio_clip(file_path, start)``.
"""

from .. import compat
from ..registry import BridgeError, command
from . import clips as clips_handlers
from . import cues as timing

rnd = timing.rnd


def _flag(value, name):
    if isinstance(value, bool):
        return value
    raise BridgeError("bad_args", "%s must be true or false" % name)


def _set(obj, prop, value, what):
    if not compat.has(obj, prop):
        raise BridgeError("unsupported", "%s is not available in this Live version" % what)
    try:
        setattr(obj, prop, value)
    except Exception as error:
        raise BridgeError("invalid_state", "%s: Live refused %r (%s)" % (what, value, error))


# --------------------------------------------------------------------------
# take lanes
# --------------------------------------------------------------------------

def _lanes(track_obj):
    lanes = compat.safe_getattr(track_obj, "take_lanes")
    if lanes is None:
        raise BridgeError("unsupported", "%r has no take lanes in this Live version"
                          % compat.safe_getattr(track_obj, "name", ""))
    return list(lanes)


def _lane(track_obj, lane):
    lanes = _lanes(track_obj)
    if isinstance(lane, bool) or lane is None:
        raise BridgeError("bad_args", "lane must be an index or a name")
    if isinstance(lane, int) or str(lane).strip().lstrip("-").isdigit():
        index = int(lane)
        if -len(lanes) <= index < len(lanes):
            return index % len(lanes), lanes[index]
        raise BridgeError("not_found", "lane %d out of range (%d take lanes)" % (index, len(lanes)))
    wanted = str(lane).strip().lower()
    for index, obj in enumerate(lanes):
        if str(compat.safe_getattr(obj, "name", "")).lower() == wanted:
            return index, obj
    raise BridgeError("not_found", "no take lane named %r (have: %s)" % (
        lane, ", ".join(repr(str(compat.safe_getattr(o, "name", ""))) for o in lanes)))


def _lane_row(index, lane, with_clips=False):
    clips = list(compat.safe_getattr(lane, "arrangement_clips", ()) or ())
    row = {"index": index, "name": str(compat.safe_getattr(lane, "name", "")),
           "clip_count": len(clips)}
    if with_clips:
        row["clips"] = [{"name": str(compat.safe_getattr(c, "name", "")),
                         "start_time": rnd(compat.safe_getattr(c, "start_time", 0.0)),
                         "end_time": rnd(compat.safe_getattr(c, "end_time", 0.0)),
                         "is_midi": bool(compat.safe_getattr(c, "is_midi_clip", False))}
                        for c in clips]
    return row


@command("takes.list", mutating=False, doc="List the take lanes of a track (with their clips)")
def takes_list(ctx, track=None, include_clips=False):
    """Take lanes of an arrangement track.

    Args:
        track: index, name or path; omitted = selected track.
        include_clips: add the clips on each lane.

    Returns:
        {"track", "lanes": [{index, name, clip_count, clips?}]}
    """
    track_obj = ctx.track(track, include_master=False)
    lanes = _lanes(track_obj)
    return {"track": compat.safe_getattr(track_obj, "name", ""),
            "lanes": [_lane_row(i, lane, _flag(include_clips, "include_clips"))
                      for i, lane in enumerate(lanes)]}


@command("takes.create", mutating=True, doc="Add a take lane to a track (Live 12.2+)")
def takes_create(ctx, track=None, name=None):
    """Create a take lane at the bottom of a track.

    Args:
        track: index, name or path; omitted = selected track.
        name: optional lane name.

    Returns:
        {"track", "lane": {index, name, clip_count}}
    """
    track_obj = ctx.track(track, include_master=False)
    if not compat.has(track_obj, "create_take_lane"):
        raise BridgeError("unsupported", "creating take lanes needs Live 12.2+")
    try:
        track_obj.create_take_lane()
    except Exception as error:
        raise BridgeError("invalid_state", "Live refused create_take_lane: %s" % error)
    lanes = _lanes(track_obj)
    lane = lanes[-1]
    if name is not None:
        _set(lane, "name", str(name), "take lane name")
    return {"track": compat.safe_getattr(track_obj, "name", ""),
            "lane": _lane_row(len(lanes) - 1, lane)}


@command("takes.rename", mutating=True, doc="Rename a take lane")
def takes_rename(ctx, lane, name, track=None):
    """Rename a take lane.

    Args:
        lane: index or current name.
        name: the new name.
        track: index, name or path; omitted = selected track.
    """
    track_obj = ctx.track(track, include_master=False)
    index, obj = _lane(track_obj, lane)
    _set(obj, "name", str(name), "take lane name")
    return {"track": compat.safe_getattr(track_obj, "name", ""), "lane": _lane_row(index, obj)}


@command("takes.create_clip", mutating=True,
         doc="Create a clip on a take lane: an empty MIDI clip, or an audio clip from a file")
def takes_create_clip(ctx, lane, start, length=None, file_path=None, track=None):
    """Create a clip on a take lane.

    Args:
        lane: index or name.
        start: arrangement position, beats or "bars.beats.sixteenths".
        length: MIDI tracks -- clip length, beats (> 0) or a "bars.beats.sixteenths" length.
        file_path: audio tracks -- absolute path of the audio file to place.
        track: index, name or path; omitted = selected track.
    """
    track_obj = ctx.track(track, include_master=False)
    index, obj = _lane(track_obj, lane)
    begin = timing.parse_time(ctx.song, start, "start")
    midi = bool(compat.safe_getattr(track_obj, "has_midi_input", False))
    if midi:
        if file_path is not None:
            raise BridgeError("bad_args", "file_path is for audio tracks; give length")
        if length is None:
            raise BridgeError("bad_args", "length is required on a MIDI track")
        span = timing.parse_time(ctx.song, length, "length", is_length=True)
        if span <= 0:
            raise BridgeError("bad_args", "length must be > 0")
        method, args = "create_midi_clip", (float(begin), float(span))
    else:
        if file_path is None:
            raise BridgeError("bad_args", "file_path is required on an audio track")
        clips_handlers.check_audio_file(file_path)
        method, args = "create_audio_clip", (str(file_path), float(begin))
    if not compat.has(obj, method):
        raise BridgeError("unsupported", "TakeLane.%s needs Live 12.2+" % method)
    try:
        getattr(obj, method)(*args)
    except Exception as error:
        raise BridgeError("invalid_state", "Live refused %s: %s" % (method, error))
    return {"track": compat.safe_getattr(track_obj, "name", ""),
            "lane": _lane_row(index, obj, True), "kind": "midi" if midi else "audio",
            "start": rnd(begin)}
