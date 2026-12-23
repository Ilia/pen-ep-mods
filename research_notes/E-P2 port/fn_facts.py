"""#133 / #134 (aspect on Fn): the E-P2 facts the Fn design rests on, each checked against the stock bytes.

    python3 -I "research_notes/E-P2 port/fn_facts.py"      prints every fact; exits 1 if one does not hold

Read-only on both stock files. Every fact is a (name, check) pair; a check returns the evidence text or raises."""
from __future__ import annotations

import struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_ep2 as p  # noqa: E402
import sdk_map  # noqa: E402

P1, P2 = p.P1, p.P2
DESC_BASE = (0x6F4778AC, 0x6F4A5F5C)           # screen descriptors, 24 B each (screen 5 = base + 120: #127 s0.3 DESC)
OP52 = (0x6F460E60, 0x6F48E678)
VREC71 = (0x6F4A4800, 0x6F4D4E40)
FN_TABLE = (0x6F3E94B0, 0x6F413594)             # Fn value -> function code, 12-B records {u16 value, pad, ...}


def recs(body, a: int, n: int = 24) -> list[tuple]:
    out = []
    while len(out) < n:
        r = body.at(a + 24 * len(out), 24)
        out.append(struct.unpack("<12H", r))
        if r == bytes(24):
            break
    return out


def desc(k: int, i: int) -> tuple:
    return struct.unpack("<6I", (P1, P2)[k].at(DESC_BASE[k] + 24 * i, 24))


def group_items(k: int, d: tuple) -> tuple:
    body = (P1, P2)[k]
    g = body.u32(d[1])
    gid, items, n, _ = struct.unpack("<4I", body.at(g, 16))
    return gid, struct.unpack(f"<{n}H", body.at(items, 2 * n))


def op52_entry(k: int, item: int) -> tuple:
    body = (P1, P2)[k]
    for j in range(130):
        v = struct.unpack("<IIII", body.at(OP52[k] + 16 * j, 16))
        if v[0] & 0xFFFF == item:
            return OP52[k] + 16 * j, v
    raise AssertionError(f"no op-52 entry {item}")


def fn_values(k: int) -> set[int]:
    body = (P1, P2)[k]
    return {body.u16(FN_TABLE[k] + 12 * j) for j in range(60)}


def f_ids():
    got = {s: p.setting(s) for s in (71, 174, 396, 387, 391, 430, 65, 168, 265, 266)}
    assert got == {71: 71, 174: 175, 396: 398, 387: 389, 391: 393, 430: 432, 65: 65, 168: 169, 265: 267, 266: 268}, got
    return f"setting ids by prm tag: {got}"


def f_fn_values():
    e2 = fn_values(1)
    assert 175 not in e2 and 398 not in e2, "175 / 398 have a function code on the E-P2"
    a, v = op52_entry(1, 71)
    lst = [struct.unpack("<HHIHH", P2.at(v[1] + 12 * j, 12)) for j in range(v[2])]
    keys = {r[2]: r[3] for r in lst}
    assert keys[35] == 713 and keys[151] == 714 and v[2] == 16, keys
    vals = struct.unpack("<10H", P2.at(P2.u32(VREC71[1] + 4), 20))
    assert vals == (364, 163, 122, 2123, 130, 33, 2097, 179, 420, 2000), vals
    assert 151 not in vals
    return (f"Fn values 175 (PICTURE MODE) and 398 (IMAGE ASPECT) have no function code in {FN_TABLE[1]:#x}; op-52 "
            f"entry of 71 at {a:#x} (list {v[1]:#x}, 16 records, key fn {v[3]:#x}): key 35 -> element 713, key 151 -> "
            f"element 714 (151 is not a selectable value: the E-P2 twin of the E-P1 key 150); value record 71 "
            f"{VREC71[1]:#x} values {vals}")


def f_elements():
    pairs = {593: 595, 594: 596, 595: 597, 596: 598, 600: 602, 601: 603, 711: 713, 712: 714, 1539: 1536, 4645: 4779,
             4648: 4782}
    got = {e: p.element(e) for e in pairs}
    assert got == pairs, got
    for e2 in (597, 598, 602, 603):
        r = recs(P2, p.ETAB2[e2], 2)[0]
        assert r[:4] == (8, 45, 220, 16) and r[6] in (267, 268), (e2, r)
    return f"element alignment (kind and size checked): {pairs}; 597/598/602/603 are value elements of the dormant rows 267/268"


def f_picker():
    r = recs(P2, p.ETAB2[1536], 8)
    lists = [(x[6], x[10] | x[11] << 16) for x in r if x[:2] == (8, 88)]
    assert [n for n, _ in lists] == [10, 15, 15], lists
    return f"Fn picker element 1536: lists A/B/C (count, pointer) {[(n, hex(a)) for n, a in lists]}"


def f_lc():
    d41, d42 = desc(1, 41), desc(1, 42)
    g41, g42 = group_items(1, d41), group_items(1, d42)
    assert g41 == (0x851, (175, 12, 2053, 431, 398, 14, 24, 9, 2, 36, 364, 123)), g41
    assert g42 == (0x851, (35, 12, 2053, 431, 398, 14, 24, 9, 2, 36, 364, 123)), g42
    assert d41[0] == d42[0] == 13
    d39 = desc(0, 39)
    assert group_items(0, d39) == (0x851, (35, 12, 2053, 429, 396, 14, 24, 9, 2, 36, 362, 122))
    st0 = struct.unpack("<13I", P2.at(d41[2], 52))
    st2 = struct.unpack("<13I", P2.at(d41[2] + 104, 52))
    assert st0[6:8] == (2, 0x6F40D301) and st2[4:8] == (0x200002, 0x6F40D461, 0x200002, 0x6F40D3EC), (st0, st2)
    return (f"Live Control: the E-P1 descriptor 39 {DESC_BASE[0] + 24 * 39:#x} has two E-P2 counterparts, 41 at "
            f"{DESC_BASE[1] + 24 * 41:#x} {[hex(x) for x in d41[:4]]} (PICTURE MODE 175 first) and 42 at "
            f"{DESC_BASE[1] + 24 * 42:#x} {[hex(x) for x in d42[:4]]} (item 35 first, the E-P1 list); 13 states each; "
            f"open handler 0x6F40D301 (E-P1 0x6F3E33C1), generic row left / right 0x6F40D461 / 0x6F40D3EC (E-P1 "
            f"0x6F3E355D / 0x6F3E34E8)")


def f_pm_cell():
    r = recs(P2, p.ETAB2[4791], 4)
    assert r[1][:2] == (8, 207) and r[1][4] == 175 and r[1][7] == 7, r
    lst = struct.unpack("<14H", P2.at(r[1][10] | r[1][11] << 16, 28))
    s1 = recs(P2, p.ETAB2[2770], 6)
    st = [x for x in s1 if x[0] == 8 and x[1] in (189, 191)]
    t = recs(P2, p.ETAB2[2983], 2)[0]
    assert t[:2] == (8, 185) and len(st) == 2
    col = p.P2.u32(p.ETAB2[4791]) and None
    tab = [struct.unpack("<2H", P2.at(0x6F48F6DA + 4 * j, 4)) for j in range(15)]
    assert tab[1] == (175, 4791) and tab[14] == (2000, 0), tab
    return (f"E-P2 stock PICTURE MODE in Live Control: column cell 4791 (kind 207, 7 {{code, icon}} pairs {lst}), strip "
            f"4792 -> 2770 (kind 189 / 191, list {hex(st[0][10] | st[0][11] << 16)} {{51,22}} + 7 pairs) and 2983 (kind "
            f"185 value texts, list {hex(t[10] | t[11] << 16)}); item -> column table 0x6F48F6DA has (175, 4791) (read by "
            f"0x6F395074; the E-P1 table 0x6F461E62 read by 0x6F36CEF8 has no 174). Codes 0-3, 5-7 (7 = the E-P2's 7th mode)")


def f_images():
    got = {g: p.image(g) for g in (1348, 1349, 1350, 1351, 1352, 1353, 1389, 1033)}
    assert got == {1348: 1247, 1349: 1248, 1350: 1249, 1351: 1250, 1352: 1251, 1353: 1252, 1389: 1286, 1033: 994}, got
    return f"image ids by decoded pixels: ART icons and backgrounds {got}"


def f_code():
    want = {0x6F3B7A6C: 0x6F3E0CCA, 0x6F3B7A9C: 0x6F3E0CFA, 0x6F3C6DC7: 0x6F3F044D, 0x6F3C6DCC: 0x6F3F0452,
            0x6F3C9687: 0x6F3F2D91, 0x6F394668: 0x6F3BCFF0, 0x6F35D71F: 0x6F3851BE, 0x6F3BA35A: 0x6F3E35E1,
            0x6F39524F: 0x6F3BDC1D, 0x6F394534: 0x6F3BCEBC, 0x6F3B8604: 0x6F3E186C, 0x6F34CA1E: 0x6F373A3A}
    bad = {}
    for a1, a2 in want.items():
        r = sdk_map.locate(a1, 24)
        if r["e_p2"] != a2 or r["conf"] != "V":
            bad[hex(a1)] = (r["e_p2"] and hex(r["e_p2"]), r["conf"])
    assert not bad, bad
    r = sdk_map.locate(0x6F32E35D, 24)
    assert r["e_p2"] == 0x6F3383D5, r
    return (f"code the Fn stubs call or return to, V by pair map / run / callers + twin: "
            f"{ {hex(a): hex(b) for a, b in want.items()} }; 0x6F32E35D -> 0x6F3383D5 I (pair + callers; an inner call "
            "frame differs)")


def f_cells():
    want = {0x6018DD3C: 0x6038F5B4, 0x60244248: 0x60457CC4, 0x60244C16: 0x60458696, 0x6F4B1988: 0x6F4E2360}
    got = {}
    for a1, a2 in want.items():
        c = sdk_map.map_cell(a1)
        got[a1] = (c["e_p2"], c["conf"])
        assert c["e_p2"] == a2 and c["conf"] == "V", (hex(a1), c)
    c = sdk_map.map_cell(0x6F4B18A0)
    assert c["e_p2"] == 0x6F4E2278, c
    return (f"cells, V by twinned references: depth {0x6038F5B4:#x}, ctx singleton {0x60457CC4:#x}, current item "
            f"{0x60458696:#x}, default shooting table {0x6F4E2360:#x}; top table 0x6F4B18A0 -> 0x6F4E2278 I (one reference)")


def f_text():
    t = p.text(350)
    n1 = struct.unpack_from("<H", P1.blocks[1], p.text_record(P1, 0, 350))[0]
    n2 = struct.unpack_from("<H", P2.blocks[1], p.text_record(P2, 1, t))[0]
    assert t == 360 and n2 >= n1, (t, n1, n2)
    return f"text 350 (GUI 406, the help text the build rewrites) -> E-P2 text 360 (GUI 418), record {n2} chars (E-P1 {n1})"


def f_hooks():
    out = []
    for nm, a1, a2, want in (("Fn release return", 0x6F3B7A67, 0x6F3E0CC5, "82aa00c832"),
                             ("OK handler entry", 0x6F3C6DC7, 0x6F3F044D, "cfe0f8fef0"),
                             ("class-5 pre-draw call", 0x6F3B8604, 0x6F3E186C, None)):
        assert want is None or P2.at(a2, 5).hex() == want, (nm, P2.at(a2, 5).hex())
        out.append(f"{nm} {a1:#x} -> {a2:#x} ({P2.at(a2, 7).hex()})")
    assert P2.at(0x6F3E186C, 7) == bytes.fromhex("dd25150100a010")         # call 0x6F3F2D91,[d2,a2],16
    return "; ".join(out)


FACTS = [("ids", f_ids), ("Fn values", f_fn_values), ("elements", f_elements), ("picker", f_picker),
         ("Live Control", f_lc), ("PICTURE MODE cell", f_pm_cell), ("images", f_images), ("code", f_code),
         ("cells", f_cells), ("text", f_text), ("hooks", f_hooks)]


def main() -> int:
    bad = 0
    for name, fn in FACTS:
        try:
            print(f"V {name}: {fn()}")
        except AssertionError as e:
            bad += 1
            print(f"FAILED {name}: {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
