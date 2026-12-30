import math

import pytest

from stage_order import compare


def scenes(*values):
    return {i: {"grey": value} for i, value in enumerate(values)}


def test_equal_scene_weight_and_paired_interval():
    left, right = scenes(1, 2, 3), scenes(3, 5, 7)
    left[0] = {"grey": 0, "skin": 2}
    right[0] = {"skin": 5, "grey": 1}
    # Differences 2, 3, 4. Student t critical value for df=2 is 4.302653.
    result = compare(left, dict(reversed(right.items())), 0.5)
    assert result == {"scenes": 3, "meanDifference": 3,
                      "interval95": pytest.approx([0.5158623, 5.4841377]), "winner": "left"}
    assert compare(right, left, 0.5)["winner"] == "right"
    assert compare(left, right, 0.52)["winner"] == "unresolved"
    assert compare(right, left, 0.52)["winner"] == "unresolved"


def test_weak_or_inconsistent_evidence():
    a, b = scenes(0, 0, 0), scenes(1, 1, 1)
    assert compare(a, b, 1)["winner"] == compare(b, a, 1)["winner"] == "unresolved"
    assert compare(a, a, 0)["winner"] == "unresolved"
    assert compare(a, b, 0)["winner"] == "left"
    assert compare(b, scenes(1, 2, 0), 0)["winner"] == "unresolved"
    assert compare(scenes(1, 2, 4, 3), scenes(3, 5, 8, 8), 0)["interval95"] == pytest.approx([1.44574, 5.55426], abs=1e-5)


@pytest.mark.parametrize("bad", [-0.01, math.inf, math.nan, True, "1"])
def test_invalid_measurement_or_threshold(bad):
    base = scenes(0, 1.2, 2)
    with pytest.raises(ValueError, match="^invalid repeat noise$"):
        compare(base, base, bad)
    with pytest.raises(ValueError, match="^expected finite non-negative patch errors$"):
        compare(base, scenes(0, 1, bad), 0)


def test_missing_data_is_not_a_tie():
    a = scenes(1, 2, 3)
    with pytest.raises(ValueError, match="^need at least three matched scenes$"):
        compare(a, scenes(1, 2, 3, 4), 0)
    with pytest.raises(ValueError, match="^need at least three matched scenes$"):
        compare(scenes(1, 2), scenes(1, 2), 0)
    with pytest.raises(ValueError, match="^different patch sets$"):
        compare(a, {**a, 1: {"red": 2}}, 0)
    with pytest.raises(ValueError, match="^expected finite non-negative patch errors$"):
        compare({**a, 1: {}}, {**a, 1: {}}, 0)
