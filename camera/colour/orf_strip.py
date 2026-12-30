"""Assemble one reviewed, final Olympus strip in memory and verify the result."""

from hashlib import sha256
from io import BytesIO
from struct import unpack_from

import numpy as np
import rawpy


def assemble(donor, digest, offset_entry, count_entry, encoded):
    """Use a pinned donor layout. Both byte positions point at TIFF tag IDs.

    Only little-endian, single LONG offset/count pairs and a seven-byte
    Olympus prefix are supported. The caller must verify the layout first.
    """
    if sha256(donor).hexdigest() != digest or donor[:4] != b"IIRO":
        raise ValueError("unrecognised donor")
    if min(offset_entry, count_entry) < 8:
        raise ValueError("entry overlaps TIFF header")
    tag, kind, n, start = unpack_from("<HHII", donor, offset_entry)
    if (tag, kind, n) != (273, 4, 1):
        raise ValueError("unsupported strip offset")
    tag, kind, n, size = unpack_from("<HHII", donor, count_entry)
    if (tag, kind, n) != (279, 4, 1):
        raise ValueError("unsupported strip length")
    if max(offset_entry, count_entry) + 12 > start or start + size != len(donor):
        raise ValueError("strip must follow metadata and end at EOF", start, size)
    if min(size, len(encoded)) <= 7:
        raise ValueError("empty raw stream")
    header = bytearray(donor[:start + 7])
    header[count_entry + 8:count_entry + 12] = len(encoded).to_bytes(4, "little")
    return bytes(header) + encoded[7:]


def verify(assembled, intended):
    """Decode the finished file with LibRaw, including margins and the last row."""
    with rawpy.imread(BytesIO(assembled)) as decoded:
        if not np.array_equal(decoded.raw_image, intended):
            raise ValueError("decoded mosaic differs")
