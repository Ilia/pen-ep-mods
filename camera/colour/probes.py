"""Deterministic sensor-domain targets for checking the synthetic chart pipeline."""

import numpy as np


def targets(black, white, *, sky=False, ev=0):
    """Return a 16×16 RGB grid of 12-bit codes, including the black pedestal.

    The first four rows repeat in both scenes. These are test signals, not
    scene-referred colours. They do not assume a camera WB or colour matrix.
    """
    if type(black) is not int or type(white) is not int or not 0 <= black < white <= 4095:
        raise ValueError("invalid sensor range")
    if type(ev) is not int or ev not in (-2, -1, 0, 1, 2):
        raise ValueError("expected an integer exposure from -2 to +2")
    ramp = np.arange(16)
    grid = np.zeros((16, 16, 3))
    grid[0] = ramp[:, None]
    for channel in range(3):
        grid[channel + 1, :, channel] = ramp
    if sky:
        grid[4:] = [3, 8, 14]
    else:
        # The rows run through the six hue directions at two strengths.
        for i, axis in enumerate(((1, 0, 0), (1, 1, 0), (0, 1, 0),
                                  (0, 1, 1), (0, 0, 1), (1, 0, 1))):
            grid[4 + i] = ramp[:, None] * axis
            grid[10 + i] = (grid[4 + i] + ramp[:, None]) / 2
    # Scale signal before quantisation, never the black pedestal.
    signal = grid * ((white - black) / 15) * (2 ** ev)
    return np.rint(np.minimum(white, black + signal)).astype(np.uint16)
