"""Offline PEN chart primitives. The input grid is already in the destination domain."""

import numpy as np
from PIL import Image
from skimage.color import deltaE_ciede2000, rgb2lab


def mosaic(grid, cfa, pitch):
    """Expand a grid of absolute, black-inclusive 12-bit RGB codes into Bayer cells.

    The caller supplies the phase at the chart origin, not the sensor origin.
    This returns a tile for the active area, not an ORF or a colour conversion.
    """
    if cfa not in ("RGGB", "BGGR", "GRBG", "GBRG"):
        raise ValueError("unknown Bayer pattern")
    if type(pitch) is not int or pitch < 2 or pitch % 2:
        raise ValueError("pitch must contain whole Bayer cells")
    codes = np.asarray(grid)
    if codes.ndim != 3 or codes.shape[-1] != 3 or not codes.size or codes.dtype.kind not in "iu":
        raise ValueError("expected a non-empty grid of integer RGB triples")
    if codes.min() < 0 or codes.max() > 4095:
        raise ValueError("sensor code outside 12 bits")
    h, w, _ = codes.shape
    cells = codes[:, :, ["RGB".index(c) for c in cfa]].reshape(h, w, 2, 2)
    tiles = np.tile(cells, (pitch // 2, pitch // 2))
    return tiles.transpose(0, 2, 1, 3).reshape(h * pitch, w * pitch)


def sample(path, boxes):
    """Read the central half of each registered patch, in stored JPEG coordinates."""
    with Image.open(path, formats=["JPEG"]) as image:
        if image.mode != "RGB" or not boxes:
            raise ValueError("need an RGB JPEG and registered patches")
        pixels = np.asarray(image)
        result = {}
        for key, (x, y, size) in boxes.items():
            if size < 4 or size % 4 or min(x, y) < 0 or x + size > image.width or y + size > image.height:
                raise ValueError("invalid patch bounds")
            pad = size // 4
            interior = pixels[y + pad:y + size - pad, x + pad:x + size - pad]
            result[key] = np.median(interior, axis=(0, 1)).tolist()
        return result


def errors(reference, measured):
    """Per-patch ΔE00. Both sets must be registered, encoded sRGB (D65)."""
    if not reference or reference.keys() != measured.keys():
        raise ValueError("need matching patch IDs")
    rgb = np.asarray([[row[k] for k in reference] for row in (reference, measured)])
    if rgb.shape != (2, len(reference), 3) or rgb.dtype.kind not in "iuf":
        raise ValueError("expected numeric RGB triples")
    if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 255:
        raise ValueError("invalid sRGB code")
    lab = rgb2lab(rgb / 255)
    return dict(zip(reference, deltaE_ciede2000(*lab).tolist(), strict=True))
