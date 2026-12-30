import struct

import pytest

from e085 import cross_process


def fixture():
    data = bytearray(0x366500)
    # Measured addresses of the first samples of each red table.
    reds = [0x6E93D730, 0x6E93DD30, 0x6E93FB30, 0x6E940130,
            0x6E941F30, 0x6E942530, 0x6E944330, 0x6E944930]
    for column, red in enumerate(reds):
        for channel, record in enumerate([0x3663F4, 0x366414, 0x366434]):
            pointer = red + 512 * channel
            struct.pack_into("<I", data, record + 4 * column, pointer)
            codes = [(i + column * 75 + channel * 11) for i in range(256)]
            struct.pack_into("<256H", data, pointer - 0x6E601420, *codes)
    return data


def test_all_samples_and_channel_order():
    result = cross_process(fixture())
    assert len(result) == 8
    for column, channels in enumerate(result):
        assert len(channels) == 3
        for channel, codes in enumerate(channels):
            start = 75 * column + 11 * channel
            assert codes == tuple(range(start, start + 256))


@pytest.mark.parametrize("column,channel", [(0, 0), (1, 2), (7, 1)])
def test_even_a_valid_pointer_to_another_channel_fails(column, channel):
    data = fixture()
    struct.pack_into("<I", data, 0x3663F4 + 32 * channel + 4 * column, 0x6E93DB30)
    with pytest.raises(ValueError) as exc:
        cross_process(data)
    assert exc.value.args == ((column, channel, 0x6E93DB30),)


def test_truncated_pointer():
    with pytest.raises(struct.error):
        cross_process(fixture()[:0x366453])


def test_corrupt_words_are_reported_as_unsigned():
    data = fixture()
    struct.pack_into("<H", data, 0x6E93D730 - 0x6E601420, 0xFFFF)
    assert cross_process(data)[0][0][0] == 65535
    struct.pack_into("<I", data, 0x3663F4, 0xFFFFFFFF)
    with pytest.raises(ValueError) as exc:
        cross_process(data)
    assert exc.value.args == ((0, 0, 4294967295),)
