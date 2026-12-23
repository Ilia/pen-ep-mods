"""E-P3 Custom Menu internals, second pass (one process, read-only): the list-descriptor table 0x6F1135F0 (316 x
{u16 list, u16 0, u32 descriptor}) with its references and the descriptors of the Custom Menu lists, the panels that
have a descriptor but no Custom Menu row (candidates for new rows), the value -> text table, the menu-page registry,
the page records at 0x6F1DD1F8.. that point at the child list 0x6F1DBB3C.
    python3 -I "research_notes/E-P3 site map/menu_scan3.py"
"""
from __future__ import annotations

import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, english, imm32_refs  # noqa: E402

DT, NDT = 0x6F1135F0, 316
CHILD, ITEMS, NROWS = 0x6F1DBB3C, 0x6F1DAAAC, 73
SEG3 = (0x6EFB8A00, 0x6F1E9288)


def u32(b, a):
    return struct.unpack_from("<I", b.b0, a - b.base)[0]


def main() -> int:
    b = body("e085")
    print("refs to the descriptor table:", {k: [hex(x) for x in v] for k, v in imm32_refs(b, DT).items()})
    ent = {k: u32(b, DT + 8 * k + 4) for k in range(NDT)}
    rows = [struct.unpack_from("<8H", b.b0, ITEMS - b.base + 16 * k) for k in range(NROWS)]
    child = [struct.unpack_from("<II", b.b0, CHILD - b.base + 8 * k) for k in range(NROWS)]
    used = {p for p, _ in child}
    def show(lid):
        p = ent[lid]
        s, n, w1, w2, it = struct.unpack_from("<HHIII", b.b0, p - b.base)
        its = []
        for k in range(min(n, 8)):
            z, kind, a, bb, c, d, two, val = struct.unpack_from("<BBHHHIIi", b.b0, it - b.base + 28 * k)
            its.append((kind, a, bb, c, val, repr(english(a))[:14] if kind == 2 and a < 1341 else ""))
        return f"list {lid}: desc {p:#x} setting {s} n {n} ({w1:#x},{w2:#x}) items {it:#x} {its}"
    for lid in (102, 109, 136, 146, 148, 160):
        print(show(lid))
    free = []
    for lid, p in ent.items():
        if lid in used or not 0x6E600000 < p < 0x6F400000:
            continue
        s, n, w1, w2, it = struct.unpack_from("<HHIII", b.b0, p - b.base)
        if 0 < n < 80 and 0x6E600000 < it < 0x6F400000:
            free.append((lid, s, n))
    print("panels not in the Custom Menu child list (list, setting, items):", free)
    # page records: 10 records of 40 B whose word +8 is the child list
    for k in range(12):
        a = 0x6F1DD1F8 + 40 * k
        print(f"page record {a:#x}:", [hex(u32(b, a + 4 * i)) for i in range(10)])
    # word tables indexed by panel: >= 300 consecutive words that are 0 or point into segment 3
    best = []
    off = 0x6EB09A00 - b.base
    while off < len(b.b0) - 4 * 300:
        n = 0
        c = Counter()
        while off + 4 * n < len(b.b0):
            w = struct.unpack_from("<I", b.b0, off + 4 * n)[0]
            if not (w == 0 or SEG3[0] <= w < 0x6F380000):
                break
            c[w] += 1
            n += 1
        if n >= 300 and c[0] < n:
            best.append((b.base + off, n, c.most_common(2)))
        off += 4 * max(n, 1)
    seen = set()
    for a, n, top in best:
        if any(abs(a - s) < 4 * 300 for s in seen):
            continue
        seen.add(a)
        print(f"word table {a:#x} n {n} top {[(hex(w), k) for w, k in top]}")
        print("   refs:", {k: [hex(x) for x in v] for k, v in imm32_refs(b, a).items()})
        for lid in (146, 102, 160):
            w = u32(b, a + 4 * lid)
            print(f"   [{lid}] = {w:#x}", b.at(w, 48).hex() if 0x6E600000 < w < 0x6F380000 else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
