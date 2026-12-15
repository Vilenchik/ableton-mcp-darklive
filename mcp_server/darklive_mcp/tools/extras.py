"""DarkLive extras: take lanes.

The Remote Script side lives in ``remote_script/DarkLive/handlers/extras.py``.
"""

from __future__ import annotations

from typing import Any

from . import bridge_call, drop_none, tool_error
from ..client import BridgeClient

Ref = str | int
Time = float | str


def register(mcp: Any, bridge: BridgeClient) -> None:
    """Register the DarkLive extra tools on the MCP app."""

    @mcp.tool()
    def live_take_list(track: Ref | None = None, include_clips: bool = False) -> Any:
        """List the take lanes of an arrangement track.

        Args:
            track: index, name or path; omitted = selected track.
            include_clips: add each lane's clips ({name, start_time, end_time, is_midi}).

        Returns: {track, lanes: [{index, name, clip_count, clips?}]}
        """
        return bridge_call(bridge, "takes.list",
                           drop_none(track=track, include_clips=include_clips or None))

    @mcp.tool()
    def live_take_create(track: Ref | None = None, name: str | None = None) -> Any:
        """Add a take lane to a track (Live 12.2+).

        Args:
            track: index, name or path; omitted = selected track.
            name: optional lane name.

        Returns: {track, lane: {index, name, clip_count}}
        """
        return bridge_call(bridge, "takes.create", drop_none(track=track, name=name))

    @mcp.tool()
    def live_take_rename(lane: Ref, name: str, track: Ref | None = None) -> Any:
        """Rename a take lane.

        Args:
            lane: lane index or current name.
            name: new name.
            track: index, name or path; omitted = selected track.
        """
        return bridge_call(bridge, "takes.rename", drop_none(lane=lane, name=name, track=track))

    @mcp.tool()
    def live_take_create_clip(lane: Ref, start: Time, length: Time | None = None,
                              file_path: str | None = None, track: Ref | None = None) -> Any:
        """Create a clip on a take lane (Live 12.2+): an empty MIDI clip on a MIDI track, or
        an audio clip from a file on an audio track.

        Args:
            lane: lane index or name.
            start: arrangement position in beats or "bars.beats.sixteenths" ("9.1.1").
            length: MIDI tracks — beats (> 0) or a "bars.beats.sixteenths" length ("2.0.0").
            file_path: audio tracks — absolute path of a WAV/AIFF/FLAC/MP3 file.
            track: index, name or path; omitted = selected track.

        Returns: {track, lane: {..., clips}, kind, start}
        """
        if length is None and file_path is None:
            return tool_error("give length (MIDI track) or file_path (audio track)",
                              cmd="takes.create_clip")
        return bridge_call(bridge, "takes.create_clip",
                           drop_none(lane=lane, start=start, length=length,
                                     file_path=file_path, track=track))
