"""E-P1 2.7, issue #57: ar7b = ar6bx + a selectable 2:1 on aspect code 6 (stock 7:6, never offered by the E-P1 UI) (2026-12-09).
ar7b (2026-12-10, after the owner's camera test of ar7): 2:1 before 21:9 in the lists, the label "XPAN" shortened to "XPN", and the three added
ratios drawn from boxed icons like the stock ones (icons.py: stock icons 1179 / 1178 / 1176 repainted) wherever an icon is drawn.

    python3 -I build_ar7.py <out-dir>      writes <out-dir>/e-p1-v26-ar7b.json (the build spec, pinned) and p0-ar7b.bin (patched block 0)

Spec: docs/specs/issue-57-panoramic-2to1.md (every address and value is from its sections 3 and 4).  Code 6 is a stock width-class
code; 2:1 is a letterbox, so every per-code value of code 6 becomes a height-class one: menu / Live Control lists (8 values, new
lists at 0x6F33B000), text "2:1" (GUI 603), live-view ratio, window, bars, AF / face rows, JPEG size tables (w x w/2), crop code,
playback cap.  LV index 5 moves to the height class; index 6 (code 7) must stay width class, so two LV chains get a stub.
New code: three stubs at 0x6F1B4B80 (70 B).  Base ops are found by offset; every stock byte is asserted.
"""
import hashlib, json, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_ar1 as A1
import build_ar2 as b2
import build_ar4 as b4
import build_ar5_opus as o5
import icons
import make
from oe import unpack

BASE = b4.BASE
AR6BX = b4.ROOT / "builds" / "e-p1-v26-ar6bx.json"
AR6BX_SHA = "a7aee05d9a72ef6477ea49ca829e7746279084f17aa971cecfbf8e70440c6e80"
CODE, G = 6, 603                          # aspect code; text GUI 603 (English text 547, stock "A9")
ORDER = [1, 3, 2, 4, 5, 6, 8, 9]          # menu order: 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN (ar7 had 21:9 before 2:1)
TEXT = {**A1.TEXT, CODE: G}                 # texts: 2:1 = 603, 21:9 = 591, XPN = 590
ICON = {**A1.ICON, CODE: 1179, 8: 1178, 9: 1176}     # icons.py repaints these three stock icons (7:6, 7:5, 6:5) as 2:1, 21:9, XPN
LISTS, STUBS = 0x6F33B000, 0x6F1B4B80     # claimed free space: 0x6F33B000-0x6F33B0FF, 0x6F1B4B80-0x6F1B4BCF
DROP = (0x6F33A100, 0x6F33A108, 0x6F33A128, 0x6F33A148, 0x6F33A164, 0x6F5331F0, 0x6F533730,   # the five ar1 lists, two `bne -> blt` bytes,
        0x6F458080, 0x6F4054AE)                # and code 8's icon -> text edits (element 4590, op 161 list): the stock icon 1178 is back
RECT = (CODE, 320, 160, 0, 40)            # LCD picture rectangle {code, w, h, x, y}: 320 x 160 at y 40
H, u16, u32 = b2.H, b2.u16, b2.u32


def size(w): return w, w // 2


def rel8(at, to):
    """disp8 of a branch whose opcode is at `at`"""
    assert -128 <= to - at < 128
    return bytes([(to - at) & 0xFF])


def old76(p, a):
    """the stock {w,h} of code 6 at `a`: must be a 7:6 size"""
    w, h = p.u16(a, 2)
    assert abs(6 * w / (7 * h) - 1) < 0.01, (hex(a), w, h)
    return H(w, h)


def menus(p, e):
    """value list, Live Control strip / text / cell, info icons: 8 values instead of 7; code 6 shows text 603"""
    cur = LISTS
    def alloc(d, note):
        nonlocal cur
        a = cur
        p.at(a, b"\xff" * len(d), d, note)
        cur = (a + len(d) + 3) & ~3
        return a
    pairs = lambda m, order=ORDER: b"".join(u16(c) + u16(m[c]) for c in order)
    vl = alloc(bytes(ORDER) + b"\xff", "IMAGE ASPECT value list: 4:3 16:9 3:2 6:6 5:4 2:1(code 6) 21:9 XPN (#57)")
    strip = alloc(H(51, 22) + pairs(ICON), "LC strip list (189/191): header {51,22} + 8 {code,icon} (#57)")
    text = alloc(H(51, 0) + pairs(TEXT), "LC value text list (185): header {51,0} + 8 {code,text} (#57)")
    icons = alloc(pairs(ICON), "icon list (194/207): 8 {code,icon} (#57)")
    icons3 = alloc(pairs(ICON, [2, 3, 4, 5, CODE, 8, 9]), "icon list of element 3313 (no 4:3): 7 pairs (#57)")

    def put(addr, old, new, note):
        assert e.get(addr) == old, hex(addr)
        e.put(addr, new, note)
    el = bytearray(e.get(0x6F33A17C))                         # element 2773: records 189 and 191 hold {count +14, list +20}
    for r in (2, 4):
        assert el[24 * r + 14:24 * r + 16] == u16(8) and el[24 * r + 20:24 * r + 24] == u32(0x6F33A108)
        el[24 * r + 14:24 * r + 16], el[24 * r + 20:24 * r + 24] = u16(9), u32(strip)
    e.put(0x6F33A17C, bytes(el), "element 2773 (LC aspect strip): WB geometry, aspect list of 8 values at 0x6F33B00C (#57)")
    put(0x6F4A540C, u32(0x6F33A100), u32(vl), "value list record 396: values -> the 8-value list (#57)")
    put(0x6F4A5414, u16(7), u16(8), "value list record 396: count 4 -> 8 (#57)")
    put(0x6F44B3B2, u16(8), u16(9), "element 3045 value text count 5 -> 9 (#57)")
    put(0x6F44B3B8, u32(0x6F33A128), u32(text), "element 3045 value text list -> 0x6F33B030 (#57)")
    for rec, name in ((0x6F4591F8, "4667 (LC column cell)"), (0x6F4476C0, "2756"), (0x6F40EC60, "3312"), (0x6F45A14C, "4703")):
        put(rec + 14, u16(7), u16(8), f"element {name} icon count 4 -> 8 (#57)")
        put(rec + 20, u32(0x6F33A148), u32(icons), f"element {name} icon list -> 0x6F33B054 (#57)")
    put(0x6F40ECAA, u16(6), u16(7), "element 3313 icon count 3 -> 7 (#57)")
    put(0x6F40ECB0, u32(0x6F33A164), u32(icons3), "element 3313 icon list -> 0x6F33B074 (#57)")
    # the per-code elements of code 6: blank -> text "2:1"; the 7:6 help picture -> blank.  Its icon element 4591 and its op 161 entry
    # keep the stock icon 1179, which icons.py repaints as "2:1"
    p.at(0x6F401B64 + 8, u16(730), u16(G), "element 775 (code 6) text blank -> 2:1")
    p.at(0x6F44378C + 2, u16(730), u16(G), "element 2558 (code 6) -> 2:1")
    p.at(0x6F439D50 + 2, u16(1245), u16(730), "element 2142 (code 6 help picture) -> blank")
    # code 9: the base's text 590 in the icon slots -> icon 1176 (stock 6:5, repainted "XPN"; not the stock 1174, which element 2604 also uses)
    put(0x6F457F90, u16(590), u16(1176), "element 4586 (code 9) icon 1174 -> 1176, repainted XPN (#57)")
    put(0x6F4054A6, u16(590), u16(1176), "op 161 aspect icon list: code 9 icon 1174 -> 1176, repainted XPN (#57)")


def live_view(p, e):
    """LV index 5 (code 6) joins the height class; the picture is 320 x 160 at y 40"""
    p.at(0x6F595270 + 10, bytes([7, 6]), bytes([2, 1]), "LV ratio table idx 5 (code 6): (7,6) -> (2,1)")
    p.at(0x6F595B28 + 20, u32(0x6F533C93), u32(0x6F533BDD), "LV jump table 0x6F533BD1 idx 5 -> height handler")
    p.at(0x6F595AD8 + 20, u32(0x6F532C7C), u32(0x6F532C65), "LV jump table 0x6F532C5B idx 5 -> height handler")
    for beq, width, height in ((0x6F53239F, 0x6F5323D0, 0x6F5323AB), (0x6F53247E, 0x6F53249E, 0x6F53248A)):
        p.at(beq + 1, rel8(beq, width), rel8(beq, height), f"LV chain: `cmp 5; beq` at {beq:#x} -> height {height:#x}")
    # `cmp 2; beq H; cmp 7; bne W` (H follows): idx 5 must reach H and idx 6 must not, so the tail moves to a stub
    for at, w in ((0x6F5331EA, 0x6F533231), (0x6F53372A, 0x6F533767)):
        old = bytes.fromhex("aa02c806aa07c9") + rel8(at + 6, w)
        s = p.stub(lambda a, h=at + 8, w=w: bytes.fromhex("aa02c80aaa05c806aa07c007") + b2.jmp32(a + 12, h) + b2.jmp32(a + 17, w),
                   f"LV chain {at - 4:#x}: idx 2, 5 and >= 7 height class {at + 8:#x}, else width {w:#x}")
        p.hook(at, old, s, f"LV chain {at - 4:#x}: `cmp 2 / cmp 7` tail -> stub")
    t = e.get(o5.NEW)
    assert t[50:60] == struct.pack("<5H", 524, 800, 600, 640, 480), "not the ar6bx rect table"
    e.put(o5.NEW, t[:50] + struct.pack("<5H", *RECT) + t[60:], "LV picture rectangle record 5 (2:1) = (6,320,160,0,40) (#57)")
    p.at(0x6F5AD33C + 8 * CODE, H(20, 300, 0, 240), H(0, 320, 40, 200), "AF area row code 6: 2:1 = 320 x 160, y 40-200")
    p.at(0x6F5AD42C + 16 * CODE, H(19, 0, 280, 240, 39, 0, 279, 239), H(0, 40, 320, 160, 39, 40, 279, 200), "face-frame area row code 6")
    p.at(0x6F3E57E0 + 4 * CODE, u32(0x6F350E9B), u32(0x6F350EA3), "AF/face box margins jump table value 6 -> code 8's block")
    p.at(0x6F410C3C + 8, H(20, 240), H(320, 40), "element 3204 first bar: pillar -> 320 x 40 (y 0)")
    p.at(0x6F410C3C + 0x1C, H(300, 0, 20, 240), H(0, 200, 320, 40), "element 3204 second bar -> x 0 y 200 w 320 h 40")


def sizes(p):
    """JPEG sizes w x w/2: W/H rows, {code,w,h} lists, size-set ROM images, tables A-H, crop box, area %"""
    rows = [p.u16(tbl + 36 * (CODE - 1), 18) for tbl in (b2.WH_W, b2.WH_H)]
    assert all(abs(6 * w / (7 * h) - 1) < 0.01 for w, h in zip(*rows) if w and h), "not the stock 7:6 rows"
    for tbl, idx, name in ((b2.WH_W, 0, "W"), (b2.WH_H, 1, "H")):
        a, row = tbl + 36 * (CODE - 1), rows[idx]
        assert all((v != 0) == (c in b2.COLS) for c, v in enumerate(row)), (name, row)
        p.at(a, H(*row), H(*(size(b2.COLS[c])[idx] if c in b2.COLS else 0 for c in range(18))), f"{name} table row code 6: 2:1 sizes")
    ent, a = {}, b2.KEY_LISTS
    while (kl := struct.unpack_from("<II", p.s0, a - BASE))[0] != 128:
        ent[kl[0]], a = kl[1], a + 8
    assert sorted(ent) == [0, 1] + list(range(4, 18)), sorted(ent)
    for k in sorted(b2.LIST_KEYS + (4,)):
        a = ent[k]
        while p.u16(a)[0] != CODE:                             # records {code u16, 0, w u16, h u16}, terminator code 128
            assert p.u16(a)[0] != 128, k
            a += 8
        w, h = size(320 if k == 4 else b2.COLS[k])
        p.at(a + 4, old76(p, a + 4), H(w, h), f"size list key {k} code 6: 2:1 {w}x{h}")
    for w, bases in b2.SET_BASES.items():
        for b in bases:
            p.at(b + 4 * CODE, old76(p, b + 4 * CODE), H(*size(w)), f"size set {w} (ROM image {b:#x}) code 6: {w}x{w // 2}")
    for addr, old, new, name in ((0x6F5AE06A, 72, 80, "grid width A"), (0x6F5AE07C, 60, 40, "grid height B"),
                                 (0x6F5AE08E, 280, 320, "frame width C"), (0x6F5AE0A0, 240, 160, "frame height D"),
                                 (0x6F5AE0B2, 3536, 4032, "full-frame W E"), (0x6F5AE0D6, 3024, 2016, "full-frame H F"),
                                 (0x6F5AE14C, 10, 0, "thumb x G"), (0x6F5AE15E, 0, 20, "thumb y H")):
        p.tab(addr, 2, {CODE: (old, new)}, name)
    p.tab(0x6F5AD8F5, 1, {CODE: (18, 15)}, "crop box T2 (U: extrapolated)")
    p.at(0x6F5A3508 + 4 * (CODE - 1), H(18, 18), H(18, 15), "crop box pair table code 6 (U)")
    for r in range(18):                                        # area in % of 4:3 (shots remaining): 0.7 x the stock 7:5 row
        a = 0x6F5ADFC8 + 9 * r
        o6, n = p.s0[a + 5 - BASE], round(p.s0[a + 7 - BASE] * 0.7)
        p.at(a + 5, bytes([o6]), bytes([n]), f"area % row {r} code 6: {o6} -> {n}")


def crop(p):
    """still crop, the three scaled-frame crop jobs (in place), class list, AspectFrame, playback cap"""
    p.at(0x6F5567DD, bytes.fromhex("5f108508f063f90007ca16"), bytes.fromhex("f0628503f90002ca") + rel8(0x6F5567E4, 0x6F55681E) + b"\xcb\xcb",
         "still crop code 6: h*2/3 into the code 8 tail 0x6F55681E")
    for name, at, old, new, tail in (("0x6F56EC85", 0x6F56ECE2, "f8bd60f90107ca15", "f8bd5e8002", 0x6F56ECBB),
                                     ("0x6F56EFEF", 0x6F56F04E, "f8bc608506f90007ca15", "f8bc5e8502", 0x6F56F02F),
                                     ("0x6F56F967", 0x6F56F9B7, "f0608506f90007ca13", "f0618502", 0x6F56F9A4)):
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        new += b"\xca" + rel8(at + len(new), tail)
        p.at(at, old, new + b"\xcb" * (len(old) - len(new)), f"crop chain {name} code 6: w/2 into the height tail {tail:#x}")
    p.at(0x6F5767DE, rel8(0x6F5767DD, 0x6F5767F4), rel8(0x6F5767DD, 0x6F576801), "class list code 6 -> height-limited 0x6F576801")
    p.at(0x6F5ADB58 + 4 * (CODE - 1), u32(0x6F572391), u32(0x6F572368), "AspectFrame jump table code 6 -> height handler")
    s = p.stub(lambda a: bytes.fromhex("861efaca000ac107") + b2.jmp32(a + 8, 0x6F54FF33) + bytes.fromhex("2c000af0702c0005") + b2.jmp32(a + 21, 0x6F54FF2F),
               "playback cap code 6: w > 2560 -> 2560 x 1280, else the rounding tail 0x6F54FF33")
    p.hook(0x6F54FEE7, bytes.fromhex("861efacac008c3072cc008ca38"), s, "playback cap code 6 block -> stub (was w > 2240 -> 2240 x 1920)")


def text(s1):
    """English text 547 (GUI 603) 'A9' -> '2:1' (12 B: its slot and 2 B of text 548 'B0'); 548 becomes 'B' in the 8 B left (no stock record is empty)"""
    E, R, TAB = 0x1EF800, 0xAFE5F120, 0x21F914
    ptr = lambda t: struct.unpack_from("<I", s1, TAB + 16 * t)[0]
    rec = lambda s: H(len(s), 1) + s.encode("utf-16-le") + H(0)
    a = E + ptr(547) - R
    assert ptr(548) - ptr(547) == 10 and s1[a:a + 20] == rec("A9") + rec("B0")
    op = lambda off, new, note: {"block": 1, "offset": f"{off:#x}", "expect": s1[off:off + len(new)].hex(), "new": new.hex(), "note": note}
    return [op(a, rec("2:1"), "English text 547 (GUI 603) 'A9' -> '2:1' (#57)"),
            op(a + 12, rec("B"), "English text 548 (GUI 604) 'B0' -> 'B', 2 B later (#57)"),
            op(TAB + 16 * 548, u32(ptr(548) + 2), "text table entry 548 pointer -> the moved record (#57)")]


def label(ops):
    """the base's English text 534 (GUI 590, every use is by id): 'XPAN' -> 'XPN', in place in its 28-B slot"""
    rec = lambda s: (H(len(s), 1) + s.encode("utf-16-le")).ljust(28, b"\0")
    op = next(o for o in ops if o["block"] == 1 and o["offset"] == "0x21efe6")
    assert op["new"] == rec("XPAN").hex(), "the base's XPAN label changed"
    op["new"], op["note"] = rec("XPN").hex(), "English text 534 (GUI 590) -> 'XPN' (3 chars like 2:1), in place (#57)"


def ar7(spec, s0, s1):
    """the op list: ar6bx without the DROP ops, some of its ops with new values, and the new ops"""
    assert spec.get("sha256") == AR6BX_SHA, "not the ar6bx build"
    drop = {b4.off(a) for a in DROP}
    ops = [dict(o) for o in spec["ops"] if not (o["block"] == 0 and o["offset"] in drop)]
    assert len(ops) == len(spec["ops"]) - len(DROP)
    e, p = b4.Edit(ops), b2.Patch(s0, ops)
    p.stubs = STUBS - b2.CODE[0]
    menus(p, e)
    live_view(p, e)
    sizes(p)
    crop(p)
    label(ops)
    assert b2.CODE[0] + p.stubs == STUBS + 74                  # 22 + 22 + 26 B, each 4-aligned: ends 0x6F1B4BCA
    return ops + p.ops + text(s1) + icons.ops(s1)


def main(out, base=AR6BX):
    spec = json.loads(Path(base).read_text())
    stock = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blocks = unpack(stock)[0]
    sp, patched = b4.finish(spec, stock, ar7(spec, blocks[0].code, blocks[1].code), "e-p1-v26-ar7b")
    sp["description"] = ("E-P1 1.4, #57 panoramic 2:1: ar6bx + a selectable 2:1 on aspect code 6 (menu and Live Control entry, live view "
                         "320x160, JPEG 4032x2016 and every size w x w/2, playback, RAW untouched). Order 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN; the label "
                         "XPAN is shortened to XPN; 2:1, 21:9 and XPN have boxed icons (stock icons 1179 / 1178 / 1176 repainted). Replaces ar7. docs/specs/issue-57-panoramic-2to1.md")
    sp["sha256"] = hashlib.sha256(patched).hexdigest()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "e-p1-v26-ar7b.json").write_text(json.dumps(sp, indent=1) + "\n")
    (out / "p0-ar7b.bin").write_bytes(unpack(patched)[0][0].code)
    print(f"ar7b: ops {len(sp['ops'])}; apply+verify OK; sha256 {sp['sha256']}")
    return sp


if __name__ == "__main__":
    main(*sys.argv[1:])
