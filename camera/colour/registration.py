"""Measure a chart from identified corner markers and independent check points."""

import numpy as np
from PIL import Image
from skimage.draw import polygon


def interior(corners, check, width, height):
    """Map the central half of one patch with a local bilinear warp.

    Stored JPEG coordinates (x, y), clockwise from the chart's own top left.
    The final point is an observed centre, not an input to the warp.
    """
    points = np.asarray([*corners, check], dtype=float)
    if points.shape != (5, 2) or not np.isfinite(points).all():
        raise ValueError("need four corners and a check point")
    if (points < 0).any() or (points >= [width, height]).any():
        raise ValueError("marker outside image")
    quad = points[:4]
    edges = np.roll(quad, -1, axis=0) - quad
    x, y = edges.T
    if (x * np.roll(y, -1) <= y * np.roll(x, -1)).any():
        raise ValueError("mirrored or folded patch")
    centre = quad.mean(axis=0)
    residual = np.linalg.norm(centre - points[4]) / np.linalg.norm(edges, axis=1).min()
    if residual >= 0.125:
        raise ValueError("registration error at least one eighth")
    # Bilinear weights at (1/4, 1/4), (3/4, 1/4), (3/4, 3/4), (1/4, 3/4).
    inner = np.array([[9, 3, 1, 3], [3, 9, 3, 1], [1, 3, 9, 3], [3, 1, 3, 9]]) @ quad / 16
    return polygon(inner[:, 1], inner[:, 0], shape=(height, width)), float(residual)


def measure(path, chart_id, observed_id, manifest, markers):
    """Read an already colour-managed, encoded sRGB JPEG in stored orientation.

    manifest maps required IDs to (group, split); markers maps the same IDs to
    (four corners, held-out centre). IDs must come from the marker reader.
    """
    if not chart_id or chart_id != observed_id or not manifest or manifest.keys() != markers.keys():
        raise ValueError("chart or patch IDs differ")
    with Image.open(path, formats=["JPEG"]) as image:
        if image.mode != "RGB":
            raise ValueError("expected RGB JPEG")
        pixels = np.asarray(image)
        used = np.zeros(pixels.shape[:2], dtype=bool)
        patches, diagnostics = [], {}
        for key, (group, split) in manifest.items():
            indices, residual = interior(*markers[key], image.width, image.height)
            data = pixels[indices]
            if len(data) < 4 or used[indices].any():
                raise ValueError("insufficient or overlapping interiors")
            used[indices] = True
            spread = data.std(axis=0)
            diagnostics[key] = {"centreError": residual, "stdRGB": spread.tolist()}
            patches.append({"id": key, "group": group, "split": split, "pixels": len(data),
                            "rgb": np.median(data, axis=0).tolist(), "spread": float(spread.max()),
                            "clipped": bool(data.min() == 0 or data.max() == 255)})
    return patches, diagnostics
