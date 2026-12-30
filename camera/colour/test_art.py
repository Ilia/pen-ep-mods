from itertools import product
from pathlib import Path

import pytest

from art import classify, response
from regression import read


@pytest.fixture
def pair():
    root = Path(__file__).parent / "gate"
    control, reading = read(root / "control.json"), read(root / "reading.json")
    ref = control["reference"]
    control["candidate"]["firmwareSha256"] = reading["firmwareSha256"] = ref["firmwareSha256"]
    for run in (ref, reading):
        run.update(body="e-pl8", slot="ART11")
        for patch in run["patches"]:
            patch.update(rgb=[100, 100, 100], clipped=False)
    control["limits"] = {"primary": 0.2, "neutral": 0.2}
    return control, reading


BINS = {"red": 0, "grey": 8, "blue": 11}


def test_own_control_ignores_another_slots_brightness(pair):
    control, reading = pair
    for slot, level in [("ART11", 100), ("ART12", 180)]:
        ref = control["reference"]
        ref["slot"] = reading["slot"] = slot
        ref.update(source="sd", lookSha256="1"*64)
        reading.update(source="sd", lookSha256="2"*64)
        control["candidate"]["lookSha256"] = reading["lookSha256"]
        for patch in ref["patches"]:
            patch["rgb"] = [level]*3
        for patch in reading["patches"]:
            patch["rgb"] = [level / 2]*3
        result = response(control, reading, BINS, BINS, 0)
        assert result["ratios"] == {k: 0.5 for k in BINS}
        assert result["outsideNoise"] is True
        assert result["groups"]["neutral"]["passed"] is False
        assert result["deltaLab"]["blue"][0] < -15


def test_colour_shift_clipping_and_noise_floor(pair):
    control, reading = pair
    red, blue, grey = control["reference"]["patches"]
    red.update(rgb=[100, 0, 0])
    blue.update(clipped=True)
    reading["patches"][0].update(clipped=True)
    reading["patches"][2].update(rgb=[0, 40, 30])
    result = response(control, reading, BINS, BINS, 0)
    assert result["ratios"] == {"red": pytest.approx((40 * .7152 + 30 * .0722) / 21.26)}
    assert result["deltaLab"]["red"][1] < -50
    assert result["deltaLab"]["grey"] == [0, 0, 0]
    assert result["outsideNoise"] is True
    assert response(control, reading, BINS, BINS, 0.2126 * 100)["ratios"] == {}


def test_incompatible_exposures_or_controls(pair):
    control, reading = pair
    for key, value in [("slot", "ART12"), ("variant", "II"), ("settingsSha256", "e"*64)]:
        with pytest.raises(ValueError, match=f"case differs: {key}"):
            response(control, reading | {key: value}, BINS, BINS, 0)
    with pytest.raises(ValueError, match="^need one build and ART slot$"):
        response(control, reading | {"firmwareSha256": "a"*63+"b"}, BINS, BINS, 0)
    for floor in [-1, True, float("inf"), float("nan"), "1"]:
        with pytest.raises(ValueError, match="^invalid luma floor$"):
            response(control, reading, BINS, BINS, floor)
    for bad in [{}, BINS | {"red": -1}, BINS | {"red": False}, BINS | {"red": 0.5}]:
        for a, b in [(bad, BINS), (BINS, bad)]:
            with pytest.raises(ValueError, match="^need one non-negative RAW bin per patch$"):
                response(control, reading, a, b, 0)
    with pytest.raises(ValueError, match="^RAW exposure bins differ$"):
        response(control, reading, BINS, BINS | {"red": 1}, 0)
    control["reference"]["slot"] = reading["slot"] = "Natural"
    with pytest.raises(ValueError, match="^need one build and ART slot$"):
        response(control, reading, BINS, BINS, 0)


def test_ignored_wheel_and_stale_bank_after_removal(pair):
    control, reading = pair
    quiet = response(control, reading, BINS, BINS, 0.5)
    assert quiet["outsideNoise"] is False
    assert classify(quiet["outsideNoise"], True, False) == "accepted but ignored"
    assert classify(quiet["outsideNoise"], False, False) == "fallback"
    reading["patches"][0]["rgb"] = [50]*3
    stale = response(control, reading, BINS, BINS, 0)
    assert stale["outsideNoise"] is True
    assert classify(stale["outsideNoise"], False, True) == "unknown"


def test_no_verdict_from_routing_or_pixel_change_alone():
    supported = {(True, True, True): "applied", (False, True, False): "accepted but ignored",
                 (False, False, False): "fallback"}
    for case in product([True, False, None], repeat=3):
        assert classify(*case) == supported.get(case, "unknown")
