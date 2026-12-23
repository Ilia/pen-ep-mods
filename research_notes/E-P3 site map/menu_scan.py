"""E-P3 Custom Menu evidence for #138 s14 (one process, read-only): the item table rows, every immediate load of its
address, its row constants, and the group sizes in the .data image.   python3 -I "research_notes/E-P3 site map/menu_scan.py"
"""
from __future__ import annotations

import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, dis, english, imm32_refs  # noqa: E402

ITEMS, NROWS = 0x6F1DAAAC, 75          # #138 s3.2 (E-PL3 fovea custom_menu_items 0x6F1E8EB0, 71 rows)
DATA_IMG = (0x6EAEEE00, 0x6EB012B0)    # .data image (#138 s12), copied to RAM 0x60348B80


def rows(b) -> list[tuple]:
    return [struct.unpack_from("<HHHHHHI", b.b0, ITEMS - b.base + 16 * k) for k in range(NROWS + 1)]


def main() -> int:
    b = body("e085")
    rs = rows(b)
    print("row: (u16 x6, u32) and the English text of field 1 / field 4")
    for k, r in enumerate(rs):
        t1 = english(r[1]) if r[1] < 1341 else None
        print(k, r, repr(t1)[:40])
    groups = Counter(r[0] for r in rs[:NROWS])
    print("rows per field-0 value:", sorted(groups.items()))
    refs = imm32_refs(b, ITEMS)
    print("refs to the item table:", {k: [hex(a) for a in v] for k, v in refs.items()})
    for a in refs["imm"][:12]:
        ins = dis(b, a - 0x30, 0x80)
        cmps = [(hex(ad), t) for ad, _, t in ins if t.startswith("cmp") and any(x in t for x in (f"{NROWS - 1},", f"{NROWS},"))]
        print(f"  near {a:#x}: cmp with {NROWS - 1}/{NROWS}:", cmps)
    # readers of settings 72 (Fn), 392 (Image Aspect), 169 (Picture Mode) through the info getter 0x6E85E1D8 and of
    # prm 0x8612 / 0x3081 through the prm getter 0x6E630D6B: the load of the id/tag in d0 within 8 bytes before the call
    from e3map import callers
    loads = {72: [b"\x80\x48"], 392: [b"\x2c\x88\x01"], 169: [b"\x2c\xa9\x00", b"\x80\xa9"],
             0x8612: [b"\xfc\xcc\x12\x86\x00\x00"], 0x3081: [b"\x2c\x81\x30"]}
    for fn, keys in ((0x6E85E1D8, (72, 392, 169)), (0x6E630D6B, (0x8612, 0x3081))):
        sites = [a for _, _, a in callers("e085", fn)]
        for key in keys:
            hits = [a for a in sites if any(p in b.at(a - 12, 12) for p in loads[key])]
            print(f"getter {fn:#x} with {key:#x}: {len(hits)}", [hex(a) for a in hits[:40]])
    # group sizes: a u16 array in the .data image equal to the counts per group, in group order
    want = [groups[g] for g in sorted(groups)]
    lo, hi = DATA_IMG
    for off in range(lo - b.base, hi - b.base - 2 * len(want), 2):
        if list(struct.unpack_from(f"<{len(want)}H", b.b0, off)) == want:
            print(f"group sizes {want} at {b.base + off:#x} (RAM {b.base + off - lo + 0x60348B80:#x})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
