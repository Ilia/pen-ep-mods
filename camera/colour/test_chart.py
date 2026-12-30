import numpy as np
import pytest
from PIL import Image, UnidentifiedImageError

from chart import errors, mosaic, sample


@pytest.mark.parametrize(("pattern", "expected"), [
    ("RGGB", [[0, 14], [14, 4095]]), ("BGGR", [[4095, 14], [14, 0]]),
    ("GRBG", [[14, 0], [4095, 14]]), ("GBRG", [[14, 4095], [0, 14]]),
])
def test_phase(pattern, expected):
    assert mosaic([[[0, 14, 4095]]], pattern, 2).tolist() == expected


def test_patch_coordinates_and_repeated_cells():
    grid = np.arange(18, dtype=np.uint16).reshape(2, 3, 3)
    tile = mosaic(grid, "RGGB", 6)
    assert tile.shape == (12, 18)
    for y, x in np.ndindex(12, 18):
        assert tile[y, x] == grid[y // 6, x // 6, y % 2 + x % 2]


def test_reject_unknown_phase_partial_cells_and_bad_codes():
    with pytest.raises(ValueError, match="^unknown Bayer pattern$"):
        mosaic([[[1, 2, 3]]], "RGBG", 2)
    for pitch in [0, 1, 3, 4.0, False]:
        with pytest.raises(ValueError, match="^pitch must contain whole Bayer cells$"):
            mosaic([[[1, 2, 3]]], "RGGB", pitch)
    for grid in [[], np.zeros((0, 2, 3), int), [[1, 2, 3]], [[[1, 2]]], [[[1.0, 2, 3]]]]:
        with pytest.raises(ValueError, match="^expected a non-empty grid of integer RGB triples$"):
            mosaic(grid, "RGGB", 2)
    for code in [-1, 4096]:
        with pytest.raises(ValueError, match="^sensor code outside 12 bits$"):
            mosaic([[[0, code, 1024]]], "RGGB", 2)


def test_registered_interiors_and_bounds(tmp_path):
    path = tmp_path / "chart.jpg"
    pixels = np.zeros((32, 64, 3), np.uint8)
    pixels[8:24, 8:24] = [220, 20, 25]
    pixels[8:24, 40:56] = [10, 70, 200]
    Image.fromarray(pixels).save(path, quality=100, subsampling=0)
    values = sample(path, {"red": (0, 0, 32), "blue": (32, 0, 32)})
    assert values["red"] == pytest.approx([220, 20, 25], abs=2)
    assert values["blue"] == pytest.approx([10, 70, 200], abs=2)
    assert sample(path, {"dark": (60, 28, 4)}) == {"dark": [0, 0, 0]}
    for box in [(-1, 0, 4), (0, -1, 4), (0, 0, 0), (0, 0, 6), (33, 0, 32), (0, 1, 32)]:
        with pytest.raises(ValueError, match="^invalid patch bounds$"):
            sample(path, {"bad": box})
    with pytest.raises(ValueError, match="^need an RGB JPEG and registered patches$"):
        sample(path, {})
    Image.new("L", (4, 4)).save(path)
    with pytest.raises(ValueError, match="^need an RGB JPEG and registered patches$"):
        sample(path, {"grey": (0, 0, 4)})


def test_off_centre_patch_on_a_gradient_and_wrong_container(tmp_path):
    path = tmp_path / "gradient.jpg"
    y, x = np.indices((64, 64))
    pixels = np.stack([3 * x, 3 * y, x + y], axis=-1).astype(np.uint8)
    image = Image.fromarray(pixels)
    image.save(path, quality=100, subsampling=0)
    boxes = {"offset": (24, 8, 20)}
    # The centre is halfway between columns 33 and 34 and rows 17 and 18.
    assert sample(path, boxes)["offset"] == pytest.approx([100.5, 52.5, 51], abs=1)
    image.save(path, format="PNG")
    with pytest.raises(UnidentifiedImageError):
        sample(path, boxes)


def test_smallest_patch_excludes_its_border(tmp_path):
    path = tmp_path / "border.jpg"
    pixels = np.zeros((4, 4, 3), np.uint8)
    pixels[1:3, 1:3] = 240
    Image.fromarray(pixels).save(path, quality=100, subsampling=0)
    assert sample(path, {"white": (0, 0, 4)})["white"] == pytest.approx([240] * 3, abs=2)


def test_incomplete_metric_output_cannot_silently_drop_a_patch(monkeypatch):
    pair = {"black": [0] * 3, "white": [255] * 3}
    monkeypatch.setattr("chart.deltaE_ciede2000", lambda a, b: np.array([0.0]))
    with pytest.raises(ValueError, match="shorter"):
        errors(pair, pair)


def test_patch_order_and_known_delta_e():
    ref = {"neutral": [121.5] * 3, "primary": [255, 0, 0], "white": [255] * 3}
    reading = {"white": [0] * 3, "primary": [0, 255, 0], "neutral": [121.5] * 3}
    assert errors(ref, reading) == pytest.approx({"neutral": 0, "primary": 86.608, "white": 100}, abs=0.002)
    for a, b in [({}, {}), (ref, {"extra": [0] * 3})]:
        with pytest.raises(ValueError, match="^need matching patch IDs$"):
            errors(a, b)
    for v in [[1, 2], ["0"] * 3, [True] * 3]:
        with pytest.raises(ValueError, match="^expected numeric RGB triples$"):
            errors({"x": v}, {"x": v})
    for code in [-1, 256, float("nan"), float("inf")]:
        with pytest.raises(ValueError, match="^invalid sRGB code$"):
            errors({"x": [0] * 3}, {"x": [code] * 3})
