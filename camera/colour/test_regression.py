import json
from pathlib import Path

import numpy as np
import pytest
from jsonschema import ValidationError
from skimage.color import deltaE_ciede2000

from chart import lab
from regression import compare, main, read, summarise


ROOT = Path(__file__).parent / "gate"
CONTROL, READING = ROOT / "control.json", ROOT / "reading.json"


@pytest.fixture
def pair():
    return read(CONTROL), read(READING)


def test_colour_math():
    assert deltaE_ciede2000(np.array([50, 2.6772, -79.7751]), np.array([50, 0, -82.7485])) == pytest.approx(2.0425, abs=0.00005)
    samples = lab([[0, 0, 0], [10, 11, 4], [255, 255, 255], [255, 0, 0]])
    np.testing.assert_allclose(samples[0], [0, 0, 0], atol=1e-10)
    np.testing.assert_allclose(samples[2], [100.0000038667, -0.0000166667, 0.0000066667], atol=1e-8)
    np.testing.assert_allclose(samples[3], [53.24079414, 80.0924596, 67.20319652], atol=1e-7)
    np.testing.assert_allclose(samples[1], [2.82409290364, -1.24510468991, 2.56435262338], atol=1e-10)
    # D65 neutral samples on the sRGB knee and either side of the Lab knee.
    grey = [10.31475, 23.5139520336713, 23.531783745165068]
    np.testing.assert_allclose(lab([[v]*3 for v in grey])[:, 0],
                               [2.82804480178163, 7.99990967037037, 8.0090295653265], rtol=0, atol=1e-11)


def test_known_pair_and_order(pair):
    control, run = pair
    actual = compare(control, run)
    red = pytest.approx(86.60823745353731, abs=1e-8)
    grey = pytest.approx(0.9693033556912999, abs=1e-8)
    assert actual == {
        "primary": {"count": 2, "mean": pytest.approx(43.30411873), "p95": red, "max": red,
                    "worstId": "red", "clipped": 2, "passed": True},
        "neutral": {"count": 1, "mean": grey, "p95": grey, "max": grey,
                    "worstId": "grey", "clipped": 0, "passed": True},
    }
    run["patches"].reverse()
    assert compare(control, run) == actual
    run["patches"] = control["reference"]["patches"]
    assert compare(control, run)["primary"]["max"] == 0


def test_p95_boundary_and_tail():
    rows = [(i, str(i), False) for i in reversed(range(20))]
    assert summarise(rows, 19)["p95"] == 19
    assert summarise(rows, 19)["passed"]
    result = summarise(rows + [(60, "outlier", True)], 59.99)
    assert result == {"count": 21, "mean": 250 / 21, "p95": 19, "max": 60,
                      "worstId": "outlier", "clipped": 1, "passed": False}
    assert summarise([(0, "same", False)], 0)["passed"]
    for bad in [True, -1, "0", float("inf")]:
        with pytest.raises(ValueError, match="^invalid group limit$"):
            summarise(rows, bad)


@pytest.mark.parametrize("key,value", [
    ("body", "e-p5"), ("slot", "ART2"), ("variant", "II"), ("repeat", 2), ("path", "raw-edit"),
    ("sceneId", "other"), ("firmwareSha256", "f"*64), ("exclusions", {}), ("runId", "wrong"),
])
def test_frozen_identity(pair, key, value):
    control, run = pair
    run[key] = value
    with pytest.raises(ValueError, match=f"^case differs: {key}$"):
        compare(control, run)


@pytest.mark.parametrize("key,value", [
    ("kind", "emulator"), ("kind", "camera"), ("source", "sd"), ("lookSha256", "e"*64),
    ("colourSpace", "AdobeRGB"), ("serial", "private"), ("repeat", True), ("body", "unknown"),
])
def test_invalid_provenance(pair, key, value):
    control, run = pair
    run[key] = value
    with pytest.raises(ValidationError):
        compare(control, run)


def test_camera_requires_explicit_matched_controls(pair):
    control, run = pair
    run.update(kind="camera", evidence={"settings": "1"*64, "image": "2"*64})
    with pytest.raises(ValueError, match="^case differs: kind$"):
        compare(control, run)
    control["reference"].update(kind="camera", evidence={"settings": "3"*64, "image": "4"*64})
    assert compare(control, run)["neutral"]["passed"]
    with pytest.raises(ValueError, match="^camera image reused$"):
        compare(control, run | {"evidence": control["reference"]["evidence"]})
    for bad in [{"body": "e-p3"}, {"runId": "test-a"}]:
        changed = control["candidate"] | bad
        with pytest.raises(ValueError, match="^invalid candidate identity$"):
            compare(control | {"candidate": changed}, run | {"runId": changed["runId"]})


def test_bad_patches(pair):
    control, run = pair
    rows = run["patches"]
    for extra, error in [({"split": "train"}, "expected only held-out, non-excluded patches"),
                         ({"id": "edge"}, "expected only held-out, non-excluded patches"),
                         ({"id": "blue"}, "duplicate key or patch"), ({"group": "mistake"}, "patch group differs")]:
        with pytest.raises(ValueError, match=f"^{error}$"):
            compare(control, run | {"patches": [rows[0] | extra, *rows[1:]]})
    with pytest.raises(ValueError, match="^patch membership differs$"):
        compare(control, run | {"patches": rows[1:]})
    with pytest.raises(ValueError, match="^group limits differ$"):
        compare(control | {"limits": {}}, run)
    with pytest.raises(ValueError, match="^group limits differ$"):
        compare(control | {"limits": [1, 2]}, run)
    with pytest.raises(ValueError, match="Out of range float"):
        compare(control, run | {"patches": [rows[0] | {"spread": float("nan")}, *rows[1:]]})
    for code in [-1, 256, True, float("nan")]:
        rows[0]["rgb"][0] = code
        with pytest.raises((ValueError, ValidationError)):
            compare(control, run)


def test_exit_codes_and_duplicate_keys(pair, tmp_path, capsys):
    control, run = pair
    assert main(CONTROL, READING) == 0
    assert json.loads(capsys.readouterr().out) == {"kind": "fixture", "runId": "test-b",
        "excluded": 1, "groups": compare(control, run)}
    path = tmp_path / "reading.json"
    run["patches"][0]["rgb"] = [255, 255, 255]
    path.write_text(json.dumps(run))
    assert main(CONTROL, path) == 1
    assert not json.loads(capsys.readouterr().out)["groups"]["neutral"]["passed"]
    path.write_text('{"nested":{"x":1,"x":2}}')
    assert main(CONTROL, path) == 2
    assert capsys.readouterr().err == "invalid evidence: duplicate key or patch\n"
    assert main(path, READING) == 2
    assert main(CONTROL, tmp_path) == 2
    for invalid in [[], {}, run | {"kind": "emulator"}]:
        path.write_text(json.dumps(invalid))
        assert main(CONTROL, path) == 2
