"""Read the E-P3 Cross Process tables from unpacked MAIN, without patching it."""

from struct import unpack_from


def cross_process(main):
    """Return eight columns of (red, green, blue), with 256 codes per channel.

    The stock records are channel-major; the curves are interleaved by column.
    Verify the pointers independently even when two tables have identical bytes.
    """
    records = 0x6E967814 - 0x6E601420
    columns = []
    for column in range(8):
        channels = []
        for channel in range(3):
            pointer, = unpack_from("<I", main, records + 32 * channel + 4 * column)
            row, second = divmod(column, 2)
            index = 18 * row + 8 + 3 * second + channel
            if pointer != 0x6E93C730 + 512 * index:
                raise ValueError((column, channel, pointer))
            channels.append(unpack_from("<256H", main, pointer - 0x6E601420))
        columns.append(tuple(channels))
    return tuple(columns)
