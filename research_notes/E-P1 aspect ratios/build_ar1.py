"""E-P1 2.6 aspect ratios, stage 1: menu + Live Control + SCP/info entries + live-view mask + AF area.

    python3 -I build_ar1.py <out-dir>

Writes <out-dir>/e-p1-ar1-oplist.json (v25's 193 ops + the new ones; no pin) and proves it (tools/make.py apply + verify,
every stock byte asserted, free ranges 0xFF in stock and v25 and unreferenced).  Nothing in builds/ or build/.
Codes (setting 396, prm 0x3081): 1 4:3, 2 3:2, 3 16:9, 4 6:6 (stock list order 1,3,2,4); 5 = 5:4 (stock code, all tables stock);
8 = 21:9 and 9 = 65:24 are stock codes 7:5 and 3:4 re-used (tables and class chains edited).
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
ALIASES = {0x0F, 0x2F, 0x4F, 0x6F, 0x8F, 0xAF, 0xCF, 0xEF}
STOCK = "OLY_E_068_1402_0000_0000.BIN"
MINE = [(0x6F33A100, 0x6F33B800), (0x6F1B4B00, 0x6F1B5F00)]       # free ranges given to this task
NEVER = [(0x6F1B4210, 0x6F1B4AB0)]
OTHERS = [(0x6F334200, 0x6F33A100), (0x6F33B800, 0x6F33C800), (0x6F1B5F00, 0x6F1B6CF0)]
RAM = 0xAF33C800                                                  # runtime variables start here

# text GUI ids (texts 534/535/537 rewritten in place: print paper sizes '100mm x 150mm', '11" x 17"', '8" x 10"')
G_65_24, G_21_9, G_5_4 = 590, 591, 593
ICON = {1: 1389, 3: 1172, 2: 1173, 4: 1177, 5: 1175, 8: G_21_9, 9: G_65_24}     # 5 = stock icon 1175, new ones text
TEXT = {1: 569, 3: 568, 2: 570, 4: 571, 5: G_5_4, 8: G_21_9, 9: G_65_24}
ORDER = [1, 3, 2, 4, 5, 8, 9]                                     # menu order = value-list order


# raw 32-bit hits that are not references (disassembled / inspected): 0x6F2F0290 is inside graphic data (undecodable bytes),
# 0x6F65BE91 straddles `mov -1,d3` / `add a2,d3` (not an aligned word, no instruction operand)
LOOKALIKE = {0x6F2F0290, 0x6F65BE91}


def u16(v): return struct.pack("<H", v)
def u32(v): return struct.pack("<I", v)


def refs(code, lo, hi):
    out = []
    for i in range(len(code) - 4):
        a = BASE + i
        w = struct.unpack_from("<I", code, i)[0]
        if w >> 24 in ALIASES and lo & 0x0FFFFFFF <= w & 0x0FFFFFFF < hi & 0x0FFFFFFF:
            if code[i - 1] == 0xFC and code[i] in (0xCC, 0xCD, 0xCE, 0xCF, 0xDC, 0xDD, 0xDE, 0xDF):
                continue                       # opcode byte of `fc xx imm32` read as the low byte of a word (disassembled: 0x6F1D8F37 = mov 0x6F2F33A4,a1)
            if a in LOOKALIKE:
                continue
            out.append(f"word {w:#x} at {a:#x}")
        if code[i] in (0xDD, 0xDC) and lo <= (a + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF < hi:
            out.append(f"rel32 at {a:#x}")
    return out


def prove_free(s0, v0):
    """0xFF in stock and v25, no reference in v25, below the runtime variables, clear of the other agents' ranges."""
    for lo, hi in MINE:
        assert all(x == 0xFF for x in s0[lo - BASE:hi - BASE]) and all(x == 0xFF for x in v0[lo - BASE:hi - BASE]), (hex(lo), "not 0xFF")
        assert not refs(v0, lo, hi), (hex(lo), refs(v0, lo, hi)[:3])
        assert hi < RAM and not any(lo < n1 and n0 < hi for n0, n1 in NEVER + OTHERS)


def text_ops(s1, put):
    """English texts 534, 535, 537 rewritten in place (block 1)."""
    E, R, TAB = 0x1EF800, 0xAFE5F120, 0x21F914
    for t, s in ((534, "65:24"), (535, "21:9"), (537, "5:4")):
        p = struct.unpack_from("<I", s1, TAB + 16 * t)[0]
        off, nxt = E + p - R, E + struct.unpack_from("<I", s1, TAB + 16 * (t + 1))[0] - R
        rec = u16(len(s)) + u16(1) + s.encode("utf-16-le") + u16(0)
        assert nxt - off >= len(rec) and s1[off + 4:off + 4 + 2 * struct.unpack_from("<H", s1, off)[0]].decode("utf-16-le") in ('100mm\u00d7150mm', '11"\u00d717"', '8"\u00d710"'), t
        put(1, off, rec + bytes(nxt - off - len(rec)), f"English text {t} (GUI {t + 56}) -> '{s}', in place ({len(rec)} of {nxt - off} B)")


def main(out: Path) -> None:
    st = (ROOT / "firmware" / STOCK).read_bytes()
    spec = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    blocks, _ = unpack(st)
    s0, s1 = blocks[0].code, blocks[1].code
    pb, _ = unpack(make.apply(st, spec["ops"])[0])
    v0 = pb[0].code
    v25_ranges = [(o["block"], int(o["offset"], 16), int(o["offset"], 16) + len(o["new"]) // 2) for o in spec["ops"] if "new" in o]
    v25_ranges += [(o["block"], int(o["offset"], 16), int(o["offset"], 16) + sum(len(p["hex"]) // 2 if "hex" in p else p["length"] for p in o["parts"])) for o in spec["ops"] if "parts" in o]
    assert len(v25_ranges) == 193

    ops = []
    def put(block, off, new, note):
        code = s0 if block == 0 else s1
        exp = code[off:off + len(new)]
        for b_, lo, hi in v25_ranges:
            assert b_ != block or off + len(new) <= lo or off >= hi, f"{note}: overlaps a v25 op at {lo:#x}"
        for o in ops:
            assert o["block"] != block or off + len(new) <= int(o["offset"], 16) or off >= int(o["offset"], 16) + len(o["new"]) // 2, note
        ops.append({"block": block, "offset": f"{off:#x}", "expect": exp.hex(), "new": new.hex(), "note": note})
    def at(addr, new, note): put(0, addr - BASE, new, note)

    prove_free(s0, v0)
    cur = [MINE[0][0]]
    def alloc(data, note, align=4):
        a = cur[0]
        at(a, data, note)
        cur[0] = (a + len(data) + align - 1) & ~(align - 1)
        assert cur[0] <= MINE[0][1]
        return a

    # ---------------- data ----------------
    vl = alloc(bytes(ORDER) + b"\xff", "IMAGE ASPECT value list: 4:3 16:9 3:2 6:6 5:4 21:9(code 8) 65:24(code 9)")
    pairs = lambda m: b"".join(u16(c) + u16(m[c]) for c in ORDER)
    l_strip = alloc(u16(51) + u16(22) + pairs(ICON), "LC strip list (189/191): header {51,22} + 7 {code,icon-or-text}")
    l_text = alloc(u16(51) + u16(0) + pairs(TEXT), "LC value text list (185): header {51,0} + 7 {code,text}")
    l_icons = alloc(pairs(ICON), "icon list (194/207): 7 {code,icon-or-text}")
    l_icons3 = alloc(b"".join(u16(c) + u16(ICON[c]) for c in (2, 3, 4, 5, 8, 9)), "icon list of element 3313 (no 4:3): 6 pairs")
    # element 2773 copy of WB's strip geometry (element 2784: 1090 = 7 slots + arrows, step 39) with the aspect lists
    wb = s0[0x6F42CF44 - BASE:0x6F42CF44 - BASE + 7 * 24]
    el = bytearray(wb)
    for r in (2, 4):                                            # 189 and 191 records
        el[24 * r + 14:24 * r + 16] = u16(8)
        el[24 * r + 20:24 * r + 24] = u32(l_strip)
    assert el[24 * 2 + 2:24 * 2 + 4] == u16(189) and el[24 * 4 + 2:24 * 4 + 4] == u16(191) and el[24 * 6:] == bytes(24)
    e2773 = alloc(bytes(el), "element 2773 (LC aspect strip): WB geometry (bg 1090, x 40, step 39, arrows), list = aspect")

    # ---------------- stock fields ----------------
    at(0x6F4A5408 + 4, u32(vl), "value list record 396: values -> new list (7)")
    at(0x6F4A5408 + 12, u16(7), "value list record 396: count 4 -> 7")
    # shooting-menu value elements (op-52 list of 396 already has codes 1-9 -> elements 770-778)
    at(0x6F401B34 + 8, u16(G_5_4), "element 774 (code 5) text blank -> 5:4")
    at(0x6F401BC4 + 8, u16(G_21_9), "element 777 (code 8) text blank -> 21:9")
    at(0x6F401BF4 + 8, u16(G_65_24), "element 778 (code 9) text blank -> 65:24")
    # SCP value text (element 2550 lists codes 1-9 -> 2553-2561)
    at(0x6F44375C + 2, u16(G_5_4), "element 2557 (code 5) -> 5:4")
    at(0x6F4437EC + 2, u16(G_21_9), "element 2560 (code 8) -> 21:9")
    at(0x6F44381C + 2, u16(G_65_24), "element 2561 (code 9) -> 65:24")
    # aspect icon element 4583 (codes 1-9): the wrong stock icons of codes 8 and 9 -> text
    at(0x6F457F84 + 12, u16(G_65_24), "element 4586 (code 9) icon 1174 -> text 65:24")
    at(0x6F458074 + 12, u16(G_21_9), "element 4590 (code 8) icon 1178 -> text 21:9")
    # menu help pictures of codes 8 and 9 (element 2105 -> 2144, 2145): the 7:5 and 3:4 pictures -> blank
    at(0x6F439DB0 + 2, u16(730), "element 2144 (code 8 help picture) -> blank")
    at(0x6F439DE0 + 2, u16(730), "element 2145 (code 9 help picture) -> blank")
    # Live Control: strip (element 2773 -> new), value text (3045), column cell (4667)
    at(0x6F45AA0C + 4 * 2773, u32(e2773), "element table slot 2773 -> new strip")
    at(0x6F44B3A4 + 14, u16(8), "element 3045 value text count 5 -> 8")
    at(0x6F44B3A4 + 20, u32(l_text), "element 3045 value text list -> new")
    at(0x6F4591F8 + 14, u16(7), "element 4667 (LC column cell) count 4 -> 7")
    at(0x6F4591F8 + 20, u32(l_icons), "element 4667 list -> new")
    # info-panel aspect icon (op 194): elements 2756, 3312, 3313
    for rec, n, lst, name in ((0x6F4476C0, 7, l_icons, 2756), (0x6F40EC60, 7, l_icons, 3312), (0x6F40EC9C, 6, l_icons3, 3313)):
        at(rec + 14, u16(n), f"element {name} icon count")
        at(rec + 20, u32(lst), f"element {name} icon list -> new")
    # live view: ratio table (num,den) per index, index 7 = code 8, index 8 = code 9; class chains
    at(0x6F595270 + 14, bytes([21, 9, 65, 24]), "LV ratio table: code 8 7:5 -> 21:9, code 9 3:4 -> 65:24")
    at(0x6F595B28 + 32, u32(0x6F533BDD), "LV jump table (0x6F533BD1) index 8 -> height-cut handler")
    at(0x6F595AD8 + 32, u32(0x6F532C65), "LV jump table (0x6F532C5B) index 8 -> height-cut handler")
    assert s0[0x6F5331F0 - BASE:0x6F5331F2 - BASE] == bytes([0xC9, 0x41]) and s0[0x6F533730 - BASE:0x6F533732 - BASE] == bytes([0xC9, 0x37])
    at(0x6F5331F0, b"\xc0", "LV chain 0x6F5331EE: bne -> blt (index >= 7 is height-cut)")
    at(0x6F533730, b"\xc0", "LV chain 0x6F53372E: bne -> blt (index >= 7 is height-cut)")
    at(0x6F532487, b"\x04", "LV chain 0x6F532484: index 8 beq -> height-cut (0x6F53248A)")
    # AF / face frame limits per code (x0,x1,y0,y1 on 320x240): rows 8 and 9
    at(0x6F5AD33C + 8 * 8, b"".join(u16(v) for v in (0, 320, 51, 189)), "AF area row code 8: 21:9 = 320 x 138")
    at(0x6F5AD33C + 9 * 8, b"".join(u16(v) for v in (0, 320, 61, 179)), "AF area row code 9: 65:24 = 320 x 118")
    text_ops(s1, put)
    assert not any(op["note"] == "" for op in ops)

    full = spec["ops"] + ops
    patched, edits = make.apply(st, full)
    bad = make.verify(st, patched, edits)
    assert not bad, bad
    sp = {"name": "e-p1-ar1", "stock": STOCK, "stock_sha256": spec["stock_sha256"], "ops": full}
    out.mkdir(parents=True, exist_ok=True)
    (out / "e-p1-ar1-oplist.json").write_text(json.dumps(sp, indent=1))
    n0 = sum(1 for (k, _) in edits if k == 0) - sum(1 for e in make.apply(st, spec["ops"])[1] if e[0] == 0)
    print(f"ops: {len(spec['ops'])} v25 + {len(ops)} new = {len(full)}; apply+verify OK; sha256 {hashlib.sha256(patched).hexdigest()}")
    print(f"new data {cur[0] - MINE[0][0]} B at {MINE[0][0]:#x}..{cur[0]:#x}; element 2773 at {e2773:#x}; lists {vl:#x} {l_strip:#x} {l_text:#x} {l_icons:#x} {l_icons3:#x}")
    print(f"changed bytes vs v25: {len(edits) - len(make.apply(st, spec['ops'])[1])}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
