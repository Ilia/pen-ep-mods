import numpy as np
from PIL import Image, ImageDraw, UnidentifiedImageError
import pytest

from registration import interior, measure


BOX = [[0, 0], [16, 0], [16, 16], [0, 16]]


def test_interior_rotated_skew_and_check_point():
    # A 90-degree rotation, plus non-parallel edges. Check the sampled mask
    # against the independently computed corners of the central region.
    quad = [[60, 0], [60, 64], [12, 48], [28, 0]]
    (ys, xs), error = interior(quad, [43, 30], 61, 65)
    assert error == pytest.approx(np.sqrt(13) / 32)
    assert (xs.min(), xs.max(), ys.min(), ys.max()) == (27, 51, 13, 45)
    assert {(51, 15), (49, 45), (27, 39), (33, 13)} <= set(zip(xs, ys))
    assert interior(BOX, [8, 8], 17, 17)[1] == 0
    # Unsigned detector coordinates must not wrap on a leftward edge.
    unsigned = np.array(BOX + [[8, 8]], dtype=np.uint16)
    assert interior(unsigned[:4], unsigned[4], 17, 17)[1] == 0
    assert interior(BOX, [9.99, 8], 17, 17)[1] < .125
    with pytest.raises(ValueError, match="^registration error at least one eighth$"):
        interior(BOX, [10, 8], 17, 17)


def test_bad_geometry():
    for bad in [BOX[:3], BOX + [[1, 2]], [[np.nan, 1], *BOX[1:]]]:
        with pytest.raises(ValueError, match="^need four corners and a check point$"):
            interior(bad, [8, 8], 17, 17)


def test_rotated_cropped_chart_with_unequal_edges(tmp_path):
    image = Image.new("RGB", (110, 140), "white")
    patches = {
        "red": ([(85, 10), (85, 74), (37, 58), (53, 10)], [68, 40], (193, 53, 43)),
        "green": ([(85, 74), (92, 131), (14, 110), (37, 58)], [58, 92], (50, 186, 64)),
    }
    for corners, _, colour in patches.values():
        ImageDraw.Draw(image).polygon(corners, fill=colour)
    path = tmp_path / "crop.jpg"
    image.crop((8, 4, 100, 136)).save(path, quality=100, subsampling=0)
    markers = {k: (np.subtract(q, [8, 4]), np.subtract(c, [8, 4])) for k, (q, c, _) in patches.items()}
    manifest = {key: ("hue", "test") for key in reversed(patches)}
    rows, diagnostics = measure(path, "warp", "warp", manifest, markers)
    assert len(rows) == 2
    for row in rows:
        assert row["rgb"] == pytest.approx(patches[row["id"]][2], abs=2)
        assert row["clipped"] is False
        assert 0 < diagnostics[row["id"]]["centreError"] < 0.125
    for bad in [[-1, 1], [2, 17], [17, 3], [4, -1]]:
        with pytest.raises(ValueError, match="^marker outside image$"):
            interior(BOX, bad, 17, 17)
    for bad in [BOX[::-1], [BOX[i] for i in (0, 1, 3, 2)], [BOX[0], *BOX[:3]]]:
        with pytest.raises(ValueError, match="^mirrored or folded patch$"):
            interior(bad, [8, 8], 17, 17)


def test_jpeg_ids_medians_spread_and_clipping(tmp_path):
    path = tmp_path / "chart.jpg"
    pixels = np.zeros((32, 96, 3), dtype=np.uint8)
    pixels[8:25, 8:25] = [51, 90, 170]
    pixels[8:25, 8:16, 0] = 20
    pixels[:, 32:64] = 255
    Image.fromarray(pixels).save(path, quality=100, subsampling=0)
    manifest = {"p": ("colour", "test"), "w": ("grey", "test"), "b": ("grey", "test")}
    markers = {k: (np.array(BOX) + [x, 8], [x + 8, 16]) for k, x in [("b", 72), ("p", 8), ("w", 40)]}
    patches, stats = measure(path, "A", "A", manifest, markers)
    small = ([[0, 0], [3, 0], [3, 3], [0, 3]], [1.5, 1.5])
    minimum, _ = measure(path, "A", "A", {"p": manifest["p"]}, {"p": small})
    assert minimum[0]["pixels"] == 4
    with Image.open(path) as image:
        data = np.asarray(image)[12:21, 12:21]
    expected = data.std(axis=(0, 1))
    assert patches[0] == {"id": "p", "group": "colour", "split": "test", "pixels": 81,
                          "rgb": np.median(data, axis=(0, 1)).tolist(), "spread": expected.max(), "clipped": False}
    assert stats["p"] == {"centreError": 0, "stdRGB": expected.tolist()}
    for patch, level in zip(patches[1:], [255, 0], strict=True):
        assert patch["rgb"] == [level]*3 and patch["clipped"] is True
    for args in [("", "", manifest, markers), ("A", "B", manifest, markers), ("A", "A", {}, {}),
                 ("A", "A", manifest, {}), ("A", "A", manifest, markers | {"extra": markers["p"]})]:
        with pytest.raises(ValueError, match="^chart or patch IDs differ$"):
            measure(path, *args)
    for bad in [markers["b"], ([[0, 0], [1, 0], [1, 1], [0, 1]], [.5, .5])]:
        with pytest.raises(ValueError, match="^insufficient or overlapping interiors$"):
            measure(path, "A", "A", manifest, markers | {"p": bad})
    Image.new("L", (96, 32)).save(path)
    with pytest.raises(ValueError, match="^expected RGB JPEG$"):
        measure(path, "A", "A", manifest, markers)
    Image.fromarray(pixels).save(path, format="PNG")
    with pytest.raises(UnidentifiedImageError):
        measure(path, "A", "A", manifest, markers)
