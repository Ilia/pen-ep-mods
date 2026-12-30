"""Offline RAW Data Edit controls. Matching patch errors alone cannot qualify a camera."""

from hashlib import file_digest, sha256
from math import isfinite

from chart import errors


def originals(orf, jpeg):
    """Take an ordered fingerprint before playback; compare again after every save."""
    fingerprints = []
    for path in (orf, jpeg):
        with path.open("rb") as stream:
            fingerprints.append(file_digest(stream, sha256).hexdigest())
    return tuple(fingerprints)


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
