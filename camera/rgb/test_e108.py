import struct

import pytest

from e108 import expected


@pytest.fixture(scope="module")
def main():
    return bytes(0x33A96C) + b"".join(
        struct.pack("<256H", *range(i, i + 256)) for i in range(96))


def test_every_table_and_shared_channel(main):
    # The row is two copies per mode, except for the two RGB triples per variant.
    starts = {0: 2, 2: 2, 4: 2, 6: 2, 8: 6, 14: 2, 16: 6, 22: 2}
    seen = set()
    for row, base in enumerate((0, 24, 48, 72)):
        for first, count in starts.items():
            for second in (0, 1):
                indices = list(range(base + first, base + first + count))
                channels = [indices[second]] * 3 if count == 2 else indices[3:] if second else indices[:3]
                seen.update(channels)
                assert expected(main, row, first, second) == tuple(
                    (0x7E43B98C + 512 * i, tuple(range(i, i + 256))) for i in channels)
    assert seen == set(range(96))


@pytest.mark.parametrize("args", [(4, 0, 0), (-1, 8, 1), (0, 1, 0), (2, 16, 2), (1, 22, -1)])
def test_reject_invalid_indices(main, args):
    with pytest.raises(ValueError) as exc:
        expected(main, *args)
    assert exc.value.args == (args,)


def test_truncated_last_sample(main):
    with pytest.raises(struct.error):
        expected(main[:-1], 3, 22, 1)
    damaged = main[:-2] + b"\xff\xff"
    assert expected(damaged, 3, 22, 1)[2][1][-1] == 65535
