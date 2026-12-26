"""Constant-stride value tables in E-P3 block 0 (one process, read-only): every place where the values V0, V1, ... sit in
a u8/u16/u32 field at a fixed stride (2..64 B). Finds the GUI lists that offer a setting's values whatever the record
form is.   python3 -I "research_notes/E-P3 site map/stride_scan.py" [--lo ADDR] [--hi ADDR] V0 V1 V2 ...
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body  # noqa: E402


def stride_hits(data: bytes, values: list[int], lo: int, hi: int, width: int, max_stride: int = 64) -> list[tuple[int, int]]:
    """(offset of the first value, stride) of every run of `values` as width-byte little-endian fields in data[lo:hi]."""
    pats = [v.to_bytes(width, "little") for v in values]
    out, i = [], data.find(pats[0], lo, hi)
    while i >= 0:
        if i % min(width, 2) == 0:
            for st in range(width, max_stride + 1, min(width, 2)):
                if i + st * (len(pats) - 1) + width <= hi and all(
                        data[i + st * k:i + st * k + width] == p for k, p in enumerate(pats)):
                    out.append((i, st))
        i = data.find(pats[0], i + 1, hi)
    return out


def main(argv: list[str]) -> int:
    lo, hi = 0x6EB09A00, 0x6F1E9288
    if "--lo" in argv:
        k = argv.index("--lo"); lo = int(argv[k + 1], 16); del argv[k:k + 2]
    if "--hi" in argv:
        k = argv.index("--hi"); hi = int(argv[k + 1], 16); del argv[k:k + 2]
    vals = [int(v) for v in argv]
    b = body("e085")
    for w in (2, 4):
        for off, st in stride_hits(b.b0, vals, lo - b.base, hi - b.base, w):
            a = b.base + off
            print(f"u{8 * w} stride {st} at {a:#x}: before {b.at(a - 12, 12).hex()} rows",
                  [b.at(a + st * k, min(st, 24)).hex() for k in range(min(len(vals), 5))])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
