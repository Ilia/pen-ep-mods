"""Compare two frozen stage hypotheses on independent, matched scene groups."""

import math
from statistics import mean, stdev

import numpy as np
from scipy.stats import t

from chart import errors


def _errors(samples):
    if not samples or any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
                          for x in samples.values()):
        raise ValueError("expected finite non-negative patch errors")
    return mean(samples.values())


def _differences(left, right, repeat_noise):
    if type(repeat_noise) not in (int, float) or not math.isfinite(repeat_noise) or repeat_noise < 0:
        raise ValueError("invalid repeat noise")
    if left.keys() != right.keys() or len(left) < 3:
        raise ValueError("need at least three matched scenes")
    differences = []
    for scene, patches in left.items():
        if patches.keys() != right[scene].keys():
            raise ValueError("different patch sets")
        differences.append(_errors(right[scene]) - _errors(patches))
    return differences


def compare(left, right, repeat_noise):
    """Inputs are scene -> patch -> ΔE00. Positive differences favour the left model.

    Repeated frames from one scene must be aggregated before calling this function.
    Never treat hundreds of neighbouring patches as independent scenes.
    """
    return _paired(_differences(left, right, repeat_noise), repeat_noise)


def _paired(differences, repeat_noise):
    centre = mean(differences)
    count = len(differences)
    margin = float(t.ppf(0.975, count - 1)) * stdev(differences) / math.sqrt(count)
    low, high = centre - margin, centre + margin
    # Require the whole paired 95% interval to clear the frozen noise band.
    winner = "left" if low > repeat_noise else "right" if high < -repeat_noise else "unresolved"
    return {"scenes": count, "meanDifference": centre, "interval95": [low, high], "winner": winner}


def select_order(observed, xy, yx, repeat_noise):
    """Test one predeclared pair of orders on selection scenes, in encoded sRGB.

    Supply frozen predictions for both orders. Test scenes stay outside this
    function. Resample paired scene differences, never individual patches.
    """
    if observed.keys() != xy.keys() or observed.keys() != yx.keys():
        raise ValueError("different selection scenes")
    left = {s: errors(row, xy[s]) for s, row in observed.items()}
    right = {s: errors(row, yx[s]) for s, row in observed.items()}
    # Sorting fixes the sampled distribution even if files arrive in a different order.
    differences = sorted(_differences(left, right, repeat_noise))
    report = _paired(differences, repeat_noise)
    rng = np.random.default_rng(246)
    samples = rng.choice(differences, size=(10000, len(differences)))
    low, high = np.quantile(samples.mean(axis=1), [0.025, 0.975]).tolist()
    bounds = [low, high]
    return {"paired": report, "bootstrap95": bounds, "order": _agreement(report["winner"], bounds, repeat_noise)}


def _agreement(winner, bounds, noise):
    if winner == "left" and bounds[0] > noise:
        return "XY"
    if winner == "right" and bounds[1] < -noise:
        return "YX"
    return None
