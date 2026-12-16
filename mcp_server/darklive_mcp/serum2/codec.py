"""Serum 2 state codec: plug-in state / ``.SerumPreset`` bytes <-> Python dicts.

Layout (Serum 2.0.x and 2.1.x, ``.SerumPreset`` files the same)::

    b"XferJson\\0" + u64 len + JSON header {component|fileType, hash, product,
    productVersion, version, ...}
    + u32 raw size + u32 format (2) + zstd frame of a CBOR map

``hash`` is the MD5 of the zstd frame. The CBOR map holds the modules (``Oscillator0..4``,
``VoiceFilter0..1``, ``Env0..3``, ``LFO0..9``, ``ModSlot0..63``, ``FXRack0..2``, ``Macro0..7``,
``Global0``, ``VoicePanel0``, ``RoutingSlot0..6`` ...); every module keeps only its non-default
values in ``plainParams`` (Serum's own units). Schema: ``docs/SERUM2_STATE.md``.

The CBOR coder is our own (stdlib): Serum writes a float as 32-bit when that is exact, and a
byte-identical round trip is the best check that nothing is lost. zstd uses ``zstandard`` when
installed; without it frames are written as raw (stored) zstd blocks, which every zstd decoder
reads, and only foreign compressed frames (presets, Live sets) need ``zstandard``.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from typing import Any

MAGIC = b"XferJson\x00"
_FORMAT = 2
_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"

try:  # optional fast path / needed to read compressed frames
    import zstandard as _zstd  # type: ignore
except ImportError:  # pragma: no cover - depends on the environment
    _zstd = None


class StateError(ValueError):
    """Bytes that are not a Serum 2 state, or that cannot be read here."""


# ==========================================================================
# CBOR (RFC 8949 subset: what Serum writes)
# ==========================================================================

def _head(major: int, value: int) -> bytes:
    if value < 24:
        return bytes([major << 5 | value])
    if value < 0x100:
        return bytes([major << 5 | 24, value])
    if value < 0x10000:
        return bytes([major << 5 | 25]) + struct.pack(">H", value)
    if value < 0x100000000:
        return bytes([major << 5 | 26]) + struct.pack(">I", value)
    return bytes([major << 5 | 27]) + struct.pack(">Q", value)


def _encode(value: Any, out: list[bytes]) -> None:
    if value is None:
        out.append(b"\xf6")
    elif value is True:
        out.append(b"\xf5")
    elif value is False:
        out.append(b"\xf4")
    elif isinstance(value, int):
        out.append(_head(0, value) if value >= 0 else _head(1, -1 - value))
    elif isinstance(value, float):
        single = struct.pack(">f", value) if math.isfinite(value) and \
            abs(value) < 3.4e38 else None
        if single is not None and struct.unpack(">f", single)[0] == value:
            out.append(b"\xfa" + single)
        else:
            out.append(b"\xfb" + struct.pack(">d", value))
    elif isinstance(value, str):
        data = value.encode("utf-8")
        out.append(_head(3, len(data)))
        out.append(data)
    elif isinstance(value, (bytes, bytearray)):
        out.append(_head(2, len(value)))
        out.append(bytes(value))
    elif isinstance(value, (list, tuple)):
        out.append(_head(4, len(value)))
        for item in value:
            _encode(item, out)
    elif isinstance(value, dict):
        out.append(_head(5, len(value)))
        for key, item in value.items():
            _encode(key, out)
            _encode(item, out)
    else:
        raise StateError("cannot encode %r in a Serum state" % type(value).__name__)


def cbor_dumps(value: Any) -> bytes:
    """CBOR bytes of ``value`` (dict order kept, floats as 32-bit when exact)."""
    out: list[bytes] = []
    _encode(value, out)
    return b"".join(out)


def _half(bits: int) -> float:
    sign = -1.0 if bits & 0x8000 else 1.0
    exp = (bits >> 10) & 0x1F
    frac = bits & 0x3FF
    if exp == 0:
        return sign * frac * 2.0 ** -24
    if exp == 31:
        return sign * (math.inf if frac == 0 else math.nan)
    return sign * (1 + frac / 1024.0) * 2.0 ** (exp - 15)


def cbor_loads(data: bytes) -> Any:
    """Decode one CBOR item (the whole buffer)."""
    value, pos = _decode(data, 0)
    if pos != len(data):
        raise StateError("trailing bytes after the CBOR item")
    return value


def _length(data: bytes, pos: int, info: int) -> tuple[int, int]:
    if info < 24:
        return info, pos
    size = {24: 1, 25: 2, 26: 4, 27: 8}.get(info)
    if size is None:
        raise StateError("indefinite-length CBOR items are not supported")
    return int.from_bytes(data[pos:pos + size], "big"), pos + size


def _decode(data: bytes, pos: int) -> tuple[Any, int]:
    if pos >= len(data):
        raise StateError("truncated CBOR data")
    first = data[pos]
    major, info = first >> 5, first & 0x1F
    pos += 1
    if major == 7:
        if info == 20:
            return False, pos
        if info == 21:
            return True, pos
        if info in (22, 23):
            return None, pos
        if info == 25:
            return _half(struct.unpack(">H", data[pos:pos + 2])[0]), pos + 2
        if info == 26:
            return struct.unpack(">f", data[pos:pos + 4])[0], pos + 4
        if info == 27:
            return struct.unpack(">d", data[pos:pos + 8])[0], pos + 8
        raise StateError("unsupported CBOR simple value %d" % info)
    value, pos = _length(data, pos, info)
    if major == 0:
        return value, pos
    if major == 1:
        return -1 - value, pos
    if major == 2:
        return bytes(data[pos:pos + value]), pos + value
    if major == 3:
        return data[pos:pos + value].decode("utf-8"), pos + value
    if major == 4:
        items = []
        for _ in range(value):
            item, pos = _decode(data, pos)
            items.append(item)
        return items, pos
    if major == 5:
        mapping = {}
        for _ in range(value):
            key, pos = _decode(data, pos)
            item, pos = _decode(data, pos)
            mapping[key] = item
        return mapping, pos
    if major == 6:  # tag: keep the tagged value
        return _decode(data, pos)
    raise StateError("unsupported CBOR major type %d" % major)


# ==========================================================================
# zstd
# ==========================================================================

def zstd_compress(raw: bytes) -> bytes:
    """A zstd frame of ``raw`` (compressed with ``zstandard``, else raw blocks)."""
    if _zstd is not None:
        return _zstd.ZstdCompressor(level=19, write_content_size=True).compress(raw)
    # frame header: single segment, 4-byte content size, no checksum / dictionary
    out = [_ZSTD_MAGIC, bytes([0x80 | 0x20]), struct.pack("<I", len(raw))]
    block = 128 * 1024
    chunks = [raw[i:i + block] for i in range(0, len(raw), block)] or [b""]
    for index, chunk in enumerate(chunks):
        last = 1 if index == len(chunks) - 1 else 0
        header = (len(chunk) << 3) | (0 << 1) | last  # block type 0 = raw
        out.append(struct.pack("<I", header)[:3])
        out.append(chunk)
    return b"".join(out)


def _raw_blocks(frame: bytes) -> bytes | None:
    """Content of a zstd frame made only of raw/RLE blocks (None when it is compressed)."""
    if frame[:4] != _ZSTD_MAGIC or len(frame) < 6:
        return None
    descriptor = frame[4]
    single = descriptor & 0x20
    fcs_flag = descriptor >> 6
    dict_flag = descriptor & 0x03
    pos = 5 + (0 if single else 1) + (0, 1, 2, 4)[dict_flag]
    pos += (1 if single else 0, 2, 4, 8)[fcs_flag]
    out = []
    while pos + 3 <= len(frame):
        header = int.from_bytes(frame[pos:pos + 3], "little")
        pos += 3
        last, kind, size = header & 1, (header >> 1) & 3, header >> 3
        if kind == 0:
            out.append(frame[pos:pos + size])
            pos += size
        elif kind == 1:
            out.append(frame[pos:pos + 1] * size)
            pos += 1
        else:
            return None
        if last:
            return b"".join(out)
    return None


def zstd_decompress(frame: bytes, raw_size: int) -> bytes:
    if _zstd is not None:
        return _zstd.ZstdDecompressor().decompress(frame, max_output_size=max(raw_size, 1))
    raw = _raw_blocks(frame)
    if raw is None:
        raise StateError("reading Serum presets and saved states needs the 'zstandard' package "
                         "(pip install zstandard, or reinstall darklive-mcp)")
    return raw


# ==========================================================================
# Xfer container
# ==========================================================================

def parse_container(data: bytes) -> tuple[dict[str, Any], int, int, bytes]:
    """``(header, raw_size, format, zstd frame)`` of an Xfer container."""
    if data[:9] != MAGIC or len(data) < 17:
        raise StateError("not a Serum 2 state / preset (no XferJson header)")
    size = struct.unpack("<Q", data[9:17])[0]
    if data[17 + size - 1:17 + size] == b"\x00":
        # Serum 2 beta files (version 2.001: NUL-terminated header, zlib + UBJSON body)
        raise StateError("legacy Serum 2 beta file (version 2.001) is not supported")
    try:
        header = json.loads(data[17:17 + size].decode("utf-8"))
    except ValueError as error:
        raise StateError("broken XferJson header: %s" % error) from None
    rest = data[17 + size:]
    if len(rest) < 8:
        raise StateError("truncated Serum 2 state")
    raw_size, fmt = struct.unpack("<II", rest[:8])
    return header, raw_size, fmt, rest[8:]


def build_container(header: dict[str, Any], raw: bytes, fmt: int = _FORMAT,
                    frame: bytes | None = None) -> bytes:
    """Xfer container for CBOR bytes ``raw`` (``hash`` = MD5 of the frame)."""
    if frame is None:
        frame = zstd_compress(raw)
    header = dict(header)
    header["hash"] = hashlib.md5(frame).hexdigest()
    if isinstance(header.get("version"), int):
        header["version"] = float(header["version"])
    text = json.dumps(header, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    blob = text.encode("utf-8")
    return MAGIC + struct.pack("<Q", len(blob)) + blob + struct.pack("<II", len(raw), fmt) + frame


def decode(data: bytes) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(header, body)`` of a Serum 2 state or ``.SerumPreset``."""
    header, raw_size, _fmt, frame = parse_container(data)
    raw = zstd_decompress(frame, raw_size)
    body = cbor_loads(raw)
    if not isinstance(body, dict):
        raise StateError("Serum 2 state body is not a map")
    return header, body


def encode(header: dict[str, Any], body: dict[str, Any]) -> bytes:
    return build_container(header, cbor_dumps(body))


# ==========================================================================
# .vstpreset (VST3 preset container: Comp = processor, Cont = controller)
# ==========================================================================

SERUM2_CLASS_ID = "56534558667350736572756D20320000"


def build_vstpreset(processor: bytes, controller: bytes | None,
                    class_id: str = SERUM2_CLASS_ID) -> bytes:
    chunks = [("Comp", processor)] + ([("Cont", controller)] if controller else [])
    body = b""
    table = []
    for chunk_id, payload in chunks:
        table.append((chunk_id, 48 + len(body), len(payload)))
        body += payload
    data = b"VST3" + struct.pack("<i", 1) + class_id.upper().encode("ascii") + \
        struct.pack("<q", 48 + len(body)) + body + b"List" + struct.pack("<i", len(table))
    for chunk_id, start, size in table:
        data += chunk_id.encode("ascii") + struct.pack("<qq", start, size)
    return data


def parse_vstpreset(data: bytes) -> dict[str, Any]:
    if len(data) < 48 or data[:4] != b"VST3":
        raise StateError("not a .vstpreset file")
    class_id = data[8:40].decode("ascii", "replace").upper()
    offset = struct.unpack("<q", data[40:48])[0]
    if offset <= 0 or data[offset:offset + 4] != b"List":
        raise StateError(".vstpreset has no chunk list")
    count = struct.unpack("<i", data[offset + 4:offset + 8])[0]
    chunks = {}
    for i in range(max(0, count)):
        entry = data[offset + 8 + i * 20:offset + 28 + i * 20]
        start, size = struct.unpack("<qq", entry[4:])
        chunks[entry[:4].decode("ascii", "replace")] = data[start:start + size]
    return {"class_id": class_id, "chunks": chunks}
