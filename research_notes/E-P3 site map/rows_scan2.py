"""E-P3 Custom Menu rows, second pass (one process, read-only): the E-P3 language-array cell by the nearest pair of
fovea's E-PL3 readers; the list-model builder around the gui_data_set call 0x6F093317 (slot 0xF, 0x2D8 B); every
immediate into RAM 0x60716300-0x60716600 (the row-state array 0x60716328, 146 B, and what follows it); the Custom
Menu page class 0x6F1DB71C (its method words).   python3 -I "research_notes/E-P3 site map/rows_scan2.py"
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, dis, pairs  # noqa: E402


def main() -> int:
    a, b = body("e086"), body("e085")
    p = pairs("e086", "e085")
    for x in (0x6E858D5C, 0x6E858DA3, 0x6E858DB7):
        y = p.near(x, 0x80)
        if y:
            for ad, bb, t in dis(b, y, 8)[:1]:
                print(f"lang reader E-PL3 {x:#x} -> E-P3 {ad:#x} {bb.hex()} {t}")
    out = []
    for ad, bb, t in dis(b, 0x6F092E00, 0x700):
        if any(k in t for k in ("call", "ret", "0x6f1d", "0x6035", "0x6071", "mov\t72", "mov\t73", "cmp")):
            out.append(f"  {ad:#x} {t}")
    print("builder region 0x6F092E00-0x6F093500:\n" + "\n".join(out))
    hits = {}
    lo, hi = 0x60716300, 0x60716600
    data = b.b0
    for i in range(len(data) - 6):
        if data[i] in (0xFC, 0xFD, 0xFE):
            v = struct.unpack_from("<I", data, i + 2)[0]
            if lo <= v < hi:
                hits.setdefault(v, []).append(b.base + i)
    for v in sorted(hits):
        print(f"RAM {v:#x}: {len(hits[v])} refs, first {[hex(x) for x in hits[v][:4]]}")
    print("page class 0x6F1DB71C:", [hex(b.u32(0x6F1DB71C + 4 * k)) for k in range(24)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
