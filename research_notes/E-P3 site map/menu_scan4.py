"""E-P3: find the list-descriptor table by voting (one process, read-only). For each (panel, setting) pair of the
Custom Menu child list 0x6F1DBB3C, every record that starts with u16 setting, u16 count (1..80) is a candidate
descriptor; every word that points at a candidate votes for a table base under three layouts: {u16 id, u16 0, u32 p}
(base = word - 8 panel - 4), {u32 p} (word - 4 panel), {u32 id, u32 p} (word - 8 panel - 4). The base with the most
votes is the table.   python3 -I "research_notes/E-P3 site map/menu_scan4.py"
"""
from __future__ import annotations

import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, english, imm32_refs  # noqa: E402

CHILD, NROWS = 0x6F1DBB3C, 73


def main() -> int:
    b = body("e085")
    child = [struct.unpack_from("<II", b.b0, CHILD - b.base + 8 * k) for k in range(NROWS)]
    pairs = [(p, s) for p, s in child if p and s and p < 1000]
    # index of every aligned word value -> addresses (only values inside block 0)
    words = defaultdict(list)
    for off in range(0, len(b.b0) - 3, 4):
        w = struct.unpack_from("<I", b.b0, off)[0]
        if b.base <= w < b.base + len(b.b0):
            words[w].append(b.base + off)
    votes = Counter()
    for panel, setting in pairs:
        pat = struct.pack("<H", setting)
        i = b.b0.find(pat)
        seen = set()
        while i >= 0:
            if i % 2 == 0:
                n = struct.unpack_from("<H", b.b0, i + 2)[0]
                if 1 <= n <= 80:
                    for wa in words.get(b.base + i, []):
                        for lay, base in (("hhp", wa - 8 * panel - 4), ("p", wa - 4 * panel), ("ip", wa - 8 * panel - 4)):
                            if (lay, base) not in seen:
                                seen.add((lay, base))
                                votes[(lay, base)] += 1
            i = b.b0.find(pat, i + 1)
    top = votes.most_common(6)
    print("table votes (layout, base, votes) of", len(pairs), "pairs:", [(l, hex(a), v) for (l, a), v in top])
    (lay, base), v = top[0]
    print("refs to the base:", {k: [hex(x) for x in vv] for k, vv in imm32_refs(b, base).items()})
    step, off = (8, 4) if lay != "p" else (4, 0)
    def dsc(panel):
        return struct.unpack_from("<I", b.b0, base - b.base + step * panel + off)[0]
    for panel, setting in pairs[:12]:
        p = dsc(panel)
        print(f"panel {panel} setting {setting}: desc {p:#x}", b.at(p, 24).hex() if b.base <= p < b.base + len(b.b0) else "")
    # count of entries and the descriptors of panels the Custom Menu does not use
    n = 0
    while True:
        p = dsc(n)
        if not (b.base <= p < b.base + len(b.b0)):
            break
        n += 1
    print("entries until the first non-pointer:", n)
    used = {p for p, _ in child}
    free = []
    for panel in range(n):
        if panel in used:
            continue
        p = dsc(panel)
        s, cnt = struct.unpack_from("<HH", b.b0, p - b.base)
        free.append((panel, s, cnt))
    print("panels outside the Custom Menu (panel, setting, count):", free)
    return 0


if __name__ == "__main__":
    sys.exit(main())
