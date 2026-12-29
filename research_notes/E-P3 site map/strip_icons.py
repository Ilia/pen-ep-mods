"""Original E085 aspect icons in the display engine's 8-bit, format 11 encoding."""
from itertools import groupby
from struct import pack


GLYPHS = {
    "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31],
    "4": [2, 6, 10, 18, 31, 2, 2], "5": [31, 16, 16, 30, 1, 17, 14],
    "6": [6, 8, 16, 30, 17, 17, 14], "9": [14, 17, 17, 15, 1, 2, 12],
    ":": [0, 1, 1, 0, 1, 1, 0],
}
HIGHLIGHT = [47, 50, 51, 55, 56, 57, 59, 60, 61]
ADDRESS = 0x6EA7C800


def pixels(label, active):
    width, height, margin, scale = (64, 48, 6, 3) if active else (50, 38, 5, 2)
    pitch = {5: (9, 11), 4: (10, 13), 3: (12, 15)}[len(label)][active]
    colon = 4 if active else 3
    x = (width - ((len(label) - 1) * pitch + colon)) // 2
    y = (height - 7 * scale) // 2
    image = bytearray(width * height)
    border = 1 + active
    for row in range(margin, height - margin):
        for col in range(3, width - 3):
            edge = min(row - margin, height - 1 - row - margin, col - 3, width - 4 - col)
            image[row * width + col] = 16 if edge < border else HIGHLIGHT[(row - 8) // 4] if active else 4
    for ch in label:
        step = colon if ch == ":" else pitch
        for row, bits in enumerate(GLYPHS[ch]):
            for j in range(step - 1):
                if bits & (1 if ch == ":" else 16 >> (j * 5 // (step - 1))):
                    for t in range(scale):
                        image[(y + row * scale + t) * width + x + j] = 16
        x += step
    return width, height, image


def encode(width, height, image):
    # Five 12-bit tokens in each little-endian word. The low nibble
    # encodes run length minus one; the high byte is a palette index.
    tokens = []
    for colour, run in groupby(image):
        n = len(list(run))
        while n > 0:
            tokens.append(colour * 16 + min(n, 16) - 1)
            n -= 16
    data = bytearray(pack("<I", height - 1 + ((width - 1) << 12) + (11 << 24)))
    for i in range(0, len(tokens), 5):
        data.extend(pack("<Q", sum(v << (k * 12) for k, v in enumerate(tokens[i:i + 5]))))
    return data


def icons(*, grid=False):
    data, directory = bytearray(), bytearray()
    labels = ("5:4", "2:1", "21:9", "65:24")
    entries = [(label, active) for label in labels for active in (False, True)]
    if grid:
        entries.extend((label, None) for label in labels)
    for label, active in entries:
        width, height, image = pixels(label, bool(active))
        if active is None:
            # The Super Control Panel recolours every opaque pixel.
            # Cut the digits out of the rectangle so they stay legible.
            image = bytes(4 if p == 4 else 0 for p in image)
        runs = encode(width, height, image)
        address = ADDRESS + len(data)
        directory.extend(pack("<I", address))
        data.extend(pack("<4H4I", 14, width, height, 8, 0, len(runs), address + 24, 0))
        data.extend(runs)
    if ADDRESS + len(data) > 0x6EA7E000:
        raise ValueError("icons overlap the aspect tables")
    return bytes(data), bytes(directory)
