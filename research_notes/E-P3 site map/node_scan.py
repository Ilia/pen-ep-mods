"""E-P3 menu node table (one process, read-only): 40-byte records {u32 node, s32 parent (-15 = none), u32 page class,
u32, u32, u32 -> kids, ...} from 0x6F1DCE2C; kids are {s32 node or value, s32 avail setting} ended by {0, 0}. Prints the
nodes behind the Custom Menu rows with their value -> text list (directory 0x6F1E8958, one word per node, 563 words).
    python3 -I "research_notes/E-P3 site map/node_scan.py" [node ...]       default: every Custom Menu row's node
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import Body, body, english  # noqa: E402

NODES, STRIDE, VTEXT, NVT = 0x6F1DCE2C, 40, 0x6F1E8958, 563
CHILD, ITEMS, NROWS = 0x6F1DBB3C, 0x6F1DAAAC, 73


def nodes(b: Body, base: int = NODES) -> dict[int, tuple[int, tuple]]:
    """node id -> (record address, its ten words); stops at the first record whose id is 0 or does not rise."""
    out, a, last = {}, base, 0
    while a + STRIDE <= b.base + len(b.b0):
        r = struct.unpack_from("<IiIIIIIIII", b.b0, a - b.base)
        if not last < r[0] < 20000:
            break
        out[r[0]] = (a, r)
        last, a = r[0], a + STRIDE
    return out


def kids(b: Body, p: int, maxn: int = 100) -> list[tuple[int, int]]:
    out = []
    while p and len(out) < maxn:
        k = struct.unpack_from("<ii", b.b0, p - b.base)
        if k == (0, 0):
            break
        out.append(k)
        p += 8
    return out


def vtext(b: Body, node: int) -> list[tuple[int, int, int]]:
    """{value, kind, text} entries (24 B each, end value -15) of a node; [] when it has none."""
    p = b.u32(VTEXT + 4 * node) if node < NVT else 0
    out = []
    while p and len(out) < 100:
        v, kind, t = struct.unpack_from("<iii", b.b0, p - b.base)
        if v == -15:
            break
        out.append((v, kind, t))
        p += 24
    return out


def main(argv: list[str]) -> int:
    b = body("e085")
    tab = nodes(b)
    print(f"{len(tab)} nodes, last {max(tab)} at {tab[max(tab)][0]:#x}")
    rows = [(struct.unpack_from("<8H", b.b0, ITEMS - b.base + 16 * k),
             struct.unpack_from("<II", b.b0, CHILD - b.base + 8 * k)) for k in range(NROWS)]
    want = [(None, int(n), 0, 0) for n in argv] or [(k, c[0], r[1], r[2]) for k, (r, c) in enumerate(rows)]
    for k, n, text, setting in want:
        a, r = tab.get(n, (0, ()))
        vt = [(v, kd, (english(t) or "")[:10] if 0 <= t < 1341 else t) for v, kd, t in vtext(b, n)[:3]]
        print(k, "node", n, "setting", setting, repr((english(text) or "")[:18]) if text else "", hex(a),
              r[1:5] if r else "no record", "kids", kids(b, r[5])[:4] if r else "", "text", vt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
