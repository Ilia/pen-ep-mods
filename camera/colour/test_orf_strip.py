from hashlib import sha256
from struct import pack
from unittest.mock import MagicMock

import numpy as np
import pytest

from orf_strip import assemble, verify


def source(start=32, length=10):
    return (b"IIRO\x08\0\0\0" + pack("<HHII", 273, 4, 1, start)
            + pack("<HHII", 279, 4, 1, length) + b"PREFIX!old")


def build(data, stream=b"1234567fresh"):
    return assemble(data, sha256(data).hexdigest(), 8, 20, stream)


def test_preserve_header_prefix_and_new_length():
    data = source()
    assert build(data) == source(length=12)[:-3] + b"fresh"
    assert build(data, b"1234567x") == source(length=8)[:-3] + b"x"
    assert data == source()
    with pytest.raises(ValueError, match="^unrecognised donor$"):
        assemble(data, "unknown", 8, 20, b"1234567x")
    with pytest.raises(ValueError, match="^unrecognised donor$"):
        build(b"MM" + data[2:])


@pytest.mark.parametrize("pos", [8, 10, 12, 20, 22, 24])
def test_wrong_tag_type_or_count(pos):
    data = bytearray(source())
    data[pos] += 1
    what = "offset" if pos < 20 else "length"
    with pytest.raises(ValueError, match=f"^unsupported strip {what}$"):
        build(bytes(data))


def test_no_overlap_trailing_data_or_empty_stream():
    for bad, start, size in [(source(31, 11), 31, 11), (source()[:-1], 32, 10),
                             (source() + b"x", 32, 10), (source(2**31), 2**31, 10),
                             (source(length=2**31), 32, 2**31)]:
        with pytest.raises(ValueError) as exc:
            build(bad)
        assert exc.value.args == ("strip must follow metadata and end at EOF", start, size)
    for a, b in [(7, 20), (8, -22)]:
        with pytest.raises(ValueError, match="^entry overlaps TIFF header$"):
            assemble(source(), sha256(source()).hexdigest(), a, b, b"1234567x")
    with pytest.raises(ValueError, match="^empty raw stream$"):
        build(source(), b"1234567")
    with pytest.raises(ValueError, match="^empty raw stream$"):
        build(source(length=7)[:-3])


def test_independent_decode_checks_border_and_last_row(monkeypatch):
    finished = build(source())
    pixels = np.arange(24).reshape(4, 6)
    reader = MagicMock()
    reader.return_value.__enter__.return_value.raw_image = pixels
    monkeypatch.setattr("rawpy.imread", reader)
    assert verify(finished, pixels.copy()) is None
    assert reader.call_args.args[0].read() == finished
    changed = pixels.copy()
    changed[-1, -1] += 1
    for bad in (changed, pixels[:-1], np.roll(pixels, 1, axis=1)):
        with pytest.raises(ValueError, match="^decoded mosaic differs$"):
            verify(finished, bad)
