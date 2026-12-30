"""Version 1 fiducials for the 16 × 16 sensor probes, in stored orientation."""

from cv2 import aruco
import numpy as np
from PIL import Image

from probes import targets
from registration import measure


DICTIONARY = aruco.getPredefinedDictionary(aruco.DICT_5X5_1000)
NODES = 17 * 33
LABELS = tuple(f"{scene}:{ev:+d}" for scene in ("A", "B") for ev in range(-2, 3))


def marked_targets(black, white, *, sky=False, ev=0):
    """Return the absolute RGB grid for chart.mosaic, one cell per marker bit."""
    colours = targets(black, white, sky=sky, ev=ev)
    grid = np.full((397, 397, 3), white, dtype=np.uint16)
    grid[6:390, 6:390] = colours.repeat(24, axis=0).repeat(24, axis=1)
    # Even columns are corners. Odd columns are independent edge midpoints.
    positions = [(6 + 24 * y, 6 + 12 * x) for y in range(17) for x in range(33)]
    label = LABELS.index(f"{'B' if sky else 'A'}:{ev:+d}")
    for code, (y, x) in [*enumerate(positions), (NODES + label, (18, 6))]:
        grid[y-4:y+5, x-4:x+5] = white
        bits = aruco.generateImageMarker(DICTIONARY, code, 7)
        grid[y-3:y+4, x-3:x+4] = np.where(bits, white, black)[:, :, None]
    return grid


def locate(path):
    """Decode the scene and exposure and return observed (x, y) in marker order."""
    with Image.open(path, formats=["JPEG"]) as image:
        quads, ids, _ = aruco.ArucoDetector(DICTIONARY).detectMarkers(np.asarray(image.convert("L")))
    if len(quads) != NODES + 1:
        raise ValueError("wrong marker count")
    order = ids.ravel().argsort()
    codes = ids.ravel()[order]
    if not np.array_equal(codes[:-1], np.arange(NODES)) or codes[-1] not in range(NODES, NODES + len(LABELS)):
        raise ValueError("duplicate or unknown marker")
    centres = np.asarray(quads).reshape(-1, 4, 2).mean(axis=1)[order]
    return LABELS[codes[-1] - NODES], centres


def check_edge(a, b, check):
    """A misplaced check point must fail even if an opposite error cancels it."""
    if np.linalg.norm(2 * check - a - b) >= np.linalg.norm(b - a) / 4:
        raise ValueError("misplaced edge marker")


def cells(centres):
    nodes = centres[:-1].reshape(17, 33, 2)
    check_edge(nodes[0, 0], nodes[1, 0], centres[-1])
    for row in nodes:
        for x in range(0, 32, 2):
            check_edge(row[x], row[x+2], row[x+1])
    markers = {}
    for y in range(16):
        top, bottom = nodes[y:y+2]
        for x in range(0, 32, 2):
            corners = [top[x], top[x+2], bottom[x+2], bottom[x]]
            check = (top[x+1] + bottom[x+1]) / 2
            markers[f"r{y:02}c{x//2:02}"] = (corners, check)
    return markers


def read_chart(path, expected, manifest):
    observed, centres = locate(path)
    return measure(path, expected, observed, manifest, cells(centres))
