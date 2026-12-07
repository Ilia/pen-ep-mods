"""Decode-back checks for build_ar4.py.   python3 -m pytest test_ar4.py -q   (from the directory that holds build_ar4.py)
Expected numbers are written out here independently of the builder."""
import copy, json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4 as B
import make
from oe import unpack

BASE = B.BASE

# every byte ar4 may change against ar3 (address: (ar3 value, ar4 value)), grouped
LV_BYTES = {
    0x6F5AD388: (61, 51), 0x6F5AD38A: (179, 189),                                     # AF row 9 y0, y1 -> row 8
    0x6F5AD4BE: (61, 51), 0x6F5AD4C2: (118, 138), 0x6F5AD4C6: (61, 51), 0x6F5AD4CA: (179, 189),   # face row 9 y, h, ymin, ymax
    0x6F410D1E: (61, 51), 0x6F410D32: (179, 189), 0x6F410D36: (61, 51),             # element 3207 bars -> 3206
}
REC_BYTES = {
    0x6F5AD8FD: (13, 14), 0x6F5A352A: (13, 14),                                       # T2, pair table
    0x6F1B4B4B: (0xB0, 0x48), 0x6F1B4B4C: (0x03, 0x04),                               # cap stub 944 -> 1096
}
AREA_AR3 = {0: (57, 49), 1: (57, 49), 2: (57, 49), 3: (56, 51), 4: (63, 56), 5: (63, 56), 6: (55, 49), 7: (55, 45), 8: (55, 45),
            9: (57, 49), 10: (57, 49), 11: (59, 49), 12: (57, 49), 13: (59, 50), 14: (57, 49), 15: (57, 49), 16: (57, 49), 17: (57, 49)}
# size-set ROM images: (code 9 address, code 8 value = what ar4 writes, ar3 code 9 value) as 4 bytes
SETS = {0x6F344954: (1920, 824, 1920, 712), 0x6F34497C: (1280, 552, 1280, 472), 0x6F344A48: (1280, 552, 1280, 472),
        0x6F344A1C: (640, 272, 640, 240), 0x6F344A70: (640, 272, 640, 240), 0x6F3449A4: (336, 144, 304, 112),
        0x6F344A98: (336, 144, 304, 112), 0x6F3449CC: (160, 68, 160, 60), 0x6F3449F4: (160, 68, 160, 60),
        0x6F344AC0: (160, 68, 160, 60)}


def u16s(c, a, n=1): return struct.unpack_from(f"<{n}H", c, a - BASE)


def diff(a, b): return {BASE + i for i in range(len(a)) if a[i] != b[i]}


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar4")
    B.main(out)
    s3 = json.loads(B.AR3.read_text())
    st = (B.ROOT / "firmware" / s3["stock"]).read_bytes()
    code = lambda ops: unpack(make.apply(st, ops)[0])[0][0].code
    sp = {n: json.loads((out / f"e-p1-{n}-oplist.json").read_text()) for n in ("ar4", "ar4a", "ar4b")}
    return {"s3": s3, "st": st, "sp": sp, "p3": code(s3["ops"]), "p4": (out / "p0-ar4.bin").read_bytes(),
            "pa": code(sp["ar4a"]["ops"]), "pb": code(sp["ar4b"]["ops"]), "out": out}


def test_counts_and_only_values_change(img):
    a, b = img["s3"]["ops"], img["sp"]["ar4"]["ops"]
    assert len(a) == 345 and len(b) == 345 and img["sp"]["ar4"]["name"] == "e-p1-ar4"
    changed = [i for i in range(345) if a[i] != b[i]]
    assert len(changed) == 1 + 1 + 2 + 1 + 1 + 10 + 18 + 1 == 35     # AF, face, bars, T2, pair, sets, area, cap stub
    for i in changed:                                    # same place, same stock expectation, other value
        assert {k: v for k, v in a[i].items() if k not in ("new", "note")} == {k: v for k, v in b[i].items() if k not in ("new", "note")}
        assert a[i]["new"] != b[i]["new"]


def test_exact_byte_diff_against_ar3(img):
    got = diff(img["p3"], img["p4"])
    exact = set(LV_BYTES) | set(REC_BYTES) | {a + 1 for a in B.AREA}
    for a, (w8, h8, w9, h9) in SETS.items():
        old, new = struct.pack("<HH", w9, h9), struct.pack("<HH", w8, h8)
        exact |= {a + k for k in range(4) if old[k] != new[k]}
    assert got == exact, sorted(hex(x) for x in got ^ exact)
    for a, (o, n) in {**LV_BYTES, **REC_BYTES}.items():
        assert (img["p3"][a - BASE], img["p4"][a - BASE]) == (o, n), hex(a)


def test_lv_group_equals_code8(img):
    c = img["p4"]
    assert u16s(c, 0x6F5AD37C, 4) == u16s(c, 0x6F5AD384, 4) == (0, 320, 51, 189)               # AF rows 8, 9
    assert u16s(c, 0x6F5AD4AC, 8) == u16s(c, 0x6F5AD4BC, 8) == (0, 51, 320, 138, 39, 51, 279, 189)   # face rows
    assert u16s(c, 0x6F410CCC, 6) == u16s(c, 0x6F410D14, 6) == (7, 0, 0, 0, 320, 51)             # bars 3206 = 3207 top
    assert u16s(c, 0x6F410CE4, 6) == u16s(c, 0x6F410D2C, 6) == (7, 0, 0, 189, 320, 51)           # bottom


def test_rec_group_equals_code8(img):
    c = img["p4"]
    assert c[B.T2_9 - BASE] == c[B.T2_9 - 1 - BASE] == 14
    assert u16s(c, B.PAIR9 - 4, 2) == u16s(c, B.PAIR9, 2) == (18, 14)
    for a, (w8, h8, w9, h9) in SETS.items():
        assert u16s(c, a - 4, 2) == (w8, h8) and u16s(c, a, 2) == (w8, h8), hex(a)
    for i, (c8, c9) in AREA_AR3.items():
        assert (c[B.AREA[i] - BASE], c[B.AREA[i] - BASE + 1]) == (c8, c8), i
        assert (img["p3"][B.AREA[i] - BASE], img["p3"][B.AREA[i] - BASE + 1]) == (c8, c9), i
    stub = c[B.CAP_STUB - BASE:B.CAP_STUB - BASE + 26]
    assert stub[18:21] == bytes([0x2C, 0x48, 0x04]) and 1096 == 0x0448 and bytes([0x2C, 0xB0, 0x03]) not in stub
    assert stub[:18] == img["p3"][B.CAP_STUB - BASE:B.CAP_STUB - BASE + 18] and stub[21:] == img["p3"][B.CAP_STUB - BASE + 21:B.CAP_STUB - BASE + 26]


def test_jpeg_path_is_exactly_ar3(img):
    """W/H rows, size lists, tables A-H, still crop + chain stubs, class list, AspectFrame jump, op-161 list, LV ratio table"""
    p3, p4 = img["p3"], img["p4"]
    ranges = [(0x6F5ADCB0, 0x6F5ADE80), (0x6F5ADE80, 0x6F5ADFC8), (0x6F5AE06A, 0x6F5AE180),      # W, H rows, tables A-H
              (0x6F3EE600, 0x6F3EEB80),                                                      # {code,w,h} lists
              (0x6F1B4B00, 0x6F1B4B38), (0x6F5567E0, 0x6F556830), (0x6F56EC80, 0x6F56ED00),   # stubs, still crop, chains
              (0x6F56F000, 0x6F56F070), (0x6F56F9A0, 0x6F56F9D0), (0x6F5767E0, 0x6F5767F0),
              (0x6F5ADB58, 0x6F5ADB90), (0x6F405400, 0x6F4054C0),                              # AspectFrame jump table, op 161 list
              (0x6F595270, 0x6F595290), (0x6F595AD8, 0x6F595B60),                              # LV ratio table and jump tables
              (0x6F5AD8EC, 0x6F5AD8F4)]                                                      # T1
    for lo, hi in ranges:
        assert p3[lo - BASE:hi - BASE] == p4[lo - BASE:hi - BASE], hex(lo)
    assert u16s(p4, 0x6F5AE07C, 9)[7:] == (34, 29) and u16s(p4, 0x6F5AE0A0, 9)[7:] == (137, 118)        # B, D kept
    assert u16s(p4, 0x6F5ADDAC, 3)[:1] == (4032,)


def test_lv_ratio_window_still_code8(img):
    c = img["p4"]
    r = [tuple(c[0x6F595270 - BASE + 2 * i:0x6F595270 - BASE + 2 * i + 2]) for i in range(9)]
    assert r[7] == r[8] == (21, 9)


def test_bisect_parts_partition(img):
    d, da, db = diff(img["p3"], img["p4"]), diff(img["p3"], img["pa"]), diff(img["p3"], img["pb"])
    assert da == set(LV_BYTES) and not da & db and da | db == d
    assert db == d - set(LV_BYTES)


def test_untouched_rows_are_stock_or_ar3(img):
    """rows 1-7 of every table keep their ar3 bytes: nothing of the diff lies in a code 1-7 row (AF, face, T2, area col 1-7)"""
    d = diff(img["p3"], img["p4"])
    assert not any(0x6F5AD33C <= a < 0x6F5AD37C or 0x6F5AD42C <= a < 0x6F5AD4AC for a in d)
    assert all(a - 0x6F5ADFCF >= 0 for a in d if 0x6F5ADFC8 <= a < 0x6F5AE06A)


def test_editor_rejects_bad_targets():
    ops = [{"block": 0, "offset": "0x10", "new": "aabb", "expect": "0000"}] * 2
    with pytest.raises(AssertionError):
        B.Edit(ops).find(BASE + 0x10)                         # twice
    with pytest.raises(AssertionError):
        B.Edit(ops).find(BASE + 0x11)                         # none
    e = B.Edit([{"block": 0, "offset": "0x10", "new": "aabb", "expect": "0000"}])
    with pytest.raises(AssertionError):
        e.put(BASE + 0x10, b"\x01", "x")                      # length change refused
    e.put(BASE + 0x10, b"\x01\x02", "x")
    assert e.get(BASE + 0x10) == b"\x01\x02" and e.ops[0]["note"] == "x" and e.ops[0]["expect"] == "0000"


def test_builder_refuses_wrong_input(img, tmp_path):
    bad = copy.deepcopy(img["s3"])
    bad["ops"] = bad["ops"][:344]
    p = tmp_path / "short.json"
    p.write_text(json.dumps(bad))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)
    bad = copy.deepcopy(img["s3"])                            # a cap stub without the 944 immediate
    i = B.Edit(bad["ops"]).find(B.CAP_STUB)
    bad["ops"][i]["new"] = bad["ops"][i]["new"].replace("2cb003", "2c0000")
    p.write_text(json.dumps(bad))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)
    bad = copy.deepcopy(img["s3"])                            # bars of another height than ar3's
    i = B.Edit(bad["ops"]).find(B.BARS9[0])
    bad["ops"][i]["new"] = "40013c00"
    p.write_text(json.dumps(bad))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)
    bad = copy.deepcopy(img["s3"])
    i = B.Edit(bad["ops"]).find(B.BARS9[1])
    bad["ops"][i]["new"] = "0000b200" + "40013d00"
    p.write_text(json.dumps(bad))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)
    bad = copy.deepcopy(img["s3"])
    i = B.Edit(bad["ops"]).find(B.BARS9[1])
    bad["ops"][i]["new"] = "0000b300" + "40013c00"
    p.write_text(json.dumps(bad))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)


def test_spec_keeps_ar3_header(img):
    for n, name in (("ar4", "e-p1-ar4"), ("ar4a", "e-p1-ar4a"), ("ar4b", "e-p1-ar4b")):
        sp = img["sp"][n]
        assert sp["name"] == name and "sha256" not in sp
        assert {k: sp[k] for k in ("stock", "stock_sha256", "description")} == {k: img["s3"][k] for k in ("stock", "stock_sha256", "description")}


def test_patched_image_applies_clean(img):
    out, edits = make.apply(img["st"], img["sp"]["ar4"]["ops"])
    assert make.verify(img["st"], out, edits) == [] and len(out) == len(img["st"])


def test_cli(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(Path(__file__).parent / "build_ar4.py"), str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.count("ops 345") == 3 and (tmp_path / "e-p1-ar4a-oplist.json").exists()
