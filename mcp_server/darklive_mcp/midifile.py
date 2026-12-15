"""Standard MIDI File reading and writing, standard library only.

Enough for clips: notes (pitch, start, duration, velocity in beats), tempo, time signature and
track names. Reads format 0 and 1 (running status, meta and sysex events skipped); writes
format 1 with one track per part. Times are quarter-note beats, like Live's clip time.
"""

from __future__ import annotations

import struct
from typing import Any, Iterable

DEFAULT_PPQ = 480


class MidiFileError(ValueError):
    """The bytes are not a readable Standard MIDI File."""


def _read_varlen(data: bytes, pos: int) -> tuple[int, int]:
    value = 0
    for _ in range(4):
        if pos >= len(data):
            raise MidiFileError("truncated variable-length number")
        byte = data[pos]
        pos += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, pos
    raise MidiFileError("variable-length number longer than 4 bytes")


def _varlen(value: int) -> bytes:
    value = max(0, int(value))
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def read(data: bytes) -> dict[str, Any]:
    """Parse a MIDI file.

    Returns:
        {"format", "ppq", "tempo": bpm (first tempo event, default 120),
         "time_signature": [num, den] or None,
         "tracks": [{"index", "name", "channels": [..], "notes": [{pitch, start_time,
         duration, velocity, channel}]}]} -- tracks without notes are kept (index matters).
    """
    if data[:4] != b"MThd" or len(data) < 14:
        raise MidiFileError("not a MIDI file (no MThd header)")
    length, fmt, ntracks, division = struct.unpack(">IHHH", data[4:14])
    if division & 0x8000:
        raise MidiFileError("SMPTE time division is not supported")
    ppq = division or DEFAULT_PPQ
    pos = 8 + length
    tempo = None
    signature = None
    tracks = []
    for index in range(ntracks):
        if data[pos:pos + 4] != b"MTrk":
            break
        (chunk_len,) = struct.unpack(">I", data[pos + 4:pos + 8])
        chunk = data[pos + 8:pos + 8 + chunk_len]
        pos += 8 + chunk_len
        tick = 0
        i = 0
        status = 0
        name = ""
        open_notes: dict[tuple[int, int], list[tuple[int, int]]] = {}
        notes = []
        channels = set()
        while i < len(chunk):
            delta, i = _read_varlen(chunk, i)
            tick += delta
            if i >= len(chunk):
                break
            byte = chunk[i]
            if byte == 0xFF:  # meta
                kind = chunk[i + 1]
                size, i = _read_varlen(chunk, i + 2)
                body = chunk[i:i + size]
                i += size
                if kind == 0x51 and size == 3 and tempo is None:
                    tempo = 60_000_000 / int.from_bytes(body, "big")
                elif kind == 0x58 and size >= 2 and signature is None:
                    signature = [body[0], 2 ** body[1]]
                elif kind == 0x03 and not name:
                    name = body.decode("latin-1", "replace").strip()
                continue
            if byte in (0xF0, 0xF7):  # sysex
                size, i = _read_varlen(chunk, i + 1)
                i += size
                continue
            if byte & 0x80:
                status = byte
                i += 1
            elif not status:
                raise MidiFileError("running status without a status byte")
            kind, channel = status & 0xF0, status & 0x0F
            if kind in (0xC0, 0xD0):
                i += 1
                continue
            a, b = chunk[i], chunk[i + 1] if i + 1 < len(chunk) else 0
            i += 2
            if kind == 0x90 and b > 0:
                open_notes.setdefault((channel, a), []).append((tick, b))
                channels.add(channel)
            elif kind == 0x80 or (kind == 0x90 and b == 0):
                stack = open_notes.get((channel, a))
                if stack:
                    start, velocity = stack.pop(0)
                    notes.append({"pitch": a, "start_time": start / ppq,
                                  "duration": max(tick - start, 1) / ppq,
                                  "velocity": velocity, "channel": channel})
        for (channel, pitch), stack in open_notes.items():  # never released: end of track
            for start, velocity in stack:
                notes.append({"pitch": pitch, "start_time": start / ppq,
                              "duration": max(tick - start, 1) / ppq,
                              "velocity": velocity, "channel": channel})
        notes.sort(key=lambda n: (n["start_time"], n["pitch"]))
        tracks.append({"index": index, "name": name, "channels": sorted(channels),
                       "notes": notes})
    return {"format": fmt, "ppq": ppq, "tempo": round(tempo, 3) if tempo else 120.0,
            "time_signature": signature, "tracks": tracks}


def write(parts: Iterable[dict[str, Any]], tempo: float = 120.0,
          time_signature: tuple[int, int] = (4, 4), ppq: int = DEFAULT_PPQ) -> bytes:
    """Build a format-1 MIDI file.

    Args:
        parts: [{"name": str, "channel": 0..15, "notes": [{pitch, start_time, duration,
            velocity}]}] -- one MIDI track each.
        tempo: BPM written into the conductor track.
        time_signature: (numerator, denominator), denominator a power of two.
    """
    num, den = time_signature
    den_pow = max(0, int(den).bit_length() - 1)
    conductor = (b"\x00\xff\x51\x03" + int(round(60_000_000 / float(tempo))).to_bytes(3, "big")
                 + b"\x00\xff\x58\x04" + bytes([int(num), den_pow, 24, 8]) + b"\x00\xff\x2f\x00")
    chunks = [conductor]
    for part in parts:
        channel = int(part.get("channel", 0)) & 0x0F
        events = []
        for note in part.get("notes") or []:
            start = int(round(float(note["start_time"]) * ppq))
            end = max(start + 1, int(round((float(note["start_time"]) + float(note["duration"]))
                                           * ppq)))
            pitch = max(0, min(127, int(note["pitch"])))
            velocity = max(1, min(127, int(round(float(note.get("velocity", 100))))))
            events.append((start, 1, bytes([0x90 | channel, pitch, velocity])))
            events.append((end, 0, bytes([0x80 | channel, pitch, 0])))
        events.sort(key=lambda e: (e[0], e[1]))  # note-offs before note-ons at the same tick
        body = bytearray()
        name = str(part.get("name") or "").encode("latin-1", "replace")[:127]
        if name:
            body += b"\x00\xff\x03" + _varlen(len(name)) + name
        last = 0
        for tick, _, message in events:
            body += _varlen(tick - last) + message
            last = tick
        body += b"\x00\xff\x2f\x00"
        chunks.append(bytes(body))
    out = bytearray(b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), ppq))
    for chunk in chunks:
        out += b"MTrk" + struct.pack(">I", len(chunk)) + chunk
    return bytes(out)
