"""Checks for build_ar7.py (#57, 2:1 on aspect code 6).  Every expected value is written out by hand from docs/specs/issue-57-panoramic-2to1.md.
    nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar7.py -q
The tests named *ops*, *refuses*, *rel8*, *old76* need no firmware build (about 10 s); the rest build the base and the new image."""
import contextlib, copy, io, json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar7 as B
import build_ar1 as A1
import build_ar4 as b4
import make
from oe import unpack

BASE = 0x6F191420
SPEC = b4.ROOT / "builds" / "e-p1-v26-ar7b.json"
W_ROW = [4032, 0, 160, 1920, 4032, 640, 1024, 1280, 1536, 0, 0, 2560, 0, 3200, 0, 0, 0, 4032]
H_ROW = [2016, 0, 80, 960, 2016, 320, 512, 640, 768, 0, 0, 1280, 0, 1600, 0, 0, 0, 2016]
SIZE_LISTS = {0x6F3EE6B0: (4032, 2016), 0x6F3EEB18: (320, 160), 0x6F3EEAC8: (640, 320), 0x6F3EEA78: (1024, 512), 0x6F3EEA28: (1280, 640),
              0x6F3EE9D8: (1536, 768), 0x6F3EE8E8: (2560, 1280), 0x6F3EE848: (3200, 1600), 0x6F3EE708: (4032, 2016)}
SETS = {0x6F344948: (1920, 960), 0x6F344970: (1280, 640), 0x6F344A3C: (1280, 640), 0x6F344A10: (640, 320), 0x6F344A64: (640, 320),
        0x6F344998: (320, 160), 0x6F344A8C: (320, 160), 0x6F3449C0: (160, 80), 0x6F3449E8: (160, 80), 0x6F344AB4: (160, 80)}
A_H = {0x6F5AE074: 80, 0x6F5AE086: 40, 0x6F5AE098: 320, 0x6F5AE0AA: 160, 0x6F5AE0BC: 4032, 0x6F5AE0E0: 2016, 0x6F5AE156: 0, 0x6F5AE168: 20}
AREA = bytes.fromhex("42424241 4A4A4040 40424245 42454242 4242")
ICONS = [(1, 1389), (3, 1172), (2, 1173), (4, 1177), (5, 1175), (6, 1179), (8, 1178), (9, 1176)]       # 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN (the last three: repainted stock icons)
# block 1: (offset, length) of the icon edits, merged where they touch (table words, pixel data, records)
ICON_SPANS = [(0x73BC, 8), (0x73CC, 8), (0x73D8, 4), (0x41D6C, 128), (0x41E44, 24), (0x41F50, 120), (0x42030, 124), (0x7D0B4, 280), (0x7D2E8, 268), (0x7D400, 272)]
TEXTS = [(1, 569), (3, 568), (2, 570), (4, 571), (5, 593), (6, 603), (8, 591), (9, 590)]
# base ops that get a new value: address -> new bytes (the two long ones are checked field by field)
REVALUED = {0x6F4A540C: "00b0336f", 0x6F4A5414: "0800", 0x6F44B3B2: "0900", 0x6F44B3B8: "30b0336f", 0x6F459206: "0800", 0x6F45920C: "54b0336f",
            0x6F4476CE: "0800", 0x6F4476D4: "54b0336f", 0x6F40EC6E: "0800", 0x6F40EC74: "54b0336f", 0x6F45A15A: "0800", 0x6F45A160: "54b0336f",
            0x6F40ECAA: "0700", 0x6F40ECB0: "74b0336f",
            0x6F457F90: "9804", 0x6F4054A6: "9804"}                 # code 9: text 590 -> icon 1176
DROPPED = [0x6F33A100, 0x6F33A108, 0x6F33A128, 0x6F33A148, 0x6F33A164, 0x6F5331F0, 0x6F533730, 0x6F458080, 0x6F4054AE]
# every block 0 byte that may differ from ar6bx: (address, length); all of them are cells of code 6, list / count fields, or new space
RANGES = ([(0x6F1B4B80, 22), (0x6F1B4B98, 22), (0x6F1B4BB0, 26), (0x6F33A100, 0x7C), (0x6F33A1BA, 2), (0x6F33A1C0, 4), (0x6F33A1EA, 2),
           (0x6F33A1F0, 4), (0x6F33A262, 10), (0x6F33B000, 0x90), (0x6F3E57F8, 4), (0x6F401B6C, 2), (0x6F4054AE, 2), (0x6F410C44, 4),
           (0x6F410C58, 8), (0x6F439D52, 2), (0x6F44378E, 2), (0x6F458080, 2), (0x6F5323A0, 1), (0x6F53247F, 1), (0x6F5331EA, 8),
           (0x6F53372A, 8), (0x6F54FEE7, 13), (0x6F5567DD, 11), (0x6F56ECE2, 8), (0x6F56F04E, 10), (0x6F56F9B7, 9), (0x6F5767DE, 1),
           (0x6F59527A, 2), (0x6F595AEC, 4), (0x6F595B3C, 4), (0x6F5A351C, 4), (0x6F5AD36C, 8), (0x6F5AD48C, 16), (0x6F5AD8FA, 1),
           (0x6F5ADB6C, 4), (0x6F5ADD64, 36), (0x6F5ADEA8, 36)]
          + [(a, len(v) // 2) for a, v in REVALUED.items()] + [(a, 4) for a in list(SIZE_LISTS) + list(SETS)] + [(a, 2) for a in A_H]
          + [(0x6F5ADFCD + 9 * r, 1) for r in range(18)])


@pytest.fixture(scope="module")
def s():
    """stock blocks 0 and 1, the base spec and the generated op list (no firmware build)"""
    spec = json.loads(B.AR6BX.read_text())
    st = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blocks = unpack(st)[0]
    return {"spec": spec, "stock": st, "s0": blocks[0].code, "s1": blocks[1].code, "ops": B.ar7(spec, blocks[0].code, blocks[1].code)}


@pytest.fixture(scope="module")
def img(s):
    """decoded blocks of ar6bx and of builds/e-p1-v26-ar7b.json"""
    blk = lambda ops: [b.code for b in unpack(make.apply(s["stock"], ops)[0])[0]]
    return {"base": blk(s["spec"]["ops"]), "new": blk(json.loads(SPEC.read_text())["ops"])}


def u16s(img, a, n): return list(struct.unpack_from(f"<{n}H", img, a - BASE))
def u32(img, a): return struct.unpack_from("<I", img, a - BASE)[0]
def by_addr(ops): return {int(o["offset"], 16) + BASE: o for o in ops if o["block"] == 0}


def run(img, pc, idx, ends):
    """follow `cmp imm8,dN` / beq / bne / blt / bra / jmp rel32 / nop from pc with the compared register = idx, to one of `ends`"""
    last = None
    for _ in range(40):
        if pc in ends:
            return pc
        op, arg = img[pc - BASE], img[pc + 1 - BASE]
        rel = arg - 256 if arg > 127 else arg
        if op in (0xAA, 0xBF): last, pc = arg, pc + 2
        elif op in (0xC8, 0xC9, 0xC0): pc = pc + rel if {0xC8: idx == last, 0xC9: idx != last, 0xC0: idx < last}[op] else pc + 2
        elif op == 0xCA: pc += rel
        elif op == 0xDC: pc += struct.unpack_from("<i", img, pc + 1 - BASE)[0]
        elif op == 0xCB: pc += 1
        else: break
    raise AssertionError(f"left the chain at {pc:#x}")


# ---------------------------------------------------------------- no firmware build

def test_ops_equal_the_pinned_spec(s):
    pinned = json.loads(SPEC.read_text())
    assert s["ops"] == pinned["ops"] and len(s["ops"]) == 439 and pinned["name"] == "e-p1-v26-ar7b" and "#57" in pinned["description"]
    assert pinned["sha256"] == "5d2f11c1aad019eb3d1340a574fe63482be2475cc3e9dcf49eb907cf635156e3" and pinned["stock"] == s["spec"]["stock"]


def test_ops_are_ar6bx_minus_nine_plus_96_with_18_new_values(s):
    key = lambda o: (o["block"], int(o["offset"], 16))
    old, new = {key(o): o for o in s["spec"]["ops"]}, {key(o): o for o in s["ops"]}
    assert len(old) == 352 and len(new) == 439
    assert sorted(k[1] + BASE for k in old if k not in new) == sorted(DROPPED)
    assert len([k for k in new if k not in old]) == 96 and sum(k[0] == 1 for k in new if k not in old) == 17      # block 1: 3 text ops, 14 icon ops
    assert new[(1, 0x21EFE6)] == dict(old[(1, 0x21EFE6)], new="03000100580050004e00" + "00" * 18, note="English text 534 (GUI 590) -> 'XPN' (3 chars like 2:1), in place (#57)")
    changed = {k[1] + BASE: new[k] for k in old if k in new and old[k] != new[k] and k[0] == 0}
    assert set(changed) == set(REVALUED) | {0x6F33A17C, 0x6F33A230}
    assert {a: o["new"] for a, o in changed.items() if a in REVALUED} == REVALUED
    assert all(o["expect"] == old[(0, a - BASE)]["expect"] and "#57" in o["note"] for a, o in changed.items())
    # every other base op is the same dict, in the same order, in front of the new ones
    kept = [o for o in s["spec"]["ops"] if key(o) in new]
    assert [key(o) for o in s["ops"][:343]] == [key(o) for o in kept] and all(o["note"] for o in s["ops"])


def test_ops_long_values(s):
    n = by_addr(s["ops"])
    el, old = bytes.fromhex(n[0x6F33A17C]["new"]), bytes.fromhex(by_addr(s["spec"]["ops"])[0x6F33A17C]["new"])
    assert len(el) == 168 and [i for i in range(168) if el[i] != old[i]] == [62, 68, 69, 110, 116, 117]
    assert el[62:64] == el[110:112] == b"\x09\x00" and el[68:72] == el[116:120] == bytes.fromhex("0cb0336f")
    t = bytes.fromhex(n[0x6F33A230]["new"])
    assert [struct.unpack_from("<5H", t, 10 * i) for i in range(9)] == [
        (1, 320, 240, 0, 0), (2, 320, 212, 0, 14), (3, 320, 180, 0, 30), (4, 240, 240, 40, 0), (5, 304, 240, 8, 0),
        (6, 320, 160, 0, 40), (960, 180, 640, 326, 640), (8, 320, 138, 0, 51), (9, 320, 118, 0, 61)]
    assert n[0x6F33B000]["new"] == "0103020405060809ff" and n[0x6F33B000]["expect"] == "ff" * 9
    assert n[0x6F1B4B80]["new"] == "aa02c80aaa05c806aa07c007dc66e63700dca0e63700"
    assert n[0x6F1B4B98]["new"] == "aa02c80aaa05c806aa07c007dc8eeb3700dcbeeb3700"
    assert n[0x6F1B4BB0]["new"] == "861efaca000ac107dc7bb339002c000af0702c0005dc6ab33900"
    assert [(o["offset"], o["expect"], o["new"]) for o in s["ops"] if o["block"] == 1 and "#57" in o["note"] and int(o["offset"], 16) > 0x100000] == [       # (the icon ops: test_icons.py)
        ("0x21efe6", "0b0001003100300030006d006d00d7003100350030006d006d000000", "03000100580050004e00" + "00" * 18),       # 'XPN' in the base's 28-B slot
        ("0x21f092", "020001004100390000000200", "0300010032003a0031000000"), ("0x21f09e", "0100420030000000", "0100010042000000"),
        ("0x221b54", "bce9e8af", "bee9e8af")]


def test_refuses_another_base_and_changed_base_values(s):
    with pytest.raises(AssertionError, match="ar6bx"):
        B.ar7(json.loads((b4.ROOT / "builds" / "e-p1-v26-ar6x.json").read_text()), s["s0"], s["s1"])
    with pytest.raises(AssertionError, match="ar6bx"):
        B.ar7({k: v for k, v in s["spec"].items() if k != "sha256"}, s["s0"], s["s1"])
    for addr in list(REVALUED) + [0x6F33A17C, 0x6F33A230]:
        sp = copy.deepcopy(s["spec"])
        o = by_addr(sp["ops"])[addr]
        o["new"] = "ee" * (len(o["new"]) // 2)
        with pytest.raises(AssertionError):
            B.ar7(sp, s["s0"], s["s1"])
    for new in ("040001005800500041004d00" + "00" * 16, "040001005800500041004e00" + "00" * 15):    # the base's label is not "XPAN", or not in a 28-B slot
        sp = copy.deepcopy(s["spec"])
        next(o for o in sp["ops"] if o["block"] == 1 and o["offset"] == "0x21efe6")["new"] = new
        with pytest.raises(AssertionError, match="^the base's XPAN label changed$"):
            B.ar7(sp, s["s0"], s["s1"])
    sp = copy.deepcopy(s["spec"])
    sp["ops"] = [o for o in sp["ops"] if int(o["offset"], 16) + BASE != 0x6F5331F0]       # an op to drop is missing
    with pytest.raises(AssertionError):
        B.ar7(sp, s["s0"], s["s1"])


@pytest.mark.parametrize("addr", [0x6F33B000, 0x6F1B4B80, 0x6F59527A, 0x6F5331EA, 0x6F5567DD, 0x6F56F9B7, 0x6F54FEE7, 0x6F5AD36C, 0x6F5AE074,
                                  0x6F5A351C, 0x6F3EEB18, 0x6F344949, 0x6F5ADD64 + 3 * 2 + 1, 0x6F5ADEA8 + 1 * 2])
def test_refuses_a_changed_stock_byte(s, addr):
    """(0x6F344949 and 0x6F5ADD6B are high bytes of a width: the 7:6 check of the sizes read from the image has 1 % of slack)"""
    s0 = bytearray(s["s0"])
    s0[addr - BASE] ^= 0x10
    with pytest.raises(AssertionError):
        B.ar7(s["spec"], bytes(s0), s["s1"])


def test_refuses_a_no_op_edit_and_other_texts(s):
    s0 = bytearray(s["s0"])
    struct.pack_into("<18H", s0, 0x6F5ADD64 - BASE, *W_ROW)                               # the W row is already 2:1
    with pytest.raises(AssertionError, match="7:6 rows"):
        B.ar7(s["spec"], bytes(s0), s["s1"])
    s0 = bytearray(s["s0"])
    s0[0x6F5ADFCD - BASE] = 0x42                                                          # area % of row 0 already has the new value
    with pytest.raises(AssertionError, match="area % row 0"):
        B.ar7(s["spec"], bytes(s0), s["s1"])
    for off in (0x21F096, 0x21F0A0, 0x221B54):                                            # 'A9', 'B0', the pointer of text 548
        s1 = bytearray(s["s1"])
        s1[off] ^= 1
        with pytest.raises(AssertionError):
            B.text(bytes(s1))


def test_rel8_and_old76():
    assert B.rel8(0x100, 0x17F) == b"\x7f" and B.rel8(0x100, 0x80) == b"\x80" and B.rel8(0x100, 0x100) == b"\x00" and B.rel8(5, 4) == b"\xff"
    for to in (0x180, 0x7F):
        with pytest.raises(AssertionError):
            B.rel8(0x100, to)
    p = type("P", (), {"u16": lambda self, a, n: {1: (3536, 3024), 2: (224, 192), 3: (320, 240), 4: (160, 134), 5: (140, 122)}[a]})()
    assert B.old76(p, 1) == struct.pack("<2H", 3536, 3024) and B.old76(p, 2) == struct.pack("<2H", 224, 192)
    for a in (3, 4, 5):                                                                   # 4:3, and 2 % off 7:6 either way
        with pytest.raises(AssertionError):
            B.old76(p, a)
    assert B.size(4032) == (4032, 2016) and B.size(160) == (160, 80)


# ---------------------------------------------------------------- on the built image

def test_exact_diff_against_ar6bx(img):
    b, n = img["base"], img["new"]
    d = {BASE + i for i in range(len(n[0])) if n[0][i] != b[0][i]}
    cover = {a + i for a, ln in RANGES for i in range(ln)}
    assert d <= cover and all(any(a + i in d for i in range(ln)) for a, ln in RANGES) and len(d) == 598
    assert len(cover) == sum(ln for _, ln in RANGES)                                      # no range listed twice
    d1 = [i for i in range(len(n[1])) if n[1][i] != b[1][i]]
    assert [i for i in d1 if i > 0x100000] == [0x21EFE6, 0x21EFEE, 0x21EFF0, 0x21F092, 0x21F096, 0x21F098, 0x21F09A, 0x21F09C, 0x21F0A0, 0x21F0A2, 0x221B54]
    icon = {a + i for a, ln in ICON_SPANS for i in range(ln)}
    assert {i for i in d1 if i < 0x100000} <= icon and all(any(a + i in d1 for i in range(ln)) for a, ln in ICON_SPANS) and len(icon) == 1236
    assert n[2] == b[2] and n[3] == b[3] and len(n) == 4


def test_lists_and_elements_read_back(img):
    n, pairs = img["new"][0], lambda a, k: [tuple(u16s(n, a + 4 * i, 2)) for i in range(k)]
    assert n[0x6F33B000 - BASE:0x6F33B00C - BASE] == bytes([1, 3, 2, 4, 5, 6, 8, 9, 0xFF, 0xFF, 0xFF, 0xFF])
    assert pairs(0x6F33B00C, 9) == [(51, 22)] + ICONS and pairs(0x6F33B030, 9) == [(51, 0)] + TEXTS
    assert pairs(0x6F33B054, 8) == ICONS and pairs(0x6F33B074, 7) == [(2, 1173), (3, 1172), (4, 1177), (5, 1175), (6, 1179), (8, 1178), (9, 1176)]
    assert set(n[0x6F33B090 - BASE:0x6F33B100 - BASE]) == set(n[0x6F33A100 - BASE:0x6F33A17C - BASE]) == {0xFF}
    assert (u32(n, 0x6F4A540C), u16s(n, 0x6F4A5414, 1)) == (0x6F33B000, [8])
    for rec, count, lst in ((0x6F33A17C + 48, 9, 0x6F33B00C), (0x6F33A17C + 96, 9, 0x6F33B00C), (0x6F44B3A4, 9, 0x6F33B030), (0x6F4591F8, 8, 0x6F33B054),
                            (0x6F4476C0, 8, 0x6F33B054), (0x6F40EC60, 8, 0x6F33B054), (0x6F45A14C, 8, 0x6F33B054), (0x6F40EC9C, 7, 0x6F33B074)):
        assert (u16s(n, rec + 14, 1), u32(n, rec + 20)) == ([count], lst), hex(rec)
    assert u16s(n, 0x6F401B6C, 1) == u16s(n, 0x6F44378E, 1) == [603]                                               # the text of code 6 in the menu and the SCP
    # the icon element of each added code and its playback-info (op 161) entry: 2:1 = 1179 (stock there), 21:9 = 1178 (stock again), XPN = 1176
    assert [u16s(n, a, 1)[0] for a in (0x6F4580B0, 0x6F4054B0, 0x6F458080, 0x6F4054AE, 0x6F457F90, 0x6F4054A6)] == [1179, 1179, 1178, 1178, 1176, 1176]
    assert u16s(n, 0x6F439D52, 1) == [730]
    t = img["new"][1]
    assert t[0x21F092:0x21F0A6] == struct.pack("<10H", 3, 1, ord("2"), ord(":"), ord("1"), 0, 1, 1, ord("B"), 0)       # "2:1", then "B"
    assert t[0x21EFE6:0x21F002] == struct.pack("<14H", 3, 1, ord("X"), ord("P"), ord("N"), *[0] * 9)                  # text 534: "XPN" in the 28-B slot of "XPAN"
    assert [struct.unpack_from("<I", t, 0x221B44 + 16 * i)[0] for i in (0, 1)] == [0xAFE8E9B2, 0xAFE8E9BE]          # texts 547 and 548: file offsets 0x21F092, 0x21F09E


def test_live_view_values_read_back(img):
    n = img["new"][0]
    assert [tuple(n[0x6F595270 - BASE + 2 * i:][:2]) for i in range(10)] == [
        (4, 3), (3, 2), (16, 9), (6, 6), (19, 15), (2, 1), (6, 5), (21, 9), (65, 24), (16, 9)]
    for t, h in ((0x6F595B28, 0x6F533BDD), (0x6F595AD8, 0x6F532C65)):
        e = struct.unpack_from("<9I", n, t - BASE)
        assert e[1] == e[2] == e[5] == e[7] == e[8] == h and h not in (e[0], e[3], e[4], e[6])
    assert u16s(n, 0x6F33A230 + 50, 5) == [6, 320, 160, 0, 40]
    assert u16s(n, 0x6F5AD36C, 4) == [0, 320, 40, 200] and u16s(n, 0x6F5AD48C, 8) == [0, 40, 320, 160, 39, 40, 279, 200]
    assert u32(n, 0x6F3E57F8) == u32(n, 0x6F3E5800) == 0x6F350EA3                         # margins: value 6 = value 8
    assert u16s(n, 0x6F410C44, 2) == [320, 40] and u16s(n, 0x6F410C58, 4) == [0, 200, 320, 40]
    assert 40 + 160 + 40 == 240 and 240 * 1 // (3 * 2) == 40                              # bars + picture; 40 of 60 grid cells


def test_lv_chains_send_index_5_to_the_height_class_and_nothing_else_moves(img):
    b, n = img["base"][0], img["new"][0]
    for start, h, w, other in ((0x6F5331E6, 0x6F5331F2, 0x6F533231, None), (0x6F533726, 0x6F533732, 0x6F533767, None),
                               (0x6F532389, 0x6F5323AB, 0x6F5323D0, 0x6F5323F3), (0x6F532468, 0x6F53248A, 0x6F53249E, 0x6F5324AD)):
        ends = {h, w, other}
        was = [run(b, start, i, ends) for i in range(9)]
        now = [run(n, start, i, ends) for i in range(9)]
        assert [i for i in range(9) if was[i] != now[i]] == [5] and was[5] == w and now[5] == h, hex(start)
        assert [i for i in range(9) if now[i] == h] == [1, 2, 5, 7, 8] and now[6] == w and now[3] == now[4] == w
        assert now[0] == (other or w)
    assert n[0x6F5331EA - BASE:0x6F5331F2 - BASE] == bytes.fromhex("dc9619c8ffcbcbcb") and n[0x6F53372A - BASE:0x6F533732 - BASE] == bytes.fromhex("dc6e14c8ffcbcbcb")


def test_crop_code_and_cap_branches(img):
    n = img["new"][0]
    s8 = lambda a: n[a - BASE] - 256 if n[a - BASE] > 127 else n[a - BASE]
    for bra, tail, end in ((0x6F5567E4, 0x6F55681E, 0x6F5567E8), (0x6F56ECE7, 0x6F56ECBB, 0x6F56ECEA), (0x6F56F053, 0x6F56F02F, 0x6F56F058),
                           (0x6F56F9BB, 0x6F56F9A4, 0x6F56F9C0)):
        assert n[bra - BASE] == 0xCA and bra + s8(bra + 1) == tail and set(n[bra + 2 - BASE:end - BASE]) == {0xCB}, hex(bra)
    assert n[0x6F5567DD - BASE:0x6F5567E4 - BASE] == bytes.fromhex("f0628503f90002")          # mov (a2),d0; mov 3,d1; mul by 2: h*2/3
    assert n[0x6F56ECE2 - BASE:0x6F56ECE7 - BASE] == bytes.fromhex("f8bd5e8002") and n[0x6F56F04E - BASE:0x6F56F053 - BASE] == bytes.fromhex("f8bc5e8502")
    assert n[0x6F56F9B7 - BASE:0x6F56F9BB - BASE] == bytes.fromhex("f0618502")
    assert n[0x6F5767DB - BASE:0x6F5767DE - BASE] == bytes.fromhex("a006c8") and 0x6F5767DD + s8(0x6F5767DE) == 0x6F576801
    jt = struct.unpack_from("<9I", n, 0x6F5ADB58 - BASE)
    assert jt[5] == jt[1] == jt[2] == jt[7] == jt[8] == 0x6F572368 and 0x6F572368 not in (jt[0], jt[3], jt[4], jt[6])
    rel = lambda a: a + struct.unpack_from("<i", n, a + 1 - BASE)[0]
    c = 0x6F1B4BB0
    assert n[0x6F54FEE7 - BASE] == n[c + 8 - BASE] == n[c + 21 - BASE] == 0xDC and set(n[0x6F54FEEC - BASE:0x6F54FEF4 - BASE]) == {0xCB}
    assert (rel(0x6F54FEE7), rel(c + 8), rel(c + 21)) == (c, 0x6F54FF33, 0x6F54FF2F)
    assert n[c - BASE:c + 4 - BASE] == bytes.fromhex("861efaca") and u16s(n, c + 4, 1) == [2560] and n[c + 6 - BASE:c + 8 - BASE] == b"\xc1\x07"
    assert n[c + 13 - BASE] == n[c + 18 - BASE] == 0x2C and (u16s(n, c + 14, 1), u16s(n, c + 19, 1)) == ([2560], [1280])


def test_size_tables_read_back(img):
    n = img["new"][0]
    assert u16s(n, 0x6F5ADD64, 18) == W_ROW and u16s(n, 0x6F5ADEA8, 18) == H_ROW
    for tbl in (SIZE_LISTS, SETS):
        assert {a: tuple(u16s(n, a, 2)) for a in tbl} == tbl
    assert all(u16s(n, a - 4, 2) == [6, 0] for a in SIZE_LISTS)
    assert {a: u16s(n, a, 1)[0] for a in A_H} == A_H
    assert n[0x6F5AD8FA - BASE] == 15 and u16s(n, 0x6F5A351C, 2) == [18, 15]
    assert bytes(n[0x6F5ADFCD - BASE + 9 * r] for r in range(18)) == AREA
    sizes = set(zip(W_ROW, H_ROW)) | set(SIZE_LISTS.values()) | set(SETS.values())
    assert all(w == 2 * h and w % 16 == 0 and h % 16 == 0 for w, h in sizes) and len(sizes) == 11                # 10 sizes and the empty columns
    assert (160 - 160) // 2 == A_H[0x6F5AE156] and (120 - 80) // 2 == A_H[0x6F5AE168]     # thumbnail offsets G, H


def test_new_space_was_free_and_only_this_build_points_into_it(img, s):
    for lo, hi in ((0x6F33B000, 0x6F33B100), (0x6F1B4B80, 0x6F1B4BD0)):
        assert set(s["s0"][lo - BASE:hi - BASE]) == set(img["base"][0][lo - BASE:hi - BASE]) == {0xFF}
        assert not A1.refs(img["base"][0], lo, hi)
    n = img["new"][0]
    assert A1.refs(n, 0x6F33B000, 0x6F33B100) == [f"word {w:#x} at {a:#x}" for a, w in (
        (0x6F33A1C0, 0x6F33B00C), (0x6F33A1F0, 0x6F33B00C), (0x6F40EC74, 0x6F33B054), (0x6F40ECB0, 0x6F33B074), (0x6F4476D4, 0x6F33B054),
        (0x6F44B3B8, 0x6F33B030), (0x6F45920C, 0x6F33B054), (0x6F45A160, 0x6F33B054), (0x6F4A540C, 0x6F33B000))]
    assert A1.refs(n, 0x6F1B4B80, 0x6F1B4BD0) == [f"rel32 at {a:#x}" for a in (0x6F5331EA, 0x6F53372A, 0x6F54FEE7)]
    assert set(n[0x6F1B4BCA - BASE:0x6F1B4C00 - BASE]) == {0xFF}                          # #27 starts at 0x6F1B4C00
    assert not A1.refs(n, 0x6F33A100, 0x6F33A17C)                                         # the old lists are gone and unreferenced


def test_main_writes_the_pinned_spec(img, tmp_path):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sp = B.main(tmp_path)
    assert (tmp_path / "e-p1-v26-ar7b.json").read_text() == SPEC.read_text() and sp == json.loads(SPEC.read_text())
    assert (tmp_path / "p0-ar7b.bin").read_bytes() == img["new"][0]
    assert buf.getvalue() == f"ar7b: ops 439; apply+verify OK; sha256 {sp['sha256']}\n"
    assert list(sp)[:3] == ["name", "description", "stock"] or set(sp) == {"name", "description", "stock", "stock_sha256", "ops", "sha256"}
    assert "2:1" in sp["description"] and "docs/specs/issue-57-panoramic-2to1.md" in sp["description"]


def test_cli(tmp_path):
    out = tmp_path / "new" / "dir"
    p = subprocess.run([sys.executable, "-I", str(Path(B.__file__)), str(out)], capture_output=True, text=True, check=True)
    assert p.stdout.startswith("ar7b: ops 439; apply+verify OK; sha256 5d2f11c1") and (out / "e-p1-v26-ar7b.json").read_text() == SPEC.read_text()
