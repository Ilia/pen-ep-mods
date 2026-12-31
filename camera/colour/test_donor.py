from hashlib import sha256
from mmap import mmap
from struct import pack
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
import rawpy

from donor import _directory, inspect_donor


def fixture(*, first=8, make=b"OLYMPUS IMAGING CORP.  \0", model=b"E-P1\0", change=None, next_ifd=0):
    tags = [(256, 4, 1, 6), (257, 4, 1, 4), (258, 3, 1, 16), (259, 3, 1, 1),
            (271, 2, len(make), 0), (272, 2, len(model), 0), (273, 4, 1, 0),
            (277, 3, 1, 1), (278, 4, 1, 4), (279, 4, 1, 8)]
    end = first + 2 + 12 * len(tags) + 4
    for i, address in enumerate((end, end + len(make), end + len(make) + len(model)), 4):
        tags[i] = (*tags[i][:3], address)
    if change:
        i, value = change
        tags[i] = value
    return (b"IIRO" + pack("<I", first) + bytes(first - 8) + pack("<H", len(tags))
            + b"".join(pack("<HHII", *row) for row in tags) + pack("<I", next_ifd)
            + make + model + b"12345678")


@pytest.fixture
def raw(monkeypatch):
    reader = MagicMock()
    image = np.zeros((4, 6), dtype=np.uint16)
    image[-1, -1] = 4095
    raw = SimpleNamespace(raw_image=image, raw_pattern=np.array([[2, 3], [1, 0]]),
                          color_desc=b"RGBG", black_level_per_channel=[0, 1, 2, 3], white_level=4095,
                          sizes=SimpleNamespace(left_margin=1, top_margin=2, width=5, height=2,
                                                crop_left_margin=2, crop_top_margin=1, crop_width=3, crop_height=2))
    reader.return_value.__enter__.return_value = raw
    monkeypatch.setattr(rawpy, "imread", reader)
    return raw


def test_independent_measurements_and_offsets(raw):
    data = fixture()
    assert inspect_donor(data, "E-P1") == dict(
        sha256=sha256(data).hexdigest(), model="E-P1", libraw=rawpy.libraw_version,
        phase="BGGR", black=[2, 3, 1, 0], white=4095, visible=[1, 2, 5, 2], crop=[2, 1, 3, 2],
        layout=dict(ifd=8, offsetEntry=82, countEntry=118, start=163, length=8,
                    width=6, height=4, compression=1, bits=16))
    assert rawpy.imread.call_args.args[0].read() == data
    moved = fixture(first=20, make=b"OLYMPUS CORPORATION\0", model=b"E-P3  \0")
    assert inspect_donor(moved, "E-P3")["layout"]["offsetEntry"] == 94


def test_directory_offsets_are_unsigned():
    # Reserve virtual address space only. Touch just the header and the empty directory.
    first = 1 << 31
    with mmap(-1, first + 6) as data:
        data[:8] = b"IIRO" + pack("<I", first)
        assert _directory(data) == (first, first + 6, {})


def test_invalid_directory_or_strip(raw):
    data = fixture()
    assert _directory(data[:134])[1] == 134
    assert _directory(fixture(change=(1, (65535, 4, 1, 2**31))))[2][65535] == (4, 1, 2**31, 22)
    with pytest.raises(ValueError, match="^incomplete or chained directory$"):
        _directory(data[:8] + b"\xff\xff" + data[10:])
    cases = [
        ("expected little-endian IIRO", [data[:7], b"IIRS" + data[4:]]),
        ("bad directory offset", [data[:8], data[:9], b"IIRO\x07\0\0\0\0\0"]),
        ("incomplete or chained directory", [data[:10], data[:133], fixture(next_ifd=90)]),
        ("duplicate tag", [fixture(change=(2, (256, 4, 1, 1)))]),
        ("invalid final strip", [data[:-1], data + b"x", fixture(change=(9, (279, 4, 1, 7)))[:-1],
                                 fixture(change=(6, (273, 4, 1, 133)))[:141]]),
        ("expected one mosaic strip", [fixture(change=(8, (278, 4, 1, 3))), fixture(change=(7, (277, 3, 1, 2)))]),
    ]
    for message, inputs in cases:
        for invalid in inputs:
            with pytest.raises(ValueError, match=f"^{message}$"):
                inspect_donor(invalid, "E-P1")
    for row in [(273, 4, 2, 163), (273, 3, 1, 163), (300, 4, 1, 163)]:
        with pytest.raises(ValueError) as e:
            inspect_donor(fixture(change=(6, row)), "E-P1")
        assert e.value.args == ("missing or unsupported scalar", 273)
    rawpy.imread.assert_not_called()


def test_reject_unmatched_body_or_invalid_ascii(raw):
    for data, name in [(fixture(), "E-P2"), (fixture(make=b"OTHER\0"), "E-P1"), (fixture(model=b"    \0"), ""),
                       (fixture(model=b"E-P1X\0"), "E-P1"), (fixture(model=b"E-P1\t\0"), "E-P1")]:
        with pytest.raises(ValueError, match="^unexpected camera$"):
            inspect_donor(data, name)
    for row in [(272, 2, 4, 158), (272, 2, 6, 158), (272, 2, 5, 133),
                (272, 2, 5, 157), (272, 3, 5, 158)]:
        with pytest.raises(ValueError) as e:
            inspect_donor(fixture(change=(5, row)), "E-P1")
        assert e.value.args == ("invalid camera tag", 272)
    with pytest.raises(ValueError) as e:
        inspect_donor(fixture(change=(5, (300, 2, 5, 158))), "E-P1")
    assert e.value.args == ("missing camera tag", 272)
    for data in [fixture(model=b"ABC\0"), fixture(change=(5, (272, 2, 7, 158)))[:-7] + b"\0" + b"234567",
                 fixture(change=(5, (272, 2, 5, 129)))]:
        with pytest.raises(ValueError) as e:
            inspect_donor(data, "E-P1")
        assert e.value.args == ("invalid camera tag", 272)
    with pytest.raises(ValueError) as e:
        inspect_donor(fixture(change=(6, (273, 4, 1, 134)))[:142], "E-P1")
    assert e.value.args == ("invalid camera tag", 271)
    rawpy.imread.assert_not_called()


def test_each_bayer_origin_and_equal_black_levels(raw):
    raw.black_level_per_channel = [255] * 4
    for pattern, phase in [([[0, 1], [3, 2]], "RGGB"), ([[1, 0], [2, 3]], "GRBG"), ([[3, 2], [0, 1]], "GBRG")]:
        raw.raw_pattern = np.array(pattern)
        assert inspect_donor(fixture(), "E-P1")["phase"] == phase


def test_decoder_disagreement(raw):
    data = fixture()
    for key, value, reason in [
        ("raw_image", np.zeros((6, 4)), "sensor dimensions disagree"),
        ("raw_pattern", None, "not a Bayer mosaic"),
        ("raw_pattern", np.zeros((2, 3)), "not a Bayer mosaic"),
        ("color_desc", b"RGCY", "unknown Bayer phase"),
        ("black_level_per_channel", [-1, 1, 2, 3], "unsupported sensor levels"),
        ("white_level", 3, "unsupported sensor levels"),
        ("white_level", 4096, "unsupported sensor levels"),
        ("raw_image", np.full((4, 6), 4096), "unsupported sensor levels"),
    ]:
        saved = getattr(raw, key)
        setattr(raw, key, value)
        with pytest.raises(ValueError, match=f"^{reason}$"):
            inspect_donor(data, "E-P1")
        setattr(raw, key, saved)
