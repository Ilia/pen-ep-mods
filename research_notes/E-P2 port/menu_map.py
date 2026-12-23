"""E-P2 counterparts of the #89 menu contract (research_notes/E-P1 menu contract/menu.py) and the #50 / #92 saved rows
(research_notes/E-P1 overlay toggles/src/rows.S, rows.ld): hook sites with their replayed bytes, table cells, id ranges.

    python3 -I "research_notes/E-P2 port/menu_map.py"      prints the table and writes menu_map.json

Code sites: a window of whole E-P1 instructions around the site is located on the E-P2 (pair map, unique loosened masked
run, twin), the site is the twin partner of the E-P1 instruction, and the E-P2 instruction text and bytes are printed
(the replay of a hook). Data cells and tables are read through the twinned operands of the code that uses them, then
checked by content (port_v26 element / text tables). Read-only on both stock files."""
from __future__ import annotations

import json, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_v26 as p  # noqa: E402
import sdk_map  # noqa: E402

# (name, E-P1 site, E-P1 window start, window length, what[, E-P2 hint]) -- the window starts at an instruction start.
# END_IMM hint: the window ends at the start-up call site, E-P1 0x6F1BB0EA / E-P2 0x6F1BB2FB (area_base, V), the same
# two segment copies (`call ...,[d2,a2],80` E-P1, `[d2,a2],76` E-P2) precede it.
SITES = [
    ("hget", 0x6F34CA1E, 0x6F34CA1E, 16, "info getter entry, 5 B hook (#50 rows_get); replays mov d0,d3; exthu d3; mov 6000,d1"),
    ("GET_BACK", 0x6F34CA23, 0x6F34CA1E, 16, "info getter after the hook"),
    ("hset", 0x6F34CA65, 0x6F34CA65, 16, "info setter body, 5 B hook (#50 rows_set); replays mov d1,d3; mov d0,d2; exthu d2; cmp 9,d2"),
    ("SET_BACK", 0x6F34CA6A, 0x6F34CA65, 16, "info setter after the hook (the bne on the cmp 9 flags)"),
    ("hlink", 0x6F39BBE6, 0x6F39BBC6, 0x29, "value-record hash builder loop tail: cmp 275,d1; bcs (6 B hook, #50 rows_link)"),
    ("LINK_LOOP", 0x6F39BBB5, 0x6F39BBB5, 0x37, "hash builder loop head (bcs target)"),
    ("BUCKETS", 0x6F39BBC0, 0x6F39BBC0, 0x2C, "add BUCKETS,a0: 128 bucket heads of the value-record hash"),
    ("hwga", 0x6F39AFB8, 0x6F39AFB8, 12, "working table A getter entry (5 B hook)"),
    ("WGA_BACK", 0x6F39AFBD, 0x6F39AFB8, 12, "working table A getter: cmp 430,d0 (ids 0-430)"),
    ("hwsa", 0x6F39AF50, 0x6F39AF50, 12, "working table A setter entry (5 B hook)"),
    ("WSA_BACK", 0x6F39AF55, 0x6F39AF50, 12, "working table A setter: cmp 430,d0"),
    ("hwgb", 0x6F39B089, 0x6F39B089, 12, "working table B getter entry (5 B hook)"),
    ("WGB_BACK", 0x6F39B08E, 0x6F39B089, 12, "working table B getter: cmp 430,d0"),
    ("hwsb", 0x6F39B021, 0x6F39B021, 12, "working table B setter entry (5 B hook)"),
    ("WSB_BACK", 0x6F39B026, 0x6F39B021, 12, "working table B setter: cmp 430,d0"),
    ("hfa", 0x6F39ADCF, 0x6F39ADB4, 0x22, "copy loop A tail: cmp 20,d3; blt (7 B hook with ret's first byte... see replay)"),
    ("FA_LOOP", 0x6F39ADB6, 0x6F39ADB4, 0x22, "copy loop A body (ids 4000-4019 from the info getter)"),
    ("WORK_A_4000", 0x6F39ADC4, 0x6F39ADB4, 0x22, "mov table A + 4 x ... (the 4000-4019 part of table A)"),
    ("hfb", 0x6F39AE4D, 0x6F39AE32, 0x22, "copy loop B tail (7 B hook)"),
    ("FB_LOOP", 0x6F39AE34, 0x6F39AE32, 0x22, "copy loop B body"),
    ("WORK_B_4000", 0x6F39AE42, 0x6F39AE32, 0x22, "mov table B + ... (the 4000-4019 part of table B)"),
    ("END_IMM", 0x6F1BB0C1, 0x6F1BB0B5, 0x20, "task uS2_2: mov <seg A end>,d0 (#89 raises it; the DMA length follows)",
     0x6F1BB2C6),
    ("OP52_REF", 0x6F3633D6, 0x6F3633D0, 0x25, "op-52 table reader: mov <table>,a0"),
    ("OP52_COUNT", 0x6F3633F2, 0x6F3633D0, 0x25, "op-52 table reader: cmp <entries>,d1"),
    ("ITEMS_REF0", 0x6F365C69, 0x6F365C64, 0x3A, "item -> element table reader: mov <table>,a1"),
    ("ITEMS_REF1", 0x6F365C97, 0x6F365C64, 0x3A, "item -> element table reader: add <table>,a1"),
]


def twin_loose(a1: int, a2: int, n: int, max_diff: int = 3) -> list[str]:
    """twin() that lets up to max_diff (3) instructions differ in a non-address constant (same mnemonic and length); returns
    the differences as text. A body-specific count (records, ids) is exactly such a difference."""
    ins1 = p.P1.dis(a1, n)
    ins2 = p.P2.dis(a2, n + 16)[:len(ins1)]
    if len(ins2) != len(ins1) or ins2[0][0] != a2:
        raise p.Refused(f"E-P2 {a2:#x}: not {len(ins1)} instructions")
    diffs = []
    for (x1, b1, t1), (x2, b2, t2) in zip(ins1, ins2):
        m1, k1, ad1 = p._shape(t1)
        m2, k2, ad2 = p._shape(t2)
        if m1 != m2 or len(ad1) != len(ad2) or len(b1) != len(b2):
            raise p.Refused(f"{x1:#x} {t1!r} vs E-P2 {x2:#x} {t2!r}")
        if k1 != k2:
            diffs.append(f"{x1:#x} {t1} / E-P2 {x2:#x} {t2}")
    if len(diffs) > max_diff:
        raise p.Refused(f"{len(diffs)} constants differ")
    return diffs


def window2(w1: int, n: int, hint: int | None = None) -> tuple[int | None, str]:
    """E-P2 address of the E-P1 window [w1, w1+n): a unique loosened masked run that twins, or the pair map + twin; failing
    both, the pair map or the single run hit with at most three differing constants (named in the answer)."""
    hits = p.find2(w1, n)
    cands = []
    if len(hits) == 1:
        cands.append((hits[0], "run"))
    pr = p.PAIRS.code(w1)
    if pr is not None:
        cands.append((pr, "pair"))
    if hint is not None:
        cands.append((hint, "hint"))
    for a2, how in cands:
        try:
            p.twin(w1, a2, n)
        except p.Refused:
            continue
        both = [h for a, h in cands if a == a2]
        return a2, "+".join(both) + "+twin"
    for a2, how in cands:
        try:
            diffs = twin_loose(w1, a2, n)
        except p.Refused:
            continue
        both = [h for a, h in cands if a == a2]
        return a2, "+".join(both) + "+twin, constants differ: " + "; ".join(diffs)
    return None, f"run hits {len(hits)}, pair {pr and hex(pr)}"


def map_site(name: str, a1: int, w1: int, n: int, what: str, hint: int | None = None) -> dict:
    """hint: an E-P2 window start from other evidence (the window must still twin there); graded I unless a method
    agrees."""
    w2, how = window2(w1, n, hint)
    r = {"name": name, "e_p1": a1, "window": [w1, n], "how": how, "what": what}
    if w2 is None:
        r.update(e_p2=None, conf="U")
        return r
    ins1 = p.P1.dis(w1, n)
    ins2 = p.P2.dis(w2, n + 16)[:len(ins1)]
    k = next(i for i, x in enumerate(ins1) if x[0] == a1)
    a2 = ins2[k][0]
    r.update(e_p2=a2, conf="V" if "run+" in how or "pair+" in how.split("+twin")[0] + "+" and how.count("+") >= 2 else "I",
             text_e_p1=ins1[k][2], text_e_p2=ins2[k][2], bytes_e_p2=ins2[k][1].hex(),
             replay_e_p2=[f"{x[0]:#x} {x[1].hex()} {x[2]}" for x in ins2[k:k + 4]])
    return r


def operand(r: dict) -> int | None:
    """The address-like operand of the E-P2 instruction of a site row."""
    vals = [v for v in p.nums(r["text_e_p2"]) if p.is_addr(v)]
    return vals[0] if len(vals) == 1 else None


def tables(rows: dict) -> list[dict]:
    """Data the sites point at, checked by content."""
    out = []
    # element pointer table: the aligned cell holding the table address, the count after it
    cell = [p.BASE2 + k for k in range(0, len(p.P2.b0) - 8, 4)
            if struct.unpack_from("<I", p.P2.b0, k)[0] == p.ELEM_TABLE[1]]
    cnt = [c for c in cell if p.P2.u32(c + 4) == p.ELEM_N[1]]
    out.append({"name": "ELEM_CELL", "e_p1": 0x6F3ECA80, "e_p2": cnt[0] if len(cnt) == 1 else None,
                "conf": "V" if len(cnt) == 1 else "U",
                "how": f"the only aligned word = E-P2 element table {p.ELEM_TABLE[1]:#x} followed by its count "
                       f"{p.ELEM_N[1]} ({len(cell)} words hold the table address)"})
    if len(cnt) == 1:
        out.append({"name": "ELEM_COUNT", "e_p1": 0x6F3ECA84, "e_p2": cnt[0] + 4, "conf": "V",
                    "how": f"ELEM_CELL + 4, value {p.ELEM_N[1]} (E-P1 4708)"})
    from collections import Counter
    empty2 = Counter(p.ETAB2).most_common(1)[0]
    empty1 = Counter(p.ETAB1).most_common(1)[0]
    out.append({"name": "EMPTY", "e_p1": empty1[0], "e_p2": empty2[0], "conf": "V",
                "how": f"the record most element slots point at: E-P1 {empty1[1]} slots, E-P2 {empty2[1]} slots"})
    out += groups()
    out += store_geometry()
    for nm, key in (("OP52_TABLE", "OP52_REF"), ("ITEMS_TABLE", "ITEMS_REF0")):
        r = rows.get(key)
        if r and r.get("e_p2"):
            v1 = [v for v in p.nums(r["text_e_p1"]) if p.is_addr(v)][0]
            out.append({"name": nm, "e_p1": v1, "e_p2": operand(r), "conf": "V",
                        "how": f"operand of {key} (twinned reader)"})
    return out


GROUP_LIST1 = 0x6F46EA0C          # E-P1: 9 pointers to the Custom Menu group records A-I, then the count 9, then the state map
DESC1 = 0x6F477924                # E-P1 screen 5 descriptor (menu.py DESC)
GROUP_A_ITEMS1 = (36, 256, 257, 118, 267, 55, 417)


def aligned_refs(body: p.Body, v: int) -> list[int]:
    pat, c, out = struct.pack("<I", v), body.b0, []
    i = c.find(pat)
    while i >= 0:
        if i % 4 == 0:
            out.append(body.base + i)
        i = c.find(pat, i + 1)
    return out


def group_items(body: p.Body, rec: int) -> tuple[int, tuple, tuple]:
    gid, items, n, flags = struct.unpack("<IIII", body.at(rec, 16))
    return gid, struct.unpack(f"<{n}H", body.at(items, 2 * n)), struct.unpack(f"<{n}H", body.at(flags, 2 * n))


def groups() -> list[dict]:
    """The Custom Menu group records, their list, the state-map cell and the screen 5 descriptor on the E-P2: group A is the
    one record whose item list is the E-P1 list with every item translated by prm tag (port_v26.setting); the list is the
    one aligned word run that points at it; the descriptor is the one record pointing at the list."""
    want = b"".join(struct.pack("<H", p.setting(i)) for i in GROUP_A_ITEMS1)
    hits = [p.BASE2 + k for k in range(0, len(p.P2.b0) - len(want), 2) if p.P2.b0[k:k + len(want)] == want]
    if len(hits) != 1:
        return [{"name": "GROUP_A", "e_p1": 0x6F46E898, "e_p2": None, "conf": "U", "how": f"{len(hits)} item-list hits"}]
    recs = [r - 4 for r in aligned_refs(p.P2, hits[0])]
    lists = [x for r in recs for x in aligned_refs(p.P2, r)]
    if len(recs) != 1 or len(lists) != 1:
        return [{"name": "GROUP_A", "e_p1": 0x6F46E898, "e_p2": None, "conf": "U", "how": "record / list not unique"}]
    lst2 = lists[0]
    n2 = p.P2.u32(lst2 + 36)
    out = [{"name": "GROUP_LIST", "e_p1": GROUP_LIST1, "e_p2": lst2, "conf": "V",
            "how": f"the one aligned word pointing at group A {recs[0]:#x} (whose items are the E-P1 list translated by "
                   f"prm tag, one hit at {hits[0]:#x}); count {n2} after 9 pointers as on the E-P1"},
           {"name": "STATE_MAP_CELL", "e_p1": GROUP_LIST1 + 40, "e_p2": lst2 + 40, "conf": "V",
            "how": f"after the count, as on the E-P1; holds {p.P2.u32(lst2 + 40):#x} (E-P1 {p.P1.u32(GROUP_LIST1 + 40):#x})"}]
    for k, tab in enumerate("ABCDEFGHI"):
        r1, r2 = p.P1.u32(GROUP_LIST1 + 4 * k), p.P2.u32(lst2 + 4 * k)
        g1, i1, _ = group_items(p.P1, r1)
        g2, i2, f2 = group_items(p.P2, r2)
        out.append({"name": f"GROUP_{tab}", "e_p1": r1, "e_p2": r2, "conf": "V" if g1 == g2 else "I",
                    "how": f"slot {k} of the list; id {g1}/{g2}; E-P1 items {list(i1)}; E-P2 items {list(i2)} flags {list(f2)}"})
    descs = [r - 4 for r in aligned_refs(p.P2, lst2)]
    if len(descs) == 1:
        d1 = struct.unpack("<8I", p.P1.at(DESC1, 32))
        d2 = struct.unpack("<8I", p.P2.at(descs[0], 32))
        out.append({"name": "DESC", "e_p1": DESC1, "e_p2": descs[0], "conf": "V",
                    "how": "the one record pointing at the group list: n states %d/%d, state table %#x/%#x, row-state list "
                           "%#x/%#x, list-state list %#x/%#x, word 6 %d/%d" % (d1[0], d2[0], d1[2], d2[2], d1[3], d2[3],
                                                                              d1[4], d2[4], d1[6], d2[6])})
    return out


SLOT_FUNCS = (0x6F34CBE7, 0x6F34CC1B, 0x6F34CC4F)      # #92 s2.2: slot -> working, working -> slot, slot get


def store_geometry() -> list[dict]:
    """Tag 0x85D4 on the E-P2: count of its default record, the slot geometry from the three slot functions (constants
    of the twinned code), and no immediate 7040-7047 in block 0 (the #50 info-id range)."""
    out = []
    recs = [p.BASE2 + k for k in range(0, len(p.P2.b0) - 4, 4) if p.P2.b0[k:k + 2] == b"\xd4\x85"
            and 1000 < struct.unpack_from("<H", p.P2.b0, k + 2)[0] <= 20000]
    cnt = [struct.unpack_from("<H", p.P2.b0, r - p.BASE2 + 2)[0] for r in recs]
    out.append({"name": "TAG_85D4_RECORD", "e_p1": 0x6F2D4E24, "e_p2": recs[0] if len(recs) == 1 else None,
                "conf": "V" if len(recs) == 1 else "U", "how": f"default-list record of tag 0x85D4, count {cnt} (E-P1 5000)"})
    consts = []
    for a1 in SLOT_FUNCS:
        r = map_site("slot", a1, a1, 0x10 if a1 != 0x6F34CC4F else 0x2A, "")
        consts.append(f"{a1:#x} -> {r['e_p2'] and hex(r['e_p2'])}: {r['how']}")
    out.append({"name": "SLOT_GEOMETRY", "e_p1": SLOT_FUNCS[2], "e_p2": None, "conf": "V",
                "how": " | ".join(consts)})
    imm = {b.name: [(v, b.base + k) for v in range(7040, 7048) for k in _find_all(b.b0, struct.pack("<H", v))
                    if _is_imm(k, v, b)] for b in (p.P1, p.P2)}
    out.append({"name": "INFO_IDS_7040_7047", "e_p1": None, "e_p2": None, "conf": "V" if not imm["E-P2"] else "U",
                "how": "real instructions with an immediate 7040-7047: E-P1 %s, E-P2 %s" % (
                    [(v, hex(a)) for v, a in imm["E-P1"]][:8], [(v, hex(a)) for v, a in imm["E-P2"]][:8])})
    return out


def _find_all(c: bytes, pat: bytes) -> list[int]:
    out, i = [], c.find(pat)
    while i >= 0:
        out.append(i)
        i = c.find(pat, i + 1)
    return out


def _is_imm(k: int, v: int, body: p.Body | None = None) -> bool:
    """Does a real instruction starting 1-3 bytes before block offset k carry v as an immediate (not an absolute memory
    operand)? Real = the decode from at least 6 of the 8 start points 25-32 bytes earlier reaches that start (a
    misaligned decode of data or of the middle of an instruction rarely does)."""
    body = body or p.P2
    for back in (1, 2, 3):
        a = body.base + k - back
        ins = body.dis(a, back + 4)
        if not ins or ins[0][0] != a or len(ins[0][1]) < back + 2 or v not in p.nums(ins[0][2]) or "(0x" in ins[0][2]:
            continue
        sync = sum(any(x[0] == a for x in body.dis(a - d, d + 1)) for d in range(25, 33))
        if sync >= 6:
            return True
    return False


def main(argv: list[str]) -> int:
    rows = {r["name"]: r for r in (map_site(*s) for s in SITES)}
    out = {"sites": list(rows.values()), "tables": tables(rows)}
    (HERE / "menu_map.json").write_text(json.dumps(out, indent=1, default=hex) + "\n")
    h = lambda v: "-" if v is None else f"0x{v:08X}"  # noqa: E731
    print("| name | E-P1 | E-P2 | conf | how | E-P1 insn | E-P2 insn (bytes) |")
    print("|---|---|---|---|---|---|---|")
    for r in out["sites"]:
        print(f"| {r['name']} | {h(r['e_p1'])} | {h(r['e_p2'])} | {r['conf']} | {r['how']} | {r.get('text_e_p1', '')} | "
              f"{r.get('text_e_p2', '')} ({r.get('bytes_e_p2', '')}) |")
    for r in out["tables"]:
        print(f"| {r['name']} | {h(r['e_p1'])} | {h(r['e_p2'])} | {r['conf']} | {r['how']} | | |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
