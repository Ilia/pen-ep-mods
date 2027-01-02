"""Prepare full-resolution label columns from the stock E085 resources."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E-P3 site map"))
from aspect_badges import bitmap

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ&?'+-./:(),!_"
NUMBERS, CAPITALS = 0x6EA74700, 0x6EA7C800


def font_cell(resources, char):
    # English font resource 42, loaded at AFF21000. Each format-9
    # run carries two bits of coverage and a six-bit repeat count.
    base = 0x7D3DE0
    w, h, ptr = unpack_from("<HHI", resources, base + 0x28F4 + 8 * (ord(char) - 32))
    at = base + ptr - 0xAFF21000
    if unpack_from("<I", resources, at)[0] != 0x0900001F + ((w - 1) << 12) or h != 32:
        raise ValueError("unexpected E085 font cell")
    pixels = []
    at += 4
    while len(pixels) < w * h:
        run = resources[at]
        pixels.extend([run >> 6] * (1 + (run & 63)))
        at += 1
    return [pixels[i:i + w] for i in range(0, w * h, w)]


def letter(resources, char):
    # Align the capital line to the counter. Resample coverage before
    # adding a dark rim, keeping descenders and low punctuation.
    cell = font_cell(resources, char)
    width = 18 if char == "%" else max(6, round(len(cell[0]) * .73) + 3)
    ink = [[0] * width for _ in range(28)]
    top, height = (6, 24) if char in "Q/(),_" else (7, 20)
    for y in range(23):
        for x in range(width - 3):
            samples = [cell[top + (8 * y + j) * height // 184][(8 * x + i) * len(cell[0]) // (8 * (width - 3))]
                       for i in range(8) for j in range(8)]
            ink[y + 3][x + 2] = min(3, round(sum(samples) / 52))
    return [[shade(ink, x, y) for x in range(width)] for y in range(28)]


def shade(ink, x, y):
    if ink[y][x]:
        return 16 - ink[y][x]
    neighbours = [row[max(0, x - 1):x + 2] for row in ink[max(0, y - 1):y + 2]]
    weight = sum(map(sum, neighbours))
    if weight:
        return 16 if weight >= 3 else 17
    return 18 if any(row[max(0, x - 2):x + 3].count(3) for row in ink[max(0, y - 2):y + 3]) else 0


def columns(rows):
    # Three aligned words per column. Index seven leaves the scene
    # transparent. The six other values select the counter's palette.
    data = bytearray()
    for col in zip(*rows, strict=True):
        for i in (0, 10, 20):
            data.extend(pack("<I", sum((p - 13 if p else 7) << (3 * j) for j, p in enumerate(col[i:i + 10]))))
    return data


def glyphs(resources):
    if sha256(resources).hexdigest() != "2accfc18a91a719216947f74263e14bc7be2d979dca598fbff0e9f4da1159543":
        raise ValueError("expected E085 language block")
    digits = [bitmap(resources, i) for i in [*range(700, 708), 726, 728]]
    parts = [(*digits, letter(resources, "%")), [letter(resources, c) for c in LETTERS]]
    index = bytearray()
    tables = {}
    for base, limit, cells in zip((NUMBERS, CAPITALS), (0x6EA75000, 0x6EA7E000), parts, strict=True):
        data = bytearray()
        for cell in cells:
            index.extend(pack("<HH", len(data), len(cell[0])))
            data.extend(columns(cell))
        if base + len(data) > limit:
            raise ValueError("native font outside the reset gaps")
        tables[base] = bytes(data)
    return bytes(index), tables
