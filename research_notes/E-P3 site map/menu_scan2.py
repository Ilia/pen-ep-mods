"""E-P3 Custom Menu internals for #138 s14 / #147 (one process, read-only). Finds, by the E-PM2's layouts (EPM2Mod
`look-editor/rows.md`, `log-menu/design.md`, `custom-menu-rows-6.json`):
  - the child list: per row {u32 panel, u32 setting}, the row's (list, setting) for a list row;
  - the list-descriptor table {u16 list, u16 0, u32 descriptor}, descriptor {u16 setting, u16 count, u32, u32, u32 items},
    items 28 B {u8 0, u8 kind, u16 a, u16 b, u16 c, u32 d, u32 2000, i32 value, ...};
  - the value -> text table (one word per panel -> 24-B entries {value, kind, text, ...} ending -15);
  - the page records that point at the child list, the row-state array size in the page code, the group sizes.
    python3 -I "research_notes/E-P3 site map/menu_scan2.py"
"""
from __future__ import annotations

import re
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, english, imm32_refs  # noqa: E402

ITEMS, NROWS = 0x6F1DAAAC, 73
LO, HI = 0x6E600000, 0x6F400000


def rows(b):
    out = []
    for k in range(NROWS):
        g, text, setting, z, order, helpt, lst, flag = struct.unpack_from("<8H", b.b0, ITEMS - b.base + 16 * k)
        out.append(dict(k=k, group=g, text=text, setting=setting, order=order, help=helpt, list=lst, flag=flag))
    return out


def find_child_list(b, rs):
    """Address where a run of {u32 list, u32 setting} pairs equals the list rows' pairs in row order."""
    lr = [r for r in rs if r["list"] and not r["flag"]]
    a, b2 = lr[0], lr[1]
    pat = struct.pack("<II", a["list"], a["setting"])
    hits = []
    for m in re.finditer(re.escape(pat), b.b0):
        base = m.start() - 8 * a["k"]
        ok = sum(struct.unpack_from("<II", b.b0, base + 8 * r["k"]) == (r["list"], r["setting"]) for r in lr)
        hits.append((b.base + base, ok, len(lr)))
    return hits


def desc_table(b):
    """Tables of {u16 list, u16 0, u32 ptr} with consecutive list ids, at least 50 entries long."""
    best = []
    for off in range(0, len(b.b0) - 8 * 50, 4):
        lid, z, p = struct.unpack_from("<HHI", b.b0, off)
        if z or not LO <= p < HI or lid > 4:
            continue
        n = 0
        while off + 8 * (n + 1) <= len(b.b0):
            l2, z2, p2 = struct.unpack_from("<HHI", b.b0, off + 8 * n)
            if z2 or not LO <= p2 < HI or l2 != lid + n:
                break
            n += 1
        if n >= 50:
            best.append((b.base + off, lid, n))
    return best


def desc(b, p):
    s, n, w1, w2, items = struct.unpack_from("<HHIII", b.b0, p - b.base)
    return s, n, w1, w2, items


def items_of(b, p, n):
    out = []
    for k in range(min(n, 64)):
        z, kind, a, bb, c, d, two, val = struct.unpack_from("<BBHHHIIi", b.b0, p - b.base + 28 * k)
        out.append((kind, a, bb, c, val))
    return out


def main() -> int:
    b = body("e085")
    rs = rows(b)
    print("list rows (k, group, text, setting, list):",
          [(r["k"], r["group"], r["setting"], r["list"]) for r in rs if r["list"] and not r["flag"]])
    print("sub-page rows:", [(r["k"], r["group"], repr(english(r["text"]))[:24], r["setting"]) for r in rs if r["flag"]])
    cl = find_child_list(b, rs)
    print("child list candidates (addr, matches, of):", [(hex(a), m, n) for a, m, n in cl if m > 3])
    for a, m, n in cl:
        if m > 3:
            print("  entries:", [struct.unpack_from("<II", b.b0, a - b.base + 8 * k) for k in range(NROWS + 2)])
            print("  refs:", {k: [hex(x) for x in v] for k, v in imm32_refs(b, a).items()})
    dts = desc_table(b)
    print("descriptor tables (addr, first id, n):", [(hex(a), l, n) for a, l, n in dts])
    for a, l, n in dts[:2]:
        print("  refs:", {k: [hex(x) for x in v] for k, v in imm32_refs(b, a).items()})
        ent = {struct.unpack_from("<H", b.b0, a - b.base + 8 * k)[0]: struct.unpack_from("<I", b.b0, a - b.base + 8 * k + 4)[0]
               for k in range(n)}
        used = {r["list"] for r in rs if r["list"]}
        for lid in sorted(used)[:80]:
            if lid in ent:
                s, cnt, w1, w2, it = desc(b, ent[lid])
                print(f"  list {lid}: desc {ent[lid]:#x} setting {s} count {cnt} w {w1:#x} {w2:#x} items {it:#x}",
                      items_of(b, it, cnt)[:6] if LO <= it < HI else "")
        # descriptors whose setting no row uses: candidates for new rows
        rowset = {r["setting"] for r in rs}
        free = []
        for lid, p in sorted(ent.items()):
            if LO <= p < HI:
                s, cnt, w1, w2, it = desc(b, p)
                if s not in rowset and lid not in used and 0 < cnt < 64:
                    free.append((lid, s, cnt))
        print("  panels with a descriptor, not in the Custom Menu (list, setting, count):", free[:120])
    # value -> text table: a word table indexed by panel whose non-zero words point at lists of 24-B entries ending -15
    cands = Counter()
    for m in re.finditer(re.escape(struct.pack("<i", -15)), b.b0):
        if m.start() % 4 == 0:
            cands[m.start()] += 1
    print("value->text end marks:", len(cands))
    # row-state array clear (2 B per row = 146) and group sizes
    for pat, what in ((b"\x2d\x92\x00", "mov 146,d1"), (b"\x2c\x92\x00", "mov 146,d0"), (b"\x80\x92", "mov 146 imm8?")):
        hits = [hex(0x6F0D0000 + m.start()) for m in re.finditer(re.escape(pat), b.b0[0x6F0D0000 - b.base:0x6F0F0000 - b.base])]
        print(what, "in 0x6F0D0000-0x6F0F0000:", hits[:10])
    want = [Counter(r["group"] for r in rs)[g] for g in range(10)]
    for fmt, w in (("H", 2), ("B", 1)):
        pat = struct.pack(f"<10{fmt}", *want)
        print(f"group sizes {want} as u{8 * w}:", [hex(b.base + m.start()) for m in re.finditer(re.escape(pat), b.b0)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
