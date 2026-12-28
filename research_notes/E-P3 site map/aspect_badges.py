"""Compose the four added E085 aspect badges from the camera's own bitmaps."""
from hashlib import sha256
from struct import pack, unpack_from

import strip
from strip_icons import encode

# Between the combined overlay and the Custom Menu. The old 6 KiB slot
# cannot hold both sizes with their antialiased edges and the four masks.
START, LIMIT = 0x6EA6E000, 0x6EA71000
LABELS = ("5:4", "2:1", "21:9", "65:24")


def bitmap(resources, number):
    """Stock format 3 packs six 10-bit runs into each 64-bit word."""
    address, = unpack_from("<I", resources, 0x22F8C + 4 * number)
    _, w, h, _, _, length, ptr, _ = unpack_from("<4H4I", resources, address - strip.DIRECTORY)
    start = ptr - strip.DIRECTORY
    pixels = bytearray()
    runs = resources[start + 4:start + length]
    for at in range(0, len(runs), 8):
        word = int.from_bytes(runs[at:at + 8], "little")
        for _ in range(6):
            pixels.extend([word >> 2 & 255] * (1 + (word & 3)))
            word >>= 10
    return [pixels[i:i + w] for i in range(0, w * h, w)]


def five(three, large):
    # The stock aspect set has no 5. Keep the bowl of the 3 and replace
    # only its top with a flat cap and left stem of the same weight.
    cap, stem, join = (3, 4, 9) if large else (2, 3, 7)
    for y, row in enumerate(three[:join + 2]):
        if y < join:
            row[:] = row[:1] * len(row)
        end = len(row) - 1 if y < cap else 1 + stem
        row[1:end] = bytes([16]) * (end - 1)
    return three


def narrow(glyph, width):
    # Only 65:24 needs narrower digits. Preserve both edges and the
    # baseline, including the edge pixels in the camera's palette.
    cols = [round(i * (len(glyph[0]) - 1) / (width - 1)) for i in range(width)]
    return [bytes(row[i] for i in cols) for row in glyph]


def compose(stock, large):
    # Coordinates refer to the two independently drawn stock sizes.
    top, bottom = (14, 35) if large else (11, 28)

    def cut(key, small, big):
        left, right = big if large else small
        return [row[left:right] for row in stock[key][top:bottom]]

    one = cut("16:9", (6, 13), (8, 17))
    two = cut("3:2", (30, 39), (38, 50))
    four = cut("3:4", (29, 40), (37, 50))
    digit5 = five(cut("3:2", (10, 20), (13, 26)), large)
    six = cut("6:6", (10, 20), (13, 26))

    def replace(template, mid, xs, glyphs, both=False):
        # Preserve the original colon and the frame, including the shadow.
        image = [row[:] for row in stock[template]]
        for i, row in enumerate(image[top:bottom]):
            row[5:mid - 2] = row[5:6] * (mid - 7)
            if both:
                row[mid + 2:-5] = row[5:6] * (len(row) - mid - 7)
            for x, glyph in zip(xs, glyphs, strict=True):
                row[x:x + len(glyph[i])] = glyph[i]
        return b"".join(image)

    centre = 32 if large else 25
    wide = [narrow(g, 11 if large else 8) for g in (six, digit5, two, four)]
    return {
        "5:4": replace("3:4", centre, (13,) if large else (10,), [digit5]),
        "2:1": replace("3:2", centre, (14, 39) if large else (10, 31), [two, one], both=True),
        "21:9": replace("16:9", 37 if large else 29, (9, 23) if large else (6, 17), [two, one]),
        "65:24": replace("6:6", centre, (6, 18, 35, 47) if large else (5, 14, 28, 37), wide, both=True),
    }


def icons(resources, *, grid=True):
    if sha256(resources).hexdigest() != "2accfc18a91a719216947f74263e14bc7be2d979dca598fbff0e9f4da1159543":
        raise ValueError("expected stock E085 language block")
    donors = [(0, "16:9"), (2, "3:2"), (3, "6:6"), (4, "3:4")]
    normal, active = [
        compose({name: bitmap(resources, first + i) for i, name in donors}, large)
        for first, large in [(477, False), (472, True)]
    ]
    entries = [(n, g) for n in LABELS for g in (normal, active)]
    if grid:
        masks = {name: bytes(p if p in (4, 5, 6) else 0 for p in normal[name]) for name in LABELS}
        entries.extend((n, masks) for n in LABELS)
    data, pointers = bytearray(), bytearray()
    for name, group in entries:
        w, h = (64, 48) if group is active else (50, 38)
        runs = encode(w, h, group[name])
        at = START + len(data)
        pointers.extend(pack("<I", at))
        data.extend(pack("<4H4I", 14, w, h, 8, 0, len(runs), at + 24, 0))
        data.extend(runs)
    if START + len(data) > LIMIT:
        raise ValueError("aspect badges overlap the Custom Menu")
    return bytes(data), bytes(pointers)


def install(resources, ops, *, grid=True):
    """Replace just the icon data and directory. BODY 1.V has no SCP masks."""
    if ops[392:396] != list(strip.resources(grid=grid)):
        raise ValueError("unexpected E085 aspect directory")
    data, pointers = icons(resources, grid=grid)
    note = "E085 aspect digits, highlights and SCP masks" if grid else "E085 aspect digits and highlights"
    ops[392] = strip.insert(START, len(data), [dict(hex=data.hex())], note)
    ops[395]["new"] = pointers.hex()
