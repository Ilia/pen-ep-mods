"""Decode-back checks for build_ar2.py (stage 2): build stage 1 (+ Opus fixes) and stage 2 op lists, apply them to stock, and read
every new value the way the firmware reads it.   python3 -m pytest test_ar2.py -q   (from the directory that holds build_ar2.py)

Expected numbers are written out here independently of the builder (the sizes are the lead's table).  AR2_BASE_OPLIST=<file> skips
rebuilding stage 1 (the Opus-corrected list, 240 ops)."""
import json, os, re, struct, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar1 as A1
import build_ar1_opus as O1
import build_ar2 as B
import make
from oe import unpack

BASE = B.BASE
W21 = {0: (4032, 1728), 2: (160, 68), 3: (1920, 824), 4: (4032, 1728), 5: (640, 272), 6: (1024, 440), 7: (1280, 552),
       8: (1536, 656), 11: (2560, 1096), 13: (3200, 1368), 17: (4032, 1728)}
W65 = {0: (4032, 1488), 2: (160, 60), 3: (1920, 712), 4: (4032, 1488), 5: (640, 240), 6: (1024, 376), 7: (1280, 472),
       8: (1536, 568), 11: (2560, 944), 13: (3200, 1184), 17: (4032, 1488)}
NEW = {8: W21, 9: W65}


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar2")
    base = os.environ.get("AR2_BASE_OPLIST")
    if base:
        base = Path(base)
    else:
        A1.main(out / "s1")
        O1.main(out / "s1" / "e-p1-ar1-oplist.json", out / "opus")
        base = out / "opus" / "e-p1-ar1-opus-oplist.json"
    B.main(base, out / "s2")
    s1 = json.loads(base.read_text())
    s2 = json.loads((out / "s2" / "e-p1-ar2-oplist.json").read_text())
    st = (B.ROOT / "firmware" / s2["stock"]).read_bytes()
    stock0 = unpack(st)[0][0].code
    p1 = unpack(make.apply(st, s1["ops"])[0])[0][0].code
    p2 = (out / "s2" / "p0-ar2.bin").read_bytes()
    return {"s1": s1, "s2": s2, "stock": stock0, "p1": p1, "p2": p2}


def u16s(c, a, n=1): return struct.unpack_from(f"<{n}H", c, a - BASE)
def u32(c, a): return struct.unpack_from("<I", c, a - BASE)[0]


def test_stage1_ops_untouched(img):
    n = len(img["s1"]["ops"])
    assert n == 240 and img["s2"]["ops"][:n] == img["s1"]["ops"] and len(img["s2"]["ops"]) > n


def test_every_op_asserts_stock_and_changes(img):
    new = img["s2"]["ops"][240:]
    assert len(new) == 98
    for o in new:
        off = int(o["offset"], 16)
        n = len(o["new"]) // 2
        assert img["stock"][off:off + n].hex() == o["expect"] and o["expect"] != o["new"] and o["note"]


def test_only_listed_bytes_differ(img):
    """Block 0 differs from stage 1 exactly in the new ops' ranges."""
    ranges = [(int(o["offset"], 16), len(o["new"]) // 2) for o in img["s2"]["ops"][240:]]
    diff = {i for i in range(len(img["p1"])) if img["p1"][i] != img["p2"][i]}
    cover = {i for off, n in ranges for i in range(off, off + n)}
    assert diff <= cover and len(diff) > 300
    assert len(cover) == sum(n for _, n in ranges)                      # no overlaps


def test_wh_rows(img):
    p = img["p2"]
    for code in (8, 9):
        w = u16s(p, B.WH_W + 36 * (code - 1), 18)
        h = u16s(p, B.WH_H + 36 * (code - 1), 18)
        for c in range(18):
            assert (w[c], h[c]) == NEW[code].get(c, (0, 0)), (code, c)
        for c, (cw, ch) in NEW[code].items():
            assert cw % 16 == 0 or cw == 160 and ch % 4 == 0                  # stock widths are multiples of 16 (thumbnail 160 excepted)
            assert ch % 8 == 0 or cw == 160
    for code in range(1, 8):                                                  # rows 1-7 untouched
        assert u16s(p, B.WH_W + 36 * (code - 1), 18) == u16s(img["p1"], B.WH_W + 36 * (code - 1), 18)


def test_ratio_of_rows(img):
    p = img["p2"]
    for code, (num, den) in ((8, (21, 9)), (9, (65, 24))):
        for c in (0, 3, 5, 6, 7, 8, 11, 13, 17):
            w, h = u16s(p, B.WH_W + 36 * (code - 1) + 2 * c)[0], u16s(p, B.WH_H + 36 * (code - 1) + 2 * c)[0]
            err = abs(w / h - num / den) / (num / den)
            assert err < (0.017 if (code, c) == (9, 5) else 0.009), (code, c, w, h)     # <= 0.9 % off the exact ratio; 640 x 240 (8-row grid) is 1.6 %


def lists(p):
    out, a = {}, 0x6F3EEB8C
    while u32(p, a) != 128:
        out[u32(p, a)] = u32(p, a + 4)
        a += 8
    return out


def rec(p, lst, code):
    while True:
        c, z, w, h = u16s(p, lst, 4)
        if c == 128:
            return None
        if c == code:
            return (w, h)
        lst += 8


def test_size_lists_match_rows(img):
    p, ent = img["p2"], lists(img["p2"])
    keymap = {0: 0, 17: 17, 13: 13, 11: 11, 8: 8, 7: 7, 6: 6, 5: 5}
    for code in (8, 9):
        for k, col in keymap.items():
            assert rec(p, ent[k], code) == NEW[code][col], (k, code)
        assert rec(p, ent[1], code) == (1920, 1080)                                       # HD size list untouched
    assert rec(p, ent[4], 8) == (336, 144) and rec(p, ent[4], 9) == (304, 112)
    for code in range(1, 8):
        for k in ent:
            assert rec(p, ent[k], code) == rec(img["p1"], ent[k], code)


def test_ram_sets(img):
    p = img["p2"]
    sets = {1920: [0x6F344930], 1280: [0x6F344958, 0x6F344A24], 640: [0x6F3449F8, 0x6F344A4C], 320: [0x6F344980, 0x6F344A74],
            160: [0x6F3449A8, 0x6F3449D0, 0x6F344A9C]}
    exp = {1920: ((1920, 824), (1920, 712)), 1280: ((1280, 552), (1280, 472)), 640: ((640, 272), (640, 240)),
           320: ((336, 144), (304, 112)), 160: ((160, 68), (160, 60))}
    for w, bases in sets.items():
        for b in bases:
            assert u16s(p, b + 32, 2) == exp[w][0] and u16s(p, b + 36, 2) == exp[w][1], hex(b)
            assert [u16s(p, b + 4 * c, 2) for c in range(8)] == [u16s(img["p1"], b + 4 * c, 2) for c in range(8)]
    # 160-wide sets equal the W/H thumbnail column, 1920 / 1280 / 640 the columns 3 / 7 / 5
    for code, d in NEW.items():
        assert (u16s(p, B.WH_W + 36 * (code - 1) + 4)[0], u16s(p, B.WH_H + 36 * (code - 1) + 4)[0]) == d[2]
        assert d[3] == exp[1920][code - 8] and d[7] == exp[1280][code - 8] and d[5] == exp[640][code - 8]


def test_per_code_tables(img):
    p = img["p2"]
    g = lambda a, i: u16s(p, a + 2 * i)[0]
    assert [g(0x6F5AE06A, i) for i in (7, 8)] == [80, 80]                      # grid width
    assert [g(0x6F5AE07C, i) for i in (7, 8)] == [34, 29]                      # grid height: 60 * 1728 / 3024, 60 * 1488 / 3024
    assert [g(0x6F5AE08E, i) for i in (7, 8)] == [320, 320]
    assert [g(0x6F5AE0A0, i) for i in (7, 8)] == [137, 118]                     # 320 * 3 / 7, 320 * 24 / 65
    assert [g(0x6F5AE0B2, i) for i in (7, 8)] == [4032, 4032] and [g(0x6F5AE0D6, i) for i in (7, 8)] == [1728, 1488]
    assert [g(0x6F5AE14C, i) for i in (7, 8)] == [0, 0] and [g(0x6F5AE15E, i) for i in (7, 8)] == [26, 30]   # (120 - 68) / 2, (120 - 60) / 2
    assert list(p[0x6F5AD8EC - BASE + 7:0x6F5AD8EC - BASE + 9]) == [18, 18] and list(p[0x6F5AD8F5 - BASE + 7:0x6F5AD8F5 - BASE + 9]) == [14, 13]
    assert [u16s(p, 0x6F5A3508 + 4 * c, 2) for c in (7, 8)] == [(18, 14), (18, 13)]
    for c in range(7):                                                          # other codes untouched
        assert g(0x6F5AE06A, c) == u16s(img["p1"], 0x6F5AE06A + 2 * c)[0]
        assert u16s(p, 0x6F5A3508 + 4 * c, 2) == u16s(img["p1"], 0x6F5A3508 + 4 * c, 2)
    for r in range(18):                                                         # area % (shots remaining)
        a = 0x6F5ADFC8 + 9 * r
        assert list(p[a - BASE + 7:a - BASE + 9]) == [round(img["p1"][a - BASE + 7] * 0.6), round(img["p1"][a - BASE + 8] * 0.875)]
    assert list(p[0x6F5ADFC8 - BASE:0x6F5ADFC8 - BASE + 9]) == [100, 88, 75, 75, 93, 87, 90, 57, 49]


def jmp_target(p, a):
    assert p[a - BASE] == 0xDC
    return a + struct.unpack_from("<i", p, a - BASE + 1)[0]


STUBS = {   # hook address -> (stub bytes before the jmp, jump target)
    0x6F5567F3: (bytes.fromhex("f0628541f90020"), 0x6F55681E),
    0x6F56ECF4: (bytes.fromhex("f8bd5e8041f90118"), 0x6F56ECBB),
    0x6F56F062: (bytes.fromhex("f8bc5e8541f90018"), 0x6F56F02F),
    0x6F56F9C9: (bytes.fromhex("f0618541f90018"), 0x6F56F9A4),
}


def test_crop_hooks_and_stubs(img):
    p = img["p2"]
    for hook, (body, tail) in STUBS.items():
        stub = jmp_target(p, hook)
        assert B.CODE[0] <= stub < B.CODE[1]
        assert p[stub - BASE:stub - BASE + len(body)] == body and jmp_target(p, stub + len(body)) == tail, hex(hook)
        pad = {0x6F5567F3: 2, 0x6F56ECF4: 2, 0x6F56F062: 4, 0x6F56F9C9: 1}[hook]
        assert p[hook - BASE + 5:hook - BASE + 5 + pad] == b"\xcb" * pad
    # the arithmetic the stubs and in-place edits do: h = w * N / D
    assert 4032 * 24 // 65 == 1488 and 3024 * 32 // 65 == 1488 and 3024 * 4 // 7 == 1728 and 4032 * 3 // 7 == 1728
    assert p[0x6F556819 - BASE:0x6F556819 - BASE + 5] == bytes.fromhex("8507f90004")        # 3024 * 4 / 7
    for a in (0x6F56ECC7, 0x6F56F02A, 0x6F56F99F):
        assert p[a - BASE:a - BASE + 3] == bytes.fromhex("84e0e4")                          # w + w + w, then / 7
    for a in (0x6F56ECCC, 0x6F56F02D, 0x6F56F9A2):
        assert p[a - BASE:a - BASE + 2] == bytes.fromhex("8507")


def test_class_list_and_jump_table(img):
    p = img["p2"]
    assert p[0x6F5767E3 - BASE:0x6F5767E7 - BASE] == bytes.fromhex("a009c81c") and 0x6F5767E5 + 0x1C == 0x6F576801   # beq to the height branch
    assert p[0x6F576801 - BASE:0x6F576804 - BASE] == img["stock"][0x6F576801 - BASE:0x6F576804 - BASE]
    jt = [u32(p, 0x6F5ADB58 + 4 * i) for i in range(9)]
    assert jt == [0x6F5723C1, 0x6F572368, 0x6F572368, 0x6F572391, 0x6F572391, 0x6F572391, 0x6F572391, 0x6F572368, 0x6F572368]


def test_playback_caps(img):
    p = img["p2"]
    assert p[0x6F54FF0B - BASE:0x6F54FF1B - BASE] == bytes.fromhex("fa ca 00 0a c3 0c 2c 00 0a f0 70 2c 48 04 ca 16".replace(" ", ""))
    assert (2560, 1096) == (0x0A00, 0x0448)
    stub = jmp_target(p, 0x6F54FF1F)
    body = p[stub - BASE:stub - BASE + 8 + 5 + 8 + 5]
    assert body[:8] == bytes.fromhex("861efaca000ac107") and jmp_target(p, stub + 8) == 0x6F54FF33
    assert body[13:21] == bytes.fromhex("2c000af0702cb003") and jmp_target(p, stub + 21) == 0x6F54FF2F and 0x03B0 == 944
    assert p[0x6F54FF24 - BASE:0x6F54FF2A - BASE] == b"\xcb" * 6
    assert p[0x6F54FEA9 - BASE:0x6F54FEBF - BASE] == img["stock"][0x6F54FEA9 - BASE:0x6F54FEBF - BASE]      # the 16:9 cap (code 3) is untouched


def test_playback_icon_and_text(img):
    p = img["p2"]
    lst = u16s(p, 0x6F4054A4, 9)
    assert lst[5] == A1.G_21_9 and lst[1] == A1.G_65_24 and lst[0] == 1173 and lst[8] == 1389       # code 8 -> +10, code 9 -> +2, 4:3 -> +16
    assert (A1.G_21_9, A1.G_65_24) == (591, 590)


def test_new_code_area_free_in_stage1(img):
    lo, hi = B.CODE
    assert all(x == 0xFF for x in img["p1"][lo - BASE:hi - BASE])
    assert not any(int(o["offset"], 16) + BASE < hi and lo < int(o["offset"], 16) + BASE + len(o["new"]) // 2 for o in img["s1"]["ops"])


def stock_words(img, a, n):
    return struct.unpack_from(f"<{n}H", img["stock"], a - BASE)


def test_stock_rounding_rule(img):
    """Heights are the nearest multiple of 8 (ties to even): reproduces the whole stock 16:9 row."""
    for c, w in B.COLS.items():
        if c != 2:                                                      # column 2 = the 160 wide thumbnail (90 = not a multiple of 8)
            assert B.grid_h(w, (16, 9)) == stock_words(img, B.WH_H + 36 * 2 + 2 * c, 1)[0], c
    assert B.grid_h(4032, (16, 9)) == 2272 and B.grid_h(4032, (21, 9)) == 1728 and B.grid_h(4032, (65, 24)) == 1488
    assert B.grid_h(100, (1, 1), grid=3) == 99 and B.grid_h(100, (1, 1)) == 96 and B.grid_h(90, (2, 1)) == 48     # grid and ratio matter


def test_fit16_reproduces_the_stock_320_set(img):
    ratios = [(4, 3), (3, 2), (16, 9), (6, 6), (5, 4), (7, 6), (6, 5), (7, 5), (3, 4)]
    for code, r in enumerate(ratios, 1):
        assert B.fit16(r) == stock_words(img, 0x6F344980 + 4 * code, 2), r
    assert B.fit16((4, 1), box=(64, 64)) == (64, 16) and B.fit16((1, 4), box=(64, 64)) == (16, 64)     # box and widest-first tie break
    assert B.fit16((1, 1), box=(48, 32)) == (32, 32)


def test_helpers():
    assert B.size_for(4032, 8) == (4032, 1728) and B.size_for(640, 9) == (640, 240) and B.size_for(1280, 8) == (1280, 552)
    assert B.size_for(160, 8) == (160, 68) and B.size_for(160, 9) == (160, 60)
    assert B.jmp32(0x1000, 0x1100) == bytes.fromhex("dc00010000") and B.jmp32(0x1006, 0x1001) == bytes.fromhex("dcfbffffff")
    assert B.u16(0x1234) == b"\x34\x12" and B.u32(0x01020304) == b"\x04\x03\x02\x01" and B.H(1, 2) == b"\x01\x00\x02\x00"


def mk(prior=(), size=0x40000):
    s0 = bytearray(b"\xff" * size)
    for i in range(0x100, 0x140):
        s0[i] = i & 0xFF
    return B.Patch(bytes(s0), list(prior)), s0


def test_patch_at_checks_stock_and_overlap():
    prior = [{"block": 0, "offset": "0x120", "new": "aabb"}, {"block": 1, "offset": "0x130", "new": "cc"},
             {"block": 0, "offset": "0x110", "parts": [{"hex": "0102"}, {"copy": "0x0", "length": 3}]}]
    p, s0 = mk(prior)
    assert p.taken == [(0x120, 2), (0x110, 5)]                          # block 1 is another file region; parts ops count their length
    A = lambda off, n: bytes(s0[off:off + n])
    p.at(BASE + 0x118, A(0x118, 2), b"\x00\x00", "before the parts op")       # 0x118..0x11a is free (0x110..0x115 and 0x120.. taken)
    p.at(BASE + 0x115, A(0x115, 1), b"\x00", "right after the parts op")         # adjacent is fine
    p.at(BASE + 0x122, A(0x122, 1), b"\x00", "right after the prior op")
    p.at(BASE + 0x130, A(0x130, 2), b"\x00\x00", "a block 1 op does not block block 0")
    assert p.ops[-1] == {"block": 0, "offset": "0x130", "expect": A(0x130, 2).hex(), "new": "0000", "note": "a block 1 op does not block block 0"}
    for bad_off, n in ((0x11F, 2), (0x121, 1), (0x112, 1), (0x114, 1), (0x118, 2)):       # touches a prior op, a new op, or the parts op
        with pytest.raises(AssertionError, match="overlaps"):
            p.at(BASE + bad_off, A(bad_off, n), bytes([0xEE]) * n, "x")
    with pytest.raises(AssertionError):                                  # wrong stock bytes
        p.at(BASE + 0x140, b"\x01", b"\x02", "x")
    with pytest.raises(AssertionError):                                  # no change
        p.at(BASE + 0x140, b"\xff", b"\xff", "x")
    with pytest.raises(AssertionError):                                  # length differs
        p.at(BASE + 0x140, b"\xff", b"\x01\x02", "x")
    assert p.u16(BASE + 0x100) == (0x0100,) and p.u16(BASE + 0x102, 2) == (0x0302, 0x0504)


def test_patch_stub_hook_tab(monkeypatch):
    p, s0 = mk()
    a1 = p.stub(lambda a: b"\x01\x02\x03", "one")
    a2 = p.stub(lambda a: bytes([a & 0xFF]) * 2, "two")
    assert (a1, a2) == (B.CODE[0], B.CODE[0] + 4) and p.stubs == 6        # 4-byte aligned, `stubs` = bytes used including padding
    off = B.CODE[0] - BASE
    assert [o["offset"] for o in p.ops] == [f"{off:#x}", f"{off + 4:#x}"] and p.ops[0]["expect"] == "ffffff" and p.ops[0]["new"] == "010203"
    p.hook(BASE + 0x100, bytes(s0[0x100:0x108]), 0x6F1B4B00, "h")
    assert p.ops[-1]["new"] == (B.jmp32(BASE + 0x100, 0x6F1B4B00) + b"\xcb" * 3).hex()
    p.tab(BASE + 0x108, 2, {2: (0x0B0A, 0x1234)}, "t2")
    p.tab(BASE + 0x110, 1, {3: (0x12, 0x99)}, "t1")
    assert p.ops[-2]["offset"] == "0x10a" and p.ops[-2]["new"] == "3412" and p.ops[-1]["offset"] == "0x112" and p.ops[-1]["new"] == "99"
    monkeypatch.setattr(B, "CODE", (B.CODE[0], B.CODE[0] + 8))
    with pytest.raises(AssertionError):
        p.stub(lambda a: b"\x00" * 4, "too much")


def test_check_free():
    lo, hi = B.CODE
    s0 = bytearray(b"\xff" * (hi - BASE + 0x100))
    B.check_free(bytes(s0), bytes(s0))
    for which in ("stock", "v25"):
        a, b = bytearray(s0), bytearray(s0)
        (a if which == "stock" else b)[lo - BASE + 5] = 0
        with pytest.raises(AssertionError):
            B.check_free(bytes(a), bytes(b))
    v0 = bytearray(s0)
    struct.pack_into("<I", v0, 0x2000, 0x6F000000 | (lo + 0x10) & 0xFFFFFF)         # a pointer into the new code area
    with pytest.raises(AssertionError):
        B.check_free(bytes(s0), bytes(v0))
    last = bytearray(s0)
    last[hi - BASE - 1] = 0                                                         # the last byte of the area counts
    with pytest.raises(AssertionError):
        B.check_free(bytes(last), bytes(s0))
    assert B.CODE[0] % 4 == 0 and B.CODE == (0x6F1B4B00, 0x6F1B5F00)


def test_patch_boundaries(monkeypatch):
    """A new op may sit right before / after a prior op; a stub may fill the code area exactly but not by one byte more."""
    p, s0 = mk([{"block": 0, "offset": "0x120", "new": "aabb"}])
    p.at(BASE + 0x11F, bytes(s0[0x11F:0x120]), b"\x00", "ends where the prior op starts")
    p.at(BASE + 0x122, bytes(s0[0x122:0x123]), b"\x00", "starts where the prior op ends")
    with pytest.raises(AssertionError, match="overlaps"):
        p.at(BASE + 0x11E, bytes(s0[0x11E:0x120]), b"\x00\x00", "x")
    monkeypatch.setattr(B, "CODE", (B.CODE[0], B.CODE[0] + 12))
    p, _ = mk()
    p.stub(lambda a: b"\x01" * 12, "fills the area exactly")
    p2, _ = mk()
    with pytest.raises(AssertionError):
        p2.stub(lambda a: b"\x01" * 13, "one byte too many")


def test_check_free_ranges(monkeypatch):
    lo, hi = B.CODE
    s0 = b"\xff" * (hi - BASE + 0x100)
    monkeypatch.setattr(A1, "NEVER", [(lo - 0x100, lo)])               # a neighbour that ends where the area starts is fine
    monkeypatch.setattr(A1, "OTHERS", [(hi, hi + 0x100)])              # ... and one that starts where it ends
    B.check_free(s0, s0)
    monkeypatch.setattr(A1, "OTHERS", [(hi - 1, hi + 0x100)])
    with pytest.raises(AssertionError):
        B.check_free(s0, s0)
    monkeypatch.setattr(A1, "OTHERS", [])
    monkeypatch.setattr(A1, "NEVER", [(lo - 0x100, lo + 1)])
    with pytest.raises(AssertionError):
        B.check_free(s0, s0)
    monkeypatch.setattr(A1, "NEVER", [])
    monkeypatch.setattr(A1, "RAM", hi)                                  # the area must lie below the runtime variables
    with pytest.raises(AssertionError):
        B.check_free(s0, s0)


def test_lists_rejects_a_missing_code(img, monkeypatch):
    st = img["stock"]
    p = B.Patch(st, [])
    monkeypatch.setitem(B.RATIO, 10, (1, 1))                           # no list has a record for code 10
    with pytest.raises(AssertionError):
        B.lists(p)


def test_cli(monkeypatch):
    seen = []
    monkeypatch.setattr(B, "main", lambda a, b: seen.append((a, b)))
    B.cli(["x", "in.json", "outdir"])
    assert seen == [(Path("in.json"), Path("outdir"))]
