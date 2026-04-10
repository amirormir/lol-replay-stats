"""Binary parser for .rofl replay files (ROFL and ROFL2 formats).

Extracts the JSON metadata blob containing scoreboard stats.
Does NOT attempt to decode the encrypted payload.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

ROFL_MAGIC = b"\x52\x49\x4f\x54\x00\x00"  # RIOT\x00\x00
ROFL2_MAGIC = b"\x52\x49\x4f\x54\x02\x00"  # RIOT\x02\x00

# ROFL classic: 26-byte lengths table at file offset 262
# Fields: HeaderLength(u16), FileLength(u32), MetadataOffset(u32),
#         MetadataLength(u32), PayloadHeaderOffset(u32),
#         PayloadHeaderLength(u32), PayloadOffset(u32)
_ROFL_LENGTHS_OFFSET = 262
_ROFL_LENGTHS_FORMAT = "<HIIIIII"
_ROFL_LENGTHS_SIZE = struct.calcsize(_ROFL_LENGTHS_FORMAT)  # 26


class RoflParseError(Exception):
    """Raised when a .rofl file cannot be parsed."""


def parse_rofl(path: str | Path) -> dict[str, Any]:
    """Read a .rofl file and return the raw JSON metadata dict.

    Returns a dict with keys:
        - "gameLength" (int, milliseconds)
        - "gameVersion" (str)
        - "statsJson" (list[dict]) — already parsed from the double-encoded string
        - plus any other metadata keys present in the file
    """
    path = Path(path)
    with open(path, "rb") as f:
        magic = f.read(6)
        if magic == ROFL2_MAGIC:
            metadata = _read_rofl2_metadata(f)
        elif magic == ROFL_MAGIC:
            metadata = _read_rofl_metadata(f)
        else:
            raise RoflParseError(
                f"Unknown file format: magic bytes {magic!r} "
                f"(expected ROFL or ROFL2)"
            )

    # statsJson is double-encoded: a JSON string inside the JSON metadata
    if isinstance(metadata.get("statsJson"), str):
        metadata["statsJson"] = json.loads(metadata["statsJson"])

    return metadata


def _read_rofl_metadata(f) -> dict[str, Any]:
    """Extract metadata from a classic ROFL file.

    Layout: 288-byte header (6 magic + 256 signature + 26 lengths table).
    The lengths table contains MetadataOffset and MetadataLength.
    """
    f.seek(_ROFL_LENGTHS_OFFSET)
    lengths_data = f.read(_ROFL_LENGTHS_SIZE)
    if len(lengths_data) < _ROFL_LENGTHS_SIZE:
        raise RoflParseError("ROFL file too short: cannot read lengths table")

    (
        _header_length,
        _file_length,
        metadata_offset,
        metadata_length,
        _payload_header_offset,
        _payload_header_length,
        _payload_offset,
    ) = struct.unpack(_ROFL_LENGTHS_FORMAT, lengths_data)

    if metadata_length == 0:
        raise RoflParseError("ROFL metadata length is 0")

    f.seek(metadata_offset)
    raw = f.read(metadata_length)
    if len(raw) < metadata_length:
        raise RoflParseError("ROFL file truncated: metadata block incomplete")

    return json.loads(raw.decode("utf-8"))


def _read_rofl2_metadata(f) -> dict[str, Any]:
    """Extract metadata from a ROFL2 file.

    ROFL2 stores metadata at the END of the file:
    - Last 4 bytes = metadataLength (uint32 LE)
    - metadata is the metadataLength bytes immediately before those 4 bytes
    """
    # Read metadata length from last 4 bytes
    f.seek(-4, 2)  # SEEK_END
    length_data = f.read(4)
    if len(length_data) < 4:
        raise RoflParseError("ROFL2 file too short: cannot read metadata length")

    metadata_length = struct.unpack("<I", length_data)[0]
    if metadata_length == 0:
        raise RoflParseError("ROFL2 metadata length is 0")

    # Seek to start of metadata blob
    f.seek(-(metadata_length + 4), 2)
    raw = f.read(metadata_length)
    if len(raw) < metadata_length:
        raise RoflParseError("ROFL2 file truncated: metadata block incomplete")

    return json.loads(raw.decode("utf-8"))
