import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError
import pytest

from markers import cells, check_edge, locate, marked_targets, read_chart
from probes import targets


# mutmut forks after the clean run. A child cannot reuse OpenCV's worker pool.
@pytest.fixture(scope="module", autouse=True)
def single_thread():
    cv2.setNumThreads(1)


MANIFEST = {f"r{y:02}c{x:02}": ("ramp", "test") for y in range(16) for x in range(16)}


def jpeg(path, grid):
    pixels = grid.astype(np.uint8).repeat(5, axis=0).repeat(5, axis=1)
    Image.fromarray(pixels).save(path, quality=96, subsampling=0)


def test_grid():
    grid = marked_targets(64, 4064)
    assert grid.dtype == np.uint16 and grid.shape == (397, 397, 3)
    np.testing.assert_array_equal(grid[18:390:24, 18:390:24], targets(64, 4064))
    assert grid.min() == 64 and grid.max() == 4064
    assert np.all(grid[:2] == 4064) and np.all(grid[:, -2:] == 4064)
    # First marker: one light cell around a seven-cell black frame.
    assert np.all(grid[2:11, 2] == 4064) and np.all(grid[2:11, 10] == 4064)
    assert np.all(grid[2, 2:11] == 4064) and np.all(grid[10, 2:11] == 4064)
    assert np.all(grid[3:10, 3] == 64) and np.all(grid[3:10, 9] == 64)
    assert np.all(grid[3, 3:10] == 64) and np.all(grid[9, 3:10] == 64)
    # One cell outside each side of an interior marker stays chart colour.
    np.testing.assert_array_equal(grid[[25, 35, 30, 30], [30, 30, 25, 35]],
                                  targets(64, 4064)[[0, 1, 1, 1], [1, 1, 0, 1]])
    np.testing.assert_equal(grid[6:390, 6:390].reshape(16, 24, 16, 24, 3)[:, 6:18, :, 6:18],
                            np.broadcast_to(targets(64, 4064)[:, None, :, None], (16, 12, 16, 12, 3)))


def test_unrecognised_label_and_no_marker(tmp_path):
    path = tmp_path / "unknown.jpg"
    grid = marked_targets(0, 255)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_1000)
    for code in (560, 571):
        grid[15:22, 3:10] = cv2.aruco.generateImageMarker(dictionary, code, 7)[:, :, None]
        jpeg(path, grid)
        with pytest.raises(ValueError, match="^duplicate or unknown marker$"):
            locate(path)
    Image.new("RGB", (100, 100)).save(path)
    with pytest.raises(ValueError, match="^wrong marker count$"):
        locate(path)
    Image.new("RGB", (100, 100)).save(path, format="PNG")
    with pytest.raises(UnidentifiedImageError):
        locate(path)


def test_detector_sees_luminance_not_swapped_red_and_blue(tmp_path, monkeypatch):
    path = tmp_path / "red.jpg"
    Image.new("RGB", (16, 16), (255, 0, 0)).save(path, quality=100)

    class Detector:
        def detectMarkers(self, plane):
            assert plane.shape == (16, 16)
            assert plane.mean() == pytest.approx(76, abs=1)
            return [], None, []

    monkeypatch.setattr(cv2.aruco, "ArucoDetector", lambda dictionary: Detector())
    with pytest.raises(ValueError, match="wrong marker count"):
        locate(path)


@pytest.mark.parametrize("sky,ev,expected", [(False, -2, "A:-2"), (True, 2, "B:+2")])
def test_read_distorted_rotated_chart(tmp_path, sky, ev, expected):
    path = tmp_path / "warp.jpg"
    grid = marked_targets(8, 244, sky=sky, ev=ev)
    pixels = grid.astype(np.uint8).repeat(6, axis=0).repeat(6, axis=1)
    transform = np.array([[.95, .015, 5], [.012, .97, 1], [.000006, .000003, 1]])
    warped = cv2.warpPerspective(pixels, transform, (2382, 2382))
    Image.fromarray(np.rot90(warped[4:, 6:])).save(path, quality=94)
    rows, diagnostics = read_chart(path, expected, MANIFEST)
    assert list(diagnostics) == list(MANIFEST)
    assert max(row["centreError"] for row in diagnostics.values()) < .025
    assert min(row["pixels"] for row in rows) > 3500
    reference = targets(8, 244, sky=sky, ev=ev).reshape(-1, 3)
    np.testing.assert_allclose([r["rgb"] for r in rows], reference, atol=3)


def test_identity_and_detection_failures(tmp_path):
    path = tmp_path / "chart.jpg"
    grid = marked_targets(0, 255)
    jpeg(path, grid)
    label, points = locate(path)
    assert label == "A:+0"
    np.testing.assert_allclose(points[0], [32, 32], atol=.6)
    np.testing.assert_allclose(points[-1], [32, 92], atol=.6)
    with pytest.raises(ValueError, match="chart or patch IDs differ"):
        read_chart(path, "B:+0", MANIFEST)
    points[-1] = points[1]
    with pytest.raises(ValueError, match="misplaced edge marker"):
        cells(points)
    grid[2:11, 2:11] = grid[2:11, 14:23]
    jpeg(path, grid)
    with pytest.raises(ValueError, match="^duplicate or unknown marker$"):
        locate(path)
    grid[:12] = 255
    jpeg(path, grid)
    with pytest.raises(ValueError, match="^wrong marker count$"):
        locate(path)


def test_edge_bound_and_last_midpoint():
    a = np.array([2, 3])
    b = np.array([2, 19])
    check_edge(a, b, np.array([3.99, 11]))
    with pytest.raises(ValueError, match="^misplaced edge marker$"):
        check_edge(a, b, np.array([4, 11]))
    points = np.array([(x * 10, y * 20) for y in range(17) for x in range(33)] + [(0, 10)])
    points[-3, 1] += 2
    corners, centre = cells(points)["r15c15"]
    np.testing.assert_equal(corners, np.array([[300, 300], [320, 300], [320, 320], [300, 320]]))
    np.testing.assert_equal(centre, [310, 311])
    points[-3, 1] += 1
    with pytest.raises(ValueError, match="misplaced edge marker"):
        cells(points)
    points[-3, 1] -= 3
    points[-5, 1] += 3
    with pytest.raises(ValueError, match="misplaced edge marker"):
        cells(points)
