"""Offline RAW Data Edit controls. Matching patch errors alone cannot qualify a camera."""

from hashlib import file_digest, sha256
from io import BytesIO
from math import isfinite

from PIL import Image
from PIL.TiffImagePlugin import IFDRational

from chart import errors


def originals(orf, jpeg):
    """Take an ordered fingerprint before playback; compare again after every save."""
    fingerprints = []
    for path in (orf, jpeg):
        with path.open("rb") as stream:
            fingerprints.append(file_digest(stream, sha256).hexdigest())
    return tuple(fingerprints)


def jpeg_evidence(path, model):
    """Decode the main JPEG and retain only the controls needed for matching."""
    data = path.read_bytes()
    with Image.open(BytesIO(data), formats=["JPEG"]) as image:
        image.load()
        tags = image.getexif()
        exif = tags.get_ifd(0x8769)
        make = tags.get(271)
        if not model or tags.get(272) != model or not isinstance(make, str) or not make.startswith("OLYMPUS"):
            raise ValueError("unexpected camera")
        if image.mode != "RGB" or exif.get(40961) != 1 or exif.get(41987) != 1:
            raise ValueError("need sRGB and manual white balance")
        controls = {"size": list(image.size), "orientation": tags.get(274),
                    "iso": exif.get(34855), "exposure": exif.get(33434), "aperture": exif.get(33437)}
        if controls["orientation"] not in range(1, 9):
            raise ValueError("missing or invalid orientation")
        for key in ("iso", "exposure", "aperture"):
            value = controls[key]
            if not isinstance(value, (int, IFDRational)) or not isfinite(value) or value <= 0:
                raise ValueError("missing or invalid exposure control")
            controls[key] = float(value)
    return {"sha256": sha256(data).hexdigest(), "controls": controls}


def inspect_series(model, direct_a, direct_b, first_a, edit_b, last_a):
    """Reject missing or changed JPEG controls before comparing patch colours."""
    paths = {"directA": direct_a, "directB": direct_b, "firstA": first_a, "editB": edit_b, "lastA": last_a}
    if len({path.resolve() for path in paths.values()}) != len(paths):
        raise ValueError("need separate output files")
    evidence = {name: jpeg_evidence(path, model) for name, path in paths.items()}
    controls = evidence["directA"]["controls"]
    if any(row["controls"] != controls for row in evidence.values()):
        raise ValueError("JPEG controls differ")
    return {"model": model, "controls": controls, "hashes": {k: row["sha256"] for k, row in evidence.items()}}


def compare_edits(before, after, direct_a, direct_b, first_a, edit_b, last_a, tolerance):
    """Check matched patch measurements from a single locked A → B → A series.

    A and B must differ at a patch by more than two error bands. Report maximum
    errors, so an unaffected chart region cannot hide a stale or missing effect.
    """
    if before != after:
        raise ValueError("original files changed")
    if type(tolerance) not in (float, int) or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid repeat tolerance")
    separation = max(errors(direct_a, direct_b).values())
    checks = {
        "firstA": max(errors(direct_a, first_a).values()),
        "editB": max(errors(direct_b, edit_b).values()),
        "lastA": max(errors(direct_a, last_a).values()),
        "repeatA": max(errors(first_a, last_a).values()),
    }
    if separation <= 2 * tolerance:
        verdict = "inconclusive"
    elif max(checks.values()) > tolerance:
        verdict = "mismatch"
    else:
        verdict = "within tolerance"
    return {"separation": separation, "maxErrors": checks, "patchComparison": verdict}
