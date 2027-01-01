"""Measure one probe or restoration against the same ART slot's own control."""

from math import isfinite

from chart import lab
from regression import compare, patches


def _luma(rgb):
    """Encoded Rec.709 luma, in 8-bit code units, not scene-linear luminance."""
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _bins(levels, rows):
    if levels.keys() != rows.keys() or any(type(v) is not int or v < 0 for v in levels.values()):
        raise ValueError("need one non-negative RAW bin per patch")


def response(control, reading, before_bins, after_bins, floor):
    """Compare one held-out repeat. Limits are the frozen same-slot noise envelope.

    Supply independent RAW bin assignments for the two images. Only the luma
    ratios omit clipped or dark controls. All patches remain in the colour gate.
    """
    ref = control["reference"]
    if ref["firmwareSha256"] != reading["firmwareSha256"] or not ref["slot"].startswith("ART"):
        raise ValueError("need one build and ART slot")
    if type(floor) not in (int, float) or not isfinite(floor) or floor < 0:
        raise ValueError("invalid luma floor")
    groups = compare(control, reading)
    left, right = patches(ref), patches(reading)
    _bins(before_bins, left)
    _bins(after_bins, right)
    if before_bins != after_bins:
        raise ValueError("RAW exposure bins differ")
    ratios, shifts = {}, {}
    for key, row in left.items():
        other = right[key]
        a, b = lab([row["rgb"], other["rgb"]])
        shifts[key] = (b - a).tolist()
        y = _luma(row["rgb"])
        if y > floor and not row["clipped"] and not other["clipped"]:
            ratios[key] = _luma(other["rgb"]) / y
    return {"groups": groups, "ratios": ratios, "deltaLab": shifts,
            "outsideNoise": any(not g["passed"] for g in groups.values())}


def classify(outside_noise, accepted, routed):
    """Interpret a deliberately visible probe with independent file and table evidence.

    None means the stage was unobserved. Routing alone cannot prove rendering.
    """
    if accepted is True and routed is True and outside_noise is True:
        return "applied"
    if accepted is True and routed is False and outside_noise is False:
        return "accepted but ignored"
    if accepted is False and routed is False and outside_noise is False:
        return "fallback"
    return "unknown"
