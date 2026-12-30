import hashlib
import math

import pytest

from raw_edit import compare_edits, originals


def grey(code):
    return {"grey": [code] * 3, "black": [0, 0, 0]}


A, B = grey(100), grey(40)
FILES = ("same source", "same JPEG")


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
