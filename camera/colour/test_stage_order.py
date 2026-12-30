import math

import pytest

from stage_order import _agreement, compare, select_order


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


def test_only_select_with_both_intervals_clear():
    assert _agreement("left", [1.01, 2], 1) == "XY"
    assert _agreement("left", [1, 2], 1) is None
    assert _agreement("right", [-2, -1.01], 1) == "YX"
    assert _agreement("right", [-2, -1], 1) is None
    for bounds in [[-2, -1], [1, 2]]:
        assert _agreement("unresolved", bounds, 0) is None


def test_fixed_scene_resampling_with_unequal_patch_counts(monkeypatch):
    # Isolate the interval from RGB conversion. Each scene contributes one
    # difference i²/100 even though the last scene has 32 times as many patches.
    monkeypatch.setattr("stage_order.errors", lambda reference, prediction: prediction)
    left = {i: dict.fromkeys(range(i+1), 0) for i in reversed(range(32))}
    right = {i: dict.fromkeys(row, i*i/100) for i, row in left.items()}
    report = select_order(left, left, right, 1)
    assert report["bootstrap95"] == pytest.approx([2.264328125, 4.2843828125], abs=1e-8)
    assert report["paired"]["meanDifference"] == pytest.approx(3.255)
    assert report["order"] == "XY"


def test_noncommuting_orders_and_negative_controls():
    # X swaps red and blue, Y halves red. In reverse, Y affects blue instead.
    rgb = [[160, 100, 100], [200, 140, 80], [220, 200, 140], [160, 80, 150], [192, 100, 132]]
    xy = {i: {"p": [b/2, g, r]} for i, (r, g, b) in enumerate(rgb)}
    yx = {i: {"p": [b, g, r/2]} for i, (r, g, b) in enumerate(rgb)}
    report = select_order(xy, xy, yx, .1)
    assert report["order"] == "XY" and report["paired"]["winner"] == "left"
    assert report["bootstrap95"][0] > 10
    assert report["bootstrap95"][1] > report["bootstrap95"][0]
    assert select_order(dict(reversed(xy.items())), xy, yx, .1) == report
    assert select_order(yx, xy, yx, .1)["order"] == "YX"
    assert select_order(xy, xy, xy, 0)["order"] is None
    assert select_order(xy, xy, yx, 100)["order"] is None
    for a, b in [(xy, {}), ({}, yx)]:
        with pytest.raises(ValueError, match="^different selection scenes$"):
            select_order(xy, a, b, .1)
    with pytest.raises(ValueError, match="matching patch IDs"):
        select_order(xy, xy, {**yx, 0: {"other": [0, 0, 0]}}, .1)
