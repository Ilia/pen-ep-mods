"""Independent E-P5 tone oracle for traces from the native selector."""

from struct import unpack_from


def expected(main, row, first, second):
    """Return (pointer, samples) for R/G/B after resolving the mode and bypass.

    first is the independently expected branch, not a value read from the guest.
    """
    if row not in range(4) or first not in (0, 2, 4, 6, 8, 14, 16, 22) or second not in (0, 1):
        raise ValueError((row, first, second))
    channels = []
    for channel in range(3):
        offset = 3 * second + channel if first in (8, 16) else second
        pointer = 0x7E43B98C + 512 * (24 * row + first + offset)
        codes = unpack_from("<256H", main, pointer - 0x7E101020)
        channels.append((pointer, codes))
    return tuple(channels)
