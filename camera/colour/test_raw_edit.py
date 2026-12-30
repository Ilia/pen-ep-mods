import hashlib
import math

import pytest
from PIL import Image, UnidentifiedImageError
from PIL.TiffImagePlugin import IFDRational

from raw_edit import compare_edits, originals, inspect_series, jpeg_evidence


def grey(code):
    return {"grey": [code] * 3, "black": [0, 0, 0]}


A, B = grey(100), grey(40)
FILES = ("same source", "same JPEG")


def write_jpeg(path, *, tags=None, settings=None, mode="RGB", size=(48, 32), colour=75):
    exif = Image.Exif()
    base = {271: "OLYMPUS IMAGING CORP.", 272: "E-P2", 274: 1, 315: "Private"}
    exif.update({k: v for k, v in (base | (tags or {})).items() if v is not None})
    values = {40961: 1, 41987: 1, 34855: 200, 33434: IFDRational(1, 125), 33437: IFDRational(28, 10)}
    exif[0x8769] = {k: v for k, v in (values | (settings or {})).items() if v is not None}
    Image.new(mode, size, colour).save(path, exif=exif)


def test_series_records_ordered_hashes_and_only_matched_controls(tmp_path):
    paths = [tmp_path / f"private{i}.jpg" for i in range(5)]
    for i, path in enumerate(paths):
        write_jpeg(path, colour=40*i)
    names = ["directA", "directB", "firstA", "editB", "lastA"]
    assert inspect_series("E-P2", *paths) == {
        "model": "E-P2",
        "controls": {"size": [48, 32], "orientation": 1, "iso": 200, "exposure": .008, "aperture": 2.8},
        "hashes": dict(zip(names, [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths], strict=True)),
    }
    for change in [{"size": (47, 32)}, {"tags": {274: 8}}, {"settings": {34855: 100}},
                   {"settings": {33434: IFDRational(1, 60)}}, {"settings": {33437: IFDRational(4)}}]:
        write_jpeg(paths[-1], **change)
        with pytest.raises(ValueError, match="^JPEG controls differ$"):
            inspect_series("E-P2", *paths)
    with pytest.raises(ValueError, match="^need separate output files$"):
        inspect_series("E-P2", *paths[:4], paths[0])


def test_reject_unobserved_or_wrong_controls(tmp_path):
    path = tmp_path / "one.jpg"
    for tags, model in [({271: None}, "E-P2"), ({271: "OTHER"}, "E-P2"), ({}, "E-P5"), ({272: ""}, "")]:
        write_jpeg(path, tags=tags)
        with pytest.raises(ValueError, match="^unexpected camera$"):
            jpeg_evidence(path, model)
    for change in [{"settings": {41987: 0}}, {"settings": {40961: 65535}},
                   {"settings": {41987: None}}, {"mode": "L"}]:
        write_jpeg(path, **change)
        with pytest.raises(ValueError, match="^need sRGB and manual white balance$"):
            jpeg_evidence(path, "E-P2")
    for orientation in [0, 9]:
        write_jpeg(path, tags={274: orientation})
        with pytest.raises(ValueError, match="^missing or invalid orientation$"):
            jpeg_evidence(path, "E-P2")
    for setting in [{34855: 0}, {33434: None}, {33437: IFDRational(0, 0)}]:
        write_jpeg(path, settings=setting)
        with pytest.raises(ValueError, match="^missing or invalid exposure control$"):
            jpeg_evidence(path, "E-P2")
    write_jpeg(path)
    path.write_bytes(path.read_bytes()[:-10])
    with pytest.raises(OSError):
        jpeg_evidence(path, "E-P2")
    Image.new("RGB", (48, 32)).save(path, format="PNG")
    with pytest.raises(UnidentifiedImageError):
        jpeg_evidence(path, "E-P2")


def test_integrity(tmp_path):
    files = tmp_path / "source.orf", tmp_path / "source.jpg"
    files[0].write_bytes(b"sensor")
    files[1].write_bytes(b"jpeg")
    before = originals(*files)
    assert before == tuple(hashlib.sha256(x).hexdigest() for x in (b"sensor", b"jpeg"))
    for file in files:
        initial = file.read_bytes()
        file.write_bytes(initial + b"!")
        with pytest.raises(ValueError, match="^original files changed$"):
            compare_edits(before, originals(*files), A, B, A, B, A, 1)
        file.write_bytes(initial)


def test_locked_sequence_and_non_discriminating_control():
    result = compare_edits(FILES, FILES, A, B, A, B, A, 0)
    assert result["patchComparison"] == "within tolerance"
    assert result["maxErrors"] == {"firstA": 0, "editB": 0, "lastA": 0, "repeatA": 0}
    assert 19 < result["separation"] < 21
    assert compare_edits(FILES, FILES, A, B, A, B, A, 8)["patchComparison"] == "within tolerance"
    assert compare_edits(FILES, FILES, A, B, A, B, A, result["separation"] / 2)["patchComparison"] == "inconclusive"
    assert compare_edits(FILES, FILES, A, A, A, B, A, 1)["patchComparison"] == "inconclusive"


@pytest.mark.parametrize(("edits", "bad"), [
    ((B, B, A), {"firstA", "repeatA"}), ((A, A, A), {"editB"}), ((A, B, B), {"lastA", "repeatA"}),
])
def test_wrong_look_or_stale_bank(edits, bad):
    result = compare_edits(FILES, FILES, A, B, *edits, 1)
    assert result["patchComparison"] == "mismatch"
    assert {name for name, value in result["maxErrors"].items() if value > 1} == bad


def test_repeat_drift_can_fail_even_if_both_match_direct():
    result = compare_edits(FILES, FILES, A, B, grey(98), B, grey(102), 1)
    assert result["patchComparison"] == "mismatch"
    assert result["maxErrors"]["firstA"] < 1 < result["maxErrors"]["repeatA"]
    assert result["maxErrors"]["lastA"] < 1
    with pytest.raises(ValueError, match="matching patch IDs"):
        compare_edits(FILES, FILES, A, B, A, {}, A, 0.5)


@pytest.mark.parametrize("limit", [True, -0.1, math.inf, math.nan, "0"])
def test_reject_invalid_tolerances(limit):
    with pytest.raises(ValueError, match="^invalid repeat tolerance$"):
        compare_edits(FILES, FILES, A, B, A, B, A, limit)
