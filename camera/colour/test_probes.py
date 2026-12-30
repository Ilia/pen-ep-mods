import numpy as np
import pytest

from chart import mosaic
from probes import targets


def test_sensor_endpoints_and_background_pair():
    a = targets(64, 4064)
    b = targets(64, 4064, sky=True)
    assert a.shape == b.shape == (16, 16, 3)
    assert a.dtype == b.dtype == np.uint16
    np.testing.assert_array_equal(a[:4], b[:4])
    assert b[4:].min(axis=(0, 1)).tolist() == b[4:].max(axis=(0, 1)).tolist() == [864, 2197, 3797]
    assert a[0, 0].tolist() == [64] * 3
    assert a[0, -1].tolist() == [4064] * 3
    assert a[1:4, 15].tolist() == [[4064, 64, 64], [64, 4064, 64], [64, 64, 4064]]
    assert a[4:10, 15].tolist() == [
        [4064, 64, 64], [4064, 4064, 64], [64, 4064, 64],
        [64, 4064, 4064], [64, 64, 4064], [4064, 64, 4064],
    ]
    assert a[4:10, 3].tolist() == [
        [864, 64, 64], [864, 864, 64], [64, 864, 64],
        [64, 864, 864], [64, 64, 864], [864, 64, 864],
    ]
    assert a[10, 14].tolist() == [3797, 1931, 1931]
    assert a[15, 15].tolist() == [4064, 2064, 4064]
    tile = mosaic(targets(0, 4095), "BGGR", 4)
    assert tile[0, -1] == 4095
    assert tile[0, 0] == 0
    assert tile[12, 8] == 546


@pytest.mark.parametrize(("low", "high"), [(-1, 3000), (5, 5), (9, 8), (0, 4096), (False, 8), (0, 2.0)])
def test_bad_sensor_range(low, high):
    with pytest.raises(ValueError, match="^invalid sensor range$"):
        targets(low, high)


def test_exposure_brackets_keep_black_and_clip_before_conversion():
    for ev, mid, top in [(-2, 576, 1024), (-1, 1088, 1984), (0, 2112, 3904),
                         (1, 3904, 3904), (2, 3904, 3904)]:
        a = targets(64, 3904, ev=ev)
        b = targets(64, 3904, ev=ev, sky=True)
        assert a[0, [0, 8, 15], 0].tolist() == [64, mid, top]
        assert a[1, 1].tolist() == [64 + 256 * 2**ev, 64, 64]
        np.testing.assert_array_equal(a[:4], b[:4])
    assert targets(100, 130, ev=2)[10, 1].tolist() == [108, 104, 104]
    for bad in (-3, 3, True, 1.0):
        with pytest.raises(ValueError, match=r"^expected an integer exposure from -2 to \+2$"):
            targets(64, 3904, ev=bad)
