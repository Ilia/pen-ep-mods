"""#145: every per-aspect-code table of the E-P3 and the bytes the aspect build writes (one process, read-only). Codes 6,
7, 8 (stock 7:6, 6:5, 7:5) become 2:1, 65:24, 21:9; codes 1-5 and 9 are never touched. The size rule is the stock one
(E-P1 aspect notes): widths of the 16:9 row, heights the nearest multiple of 8, ties to even.
    python3 -I "research_notes/E-P3 site map/aspect_tables.py"            prints the tables with old -> new rows
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import Body, body, imm32_refs  # noqa: E402

RATIO = {6: (2, 1), 7: (65, 24), 8: (21, 9)}
SETS_RAM, DATA_RAM, DATA_IMG = 0x6035705C, 0x60348B80, 0x6EAEEE00
DIR32, DIR16, ENDMARK = 0x6EEFA04C, 0x6EEA0194, 128
W_ROWS, H_ROWS = 0x6E9FB1F4, 0x6E9FB338


def height(w: int, code: int, step: int = 8) -> int:
    """Height for a full-width cut of the new code: w * den / num to the nearest multiple of step, ties to even."""
    n, d = RATIO[code]
    q, r = divmod(w * d, n * step)
    return step * (q + (1 if 2 * r > n * step or (2 * r == n * step and q % 2) else 0))


def img(ram: int) -> int:
    """Block-0 address of the .data image byte of a RAM address."""
    return DATA_IMG + ram - DATA_RAM


def is_set(rows: list[tuple[int, int]]) -> bool:
    """Ten {w, h} rows indexed by aspect code: rows 0 and 1 the same 4:3 size, 6:6 square, 16:9 as wide as 4:3 or
    narrower and the least high of the wide ones, 3:4 upright."""
    return (len(rows) == 10 and rows[0] == rows[1] and rows[1][0] * 3 == rows[1][1] * 4 and rows[4][0] == rows[4][1] > 0
            and rows[9][0] < rows[9][1] and rows[3][1] < rows[2][1] < rows[1][1] + 1)


def ram_sets(b: Body, lo: int = SETS_RAM, hi: int = SETS_RAM + 0x800) -> list[tuple[int, list[tuple[int, int]]]]:
    out, a = [], lo
    while a < hi:
        rows = [struct.unpack_from("<2H", b.b0, img(a) - b.base + 4 * k) for k in range(10)]
        if is_set(rows):
            out.append((a, rows))
            a += 40
        else:
            a += 4
    return out


def lists(b: Body, directory: int, width: int) -> dict[int, tuple[int, list[tuple[int, int, int]]]]:
    """size class -> (list address, [(code, w, h)]) of a {u32 class, u32 ptr} directory ended by class 128; rows
    {u32 code, w, h} with `width`-byte w and h, ended by code 128."""
    fmt, out, a = {2: "<I2H", 4: "<3I"}[width], {}, directory
    while b.u32(a) != ENDMARK and len(out) < 64:
        cls, p, rows = b.u32(a), b.u32(a + 4), []
        while len(rows) < 16:
            r = struct.unpack_from(fmt, b.b0, p - b.base + (4 + 2 * width) * len(rows))
            if r[0] == ENDMARK:
                break
            rows.append(r)
        out[cls] = (p, rows)
        a += 8
    return out


def main() -> int:
    b = body("e085")
    for a, rows in ram_sets(b):
        print(f"set RAM {a:#x} image {img(a):#x}: {rows[1]} 16:9 {rows[3]} 5:4 {rows[5]} old 6/7/8 {rows[6:9]} -> "
              f"{[(rows[3][0], height(rows[3][0], c)) for c in (6, 7, 8)]}")
    for d, w in ((DIR32, 4), (DIR16, 2)):
        print(f"directory {d:#x}, refs", {k: [hex(x) for x in v] for k, v in imm32_refs(b, d).items() if v})
        for cls, (p, rows) in lists(b, d, w).items():
            print(f"  class {cls} list {p:#x}: {rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
