"""#113 camera test: the look files for ART 2, ART 5 and ART 6 (docs/look-files.md layout).

    python3 -I make_looks.py OUT_DIR

OUT_DIR/vig/ART2.LUT, ART5.LUT, ART6.LUT: linear curve, the stock Pin Hole vignette (corner gain 47/1024), names VIG PRO-MIST,
VIG TRI-X, VIG CINE. OUT_DIR/none/ART2.LUT, ART5.LUT: the same without the vignette (flag bit 3 off), names FLAT PRO-MIST,
FLAT TRI-X. Copy one set to LOOKS/ on the card.
"""
import struct, sys
from pathlib import Path

PIN_HOLE = [1024, 1024, 1024, 1023, 1012, 994, 967, 931, 888, 840, 786, 729, 668, 605, 540, 474, 409, 347, 288, 233, 184, 140, 102, 71, 47,
            31, 20, 15, 12, 11, 10, 9, 8, 8, 7, 7, 6, 6, 5, 5, 5, 4, 4, 4, 3, 3, 3, 3, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
LINEAR = [round(i * 1023 / 255) for i in range(256)]
SETS = {"vig": {"ART2": "VIG PRO-MIST", "ART5": "VIG TRI-X", "ART6": "VIG CINE"},
        "none": {"ART2": "FLAT PRO-MIST", "ART5": "FLAT TRI-X"}}


def look(curve, vignette=None, name=None) -> bytes:
    """docs/look-files.md's look() with only the curve, the vignette (bit 3) and the name (bit 5)."""
    flags = (8 if vignette else 0) | (32 if name else 0)
    b = b"LUT1" + struct.pack("<HH", 0, flags) + bytes(8) + struct.pack("<256H", *curve)
    b += bytes(24 + 18 + 4) + struct.pack("<64H", *(vignette or [0] * 64)) + bytes(4)
    n = (name or "").encode("ascii")
    assert 0 < len(n) <= 15 or not name
    return b + n + bytes(16 - len(n))


def main(out: Path) -> list[Path]:
    made = []
    for kind, files in SETS.items():
        (out / kind).mkdir(parents=True, exist_ok=True)
        for slot, name in files.items():
            p = out / kind / f"{slot}.LUT"
            p.write_bytes(look(LINEAR, PIN_HOLE if kind == "vig" else None, name))
            made.append(p)
    return made


if __name__ == "__main__":
    for p in main(Path(sys.argv[1])):
        print(p)
