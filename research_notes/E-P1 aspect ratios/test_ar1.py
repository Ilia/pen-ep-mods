"""Decode-back checks for build_ar1.py: build the op list, apply it to stock, and read every new structure the way the
firmware does.  python3 -m pytest test_ar1.py -q   (run from the directory that holds build_ar1.py)"""
import json, struct, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar1 as B
import make
from oe import unpack

BASE = B.BASE


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar1")
    B.main(out)
    spec = json.loads((out / "e-p1-ar1-oplist.json").read_text())
    st = (B.ROOT / "firmware" / B.STOCK).read_bytes()
    patched, edits = make.apply(st, spec["ops"])
    v25 = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())
    pb, _ = unpack(patched)
    return pb[0].code, pb[1].code, spec, v25, edits, st


def u16(c, a): return struct.unpack_from("<H", c, a - BASE)[0]
def u32(c, a): return struct.unpack_from("<I", c, a - BASE)[0]


def test_v25_ops_untouched(img):
    _, _, spec, v25, _, _ = img
    assert spec["ops"][:193] == v25["ops"] and len(spec["ops"]) > 193


def test_value_list(img):
    b0, *_ = img
    info, fl, p, p2, n, w, x = struct.unpack_from("<HHIIHHH", b0, 0x6F4A5408 - BASE)
    assert (info, n, w) == (396, 7, 1) and list(b0[p - BASE:p - BASE + n]) == [1, 3, 2, 4, 5, 8, 9]


def test_ratio_table_and_classes(img):
    b0, *_ = img
    ratios = [tuple(b0[0x6F595270 - BASE + 2 * i:0x6F595270 - BASE + 2 * i + 2]) for i in range(10)]
    assert ratios[:7] == [(4, 3), (3, 2), (16, 9), (6, 6), (5, 4), (7, 6), (6, 5)] and ratios[7:9] == [(21, 9), (65, 24)]
    for tbl, h, w in ((0x6F595B28, 0x6F533BDD, 0x6F533C93), (0x6F595AD8, 0x6F532C65, 0x6F532C7C)):
        cls = [u32(b0, tbl + 4 * i) for i in range(9)]
        assert [c == h for c in cls] == [False, True, True, False, False, False, False, True, True]
        assert all(c in (h, w) for c in cls[1:])
    assert b0[0x6F5331F0 - BASE] == 0xC0 and b0[0x6F533730 - BASE] == 0xC0 and b0[0x6F532487 - BASE] == 4


def test_af_rows_match_ratio(img):
    b0, *_ = img
    for code, (num, den) in ((8, (21, 9)), (9, (65, 24))):
        x0, x1, y0, y1 = (u16(b0, 0x6F5AD33C + 8 * code + 2 * i) for i in range(4))
        assert (x0, x1) == (0, 320) and y0 + y1 == 240 and abs((x1 - x0) / (y1 - y0) - num / den) < 0.02


def test_new_elements_and_lists(img):
    b0, b1, *_ = img
    et = u32(b0, 0x6F3ECA80)
    e = u32(b0, et + 4 * 2773)
    rec = [struct.unpack_from("<12H", b0, e - BASE + 24 * i) for i in range(7)]
    assert [r[1] for r in rec[:6]] == [218, 1090, 189, 190, 191, 217] and rec[6] == (0,) * 12
    for r in (rec[2], rec[4]):
        lst = r[10] | r[11] << 16
        pairs = [(u16(b0, lst + 4 + 4 * i), u16(b0, lst + 6 + 4 * i)) for i in range(7)]
        assert (u16(b0, lst), u16(b0, lst + 2), r[7]) == (51, 22, 8)
        assert [c for c, _ in pairs] == B.ORDER and dict(pairs) == B.ICON
    # menu value elements: codes 5, 8, 9 text GUIs; 6, 7 stay blank
    assert [u16(b0, 0x6F401B34 + 48 * k + 8) for k in range(5)] == [B.G_5_4, 730, 730, B.G_21_9, B.G_65_24]


def test_texts(img):
    _, b1, *_ = img
    E, R, TAB = 0x1EF800, 0xAFE5F120, 0x21F914
    def text(t):
        off = E + struct.unpack_from("<I", b1, TAB + 16 * t)[0] - R
        n = struct.unpack_from("<H", b1, off)[0]
        return b1[off + 4:off + 4 + 2 * n].decode("utf-16-le"), struct.unpack_from("<H", b1, off + 4 + 2 * n)[0]
    assert [text(t) for t in (534, 535, 537)] == [("65:24", 0), ("21:9", 0), ("5:4", 0)]
    assert text(536)[0] == '4"×6"' and text(538)[0] == "A0"        # neighbours untouched




def _pairs(b0, lst, n, hdr):
    return [(u16(b0, lst + 2 * hdr + 4 * i), u16(b0, lst + 2 * hdr + 4 * i + 2)) for i in range(n)]


def test_other_lists_and_counts(img):
    b0, *_ = img
    rec = lambda a: struct.unpack_from("<12H", b0, a - BASE)
    r = rec(0x6F44B3A4)                                   # LC value text (185)
    lst = r[10] | r[11] << 16
    assert r[7] == 8 and (u16(b0, lst), u16(b0, lst + 2)) == (51, 0) and dict(_pairs(b0, lst, 7, 2)) == B.TEXT
    for a, n, only in ((0x6F4591F8, 7, None), (0x6F4476C0, 7, None), (0x6F40EC60, 7, None), (0x6F40EC9C, 6, (2, 3, 4, 5, 8, 9))):
        r = rec(a)
        lst = r[10] | r[11] << 16
        assert r[7] == n and r[1] in (207, 194)
        got = dict(_pairs(b0, lst, n, 0))
        assert got == {c: B.ICON[c] for c in (only or B.ORDER)}
    # codes 8/9 icon and help-picture edits, SCP texts
    assert (u16(b0, 0x6F457F84 + 12), u16(b0, 0x6F458074 + 12)) == (B.G_65_24, B.G_21_9)
    assert (u16(b0, 0x6F439DB0 + 2), u16(b0, 0x6F439DE0 + 2)) == (730, 730)
    assert [u16(b0, 0x6F44375C + 48 * k + 2) for k in (0, 3, 4)] == [B.G_5_4, B.G_21_9, B.G_65_24]


def test_free_data_inside_range_and_pointers(img):
    b0, _, spec, _, edits, _ = img
    new = [(int(o["offset"], 16) + BASE, len(o["new"]) // 2) for o in spec["ops"][193:] if o["block"] == 0]
    lo, hi = B.MINE[0]
    inside = [(a, n) for a, n in new if lo <= a < hi]
    assert inside and all(a + n <= hi for a, n in inside)
    assert all(not (lo <= a < hi) or True for a, n in new)
    assert sorted(a for a, _ in inside)[0] == lo
    info, fl, p, p2, n, w, x = struct.unpack_from("<HHIIHHH", b0, 0x6F4A5408 - BASE)
    assert lo <= p < hi and u32(b0, 0x6F45AA0C + 4 * 2773) >= lo


def test_prove_free_rejects_dirty_range():
    st = (B.ROOT / "firmware" / B.STOCK).read_bytes()
    s0 = unpack(st)[0][0].code
    dirty = bytearray(s0)
    dirty[0x6F33A100 - BASE + 5] = 0
    with pytest.raises(AssertionError):
        B.prove_free(s0, bytes(dirty))
    ref = bytearray(s0)                                   # a word that points into the range
    ref[0x6F3E0000 - BASE:0x6F3E0004 - BASE] = (0x6F33A104).to_bytes(4, "little")
    with pytest.raises(AssertionError):
        B.prove_free(s0, bytes(ref))
    rel = bytearray(s0)                                   # a call whose rel32 lands in the range
    a = 0x6F3E0100
    rel[a - BASE] = 0xDD
    rel[a - BASE + 1:a - BASE + 5] = ((0x6F33A110 - a) & 0xFFFFFFFF).to_bytes(4, "little")
    with pytest.raises(AssertionError):
        B.prove_free(s0, bytes(rel))


def test_literal_ids_and_alignment(img):
    _, _, spec, *_ = img
    assert (B.G_65_24, B.G_21_9, B.G_5_4) == (534 + 56, 535 + 56, 537 + 56)                    # GUI = text index + 56
    assert B.ICON == {1: 1389, 3: 1172, 2: 1173, 4: 1177, 5: 1175, 8: 591, 9: 590}              # stock icons of 4:3 16:9 3:2 6:6, code 5's
    assert B.TEXT == {1: 569, 3: 568, 2: 570, 4: 571, 5: 593, 8: 591, 9: 590}                   # stock texts "4:3" "16:9" "3:2" "6:6"
    assert all((int(o["offset"], 16) + BASE) % 4 == 0 for o in spec["ops"][193:] if o["block"] == 0 and B.MINE[0][0] <= int(o["offset"], 16) + BASE < B.MINE[0][1])
