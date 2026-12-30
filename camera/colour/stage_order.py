"""Compare two frozen stage hypotheses on independent, matched scene groups."""

import math
from statistics import mean, stdev

from scipy.stats import t


def _errors(samples):
    if not samples or any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
                          for x in samples.values()):
        raise ValueError("expected finite non-negative patch errors")
    return mean(samples.values())


def compare(left, right, repeat_noise):
    """Inputs are scene -> patch -> ΔE00. Positive differences favour the left model.

    Repeated frames from one scene must be aggregated before calling this function.
    Never treat hundreds of neighbouring patches as independent scenes.
    """
    if type(repeat_noise) not in (int, float) or not math.isfinite(repeat_noise) or repeat_noise < 0:
        raise ValueError("invalid repeat noise")
    if left.keys() != right.keys() or len(left) < 3:
        raise ValueError("need at least three matched scenes")
    differences = []
    for scene, patches in left.items():
        if patches.keys() != right[scene].keys():
            raise ValueError("different patch sets")
        differences.append(_errors(right[scene]) - _errors(patches))

    centre = mean(differences)
    count = len(differences)
    margin = float(t.ppf(0.975, count - 1)) * stdev(differences) / math.sqrt(count)
    low, high = centre - margin, centre + margin
    # Require the whole paired 95% interval to clear the frozen noise band.
    winner = "left" if low > repeat_noise else "right" if high < -repeat_noise else "unresolved"
    return {"scenes": count, "meanDifference": centre, "interval95": [low, high], "winner": winner}
