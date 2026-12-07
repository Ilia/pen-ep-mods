"""Decode-back checks for build_ar3_opus.py (expected values written out independently).
    uv run --no-project --with pytest python -m pytest test_ar3_opus.py -q"""
import json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar3_opus as B
import make
from oe import unpack

BASE = 0x6F191420


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar3o")
    B.main(out)
    s2 = json.loads(B.AR2.read_text())
    st = (B.ROOT / "firmware" / s2["stock"]).read_bytes()
    s3 = json.loads((out / "e-p1-ar3-opus-oplist.json").read_text())
    full3 = make.apply(st, s3["ops"])[0]
    return {"s2": s2, "s3": s3, "st": st, "stock": unpack(st)[0][0].code, "full2": make.apply(st, s2["ops"])[0], "full3": full3,
            "p3": (out / "p0-ar3-opus.bin").read_bytes()}


def u8(c, a, n): return list(c[a - BASE:a - BASE + n])
def u16(c, a, n): return list(struct.unpack_from(f"<{n}H", c, a - BASE))
def u32(c, a, n): return list(struct.unpack_from(f"<{n}I", c, a - BASE))


def test_ops(img):
    a, b = img["s2"]["ops"], img["s3"]["ops"]
    assert len(b) == 345 and b[340:] and all(o["block"] == 0 and o["expect"] != o["new"] for o in b[340:])
    diff = [i for i in range(340) if a[i] != b[i]]
    assert diff == [i for i, o in enumerate(a) if o["offset"] == "0x403e5e"] and b[diff[0]]["new"] == "15091509"
    assert b[diff[0]]["expect"] == a[diff[0]]["expect"] and b[diff[0]]["block"] == 0
    assert img["s3"]["name"] == "e-p1-ar3-opus" and "sha256" not in img["s3"] and img["s3"]["stock"] == img["s2"]["stock"]


def test_only_these_bytes_differ_from_ar2(img):
    x, y = img["full2"], img["full3"]
    assert len(x) == len(y) and unpack(x)[0][1:] == unpack(y)[0][1:] and unpack(x)[1:] == unpack(y)[1:]
    p2 = unpack(x)[0][0].code
    assert img["p3"] == unpack(y)[0][0].code
    d = {BASE + i: (p2[i], img["p3"][i]) for i in range(len(p2)) if p2[i] != img["p3"][i]}
    assert d == {0x6F595278: (5, 19), 0x6F595279: (4, 15), 0x6F595280: (65, 21), 0x6F595281: (24, 9),
                 0x6F410BFC: (10, 8), 0x6F410C10: (54, 56), 0x6F410C14: (10, 8), 0x6F5AD364: (10, 8), 0x6F5AD366: (54, 56),
                 0x6F5AD47C: (9, 7), 0x6F5AD480: (64, 48)}


def test_tables(img):
    c = img["p3"]
    assert u8(c, 0x6F595270, 20) == [4, 3, 3, 2, 16, 9, 6, 6, 19, 15, 7, 6, 6, 5, 21, 9, 21, 9, 16, 9]
    assert u16(c, 0x6F410BF4, 6) == [7, 0, 0, 0, 8, 240] and u16(c, 0x6F410C0C, 6) == [7, 0, 312, 0, 8, 240]
    assert u16(c, 0x6F5AD364, 4) == [8, 312, 0, 240] and u16(c, 0x6F5AD47C, 8) == [7, 0, 304, 240, 39, 3, 279, 235]
    assert u16(c, 0x6F5AE07C, 9) == [60, 53, 45, 60, 60, 60, 60, 34, 29]          # table B: ar2 values kept


def test_ratio_table_has_only_the_six_lv_readers(img):
    c = img["p3"]
    refs = [BASE + i for i in range(len(c) - 3) if struct.unpack_from("<I", c, i)[0] & 0x0FFFFFFF == 0x0F595270]
    assert refs == [0x6F5322B4, 0x6F53241D, 0x6F532C17, 0x6F533157, 0x6F5336EB, 0x6F533BB3]
    # the Pin Hole art-task copy 0x6F595B98 (reader 0x6F534B76) stays stock: only reached by art codes 73 / 82, which ar2 routes away
    assert u8(c, 0x6F595B98, 20) == list(img["stock"][0x6F595B98 - BASE:0x6F595B98 - BASE + 20])
    assert u32(c, 0x6F595A98 + 4 * (73 - 69), 1) == u32(c, 0x6F595A98 + 4 * (82 - 69), 1) == [0x6F531DAD]


def test_lv_classes_and_windows(img):
    c = img["p3"]
    for t in (0x6F595AD8, 0x6F595B28):                                 # jump tables: index 7 and 8 share the height handler
        assert u32(c, t + 28, 1) == u32(c, t + 32, 1) == u32(c, t + 4, 1)
        assert u32(c, t + 16, 1) == u32(c, t + 12, 1) != u32(c, t + 4, 1)   # index 4 (5:4) width class
    assert c[0x6F5331F0 - BASE] == c[0x6F533730 - BASE] == 0xC0          # cmp 7; blt
    assert c[0x6F5323A8 - BASE] == 0x04 and c[0x6F532487 - BASE] == 0x04
    n, d = u8(c, 0x6F595278, 2)
    for w in (80, 240, 320, 640, 960, 1280, 1920):                       # grid, LCD, 640, LCD 960, 1920 bases: exact, even, 16-aligned
        assert w * 3 * n % (4 * d) == 0 and (w * 3 * n // (4 * d)) % 2 == 0
    assert [w * 3 * n // (4 * d) for w in (80, 640, 960, 1920)] == [76, 608, 912, 1824]
    assert all(v % 16 == 0 for v in (608, 912, 1824)) and 240 * n // (4 * d) == 76


def test_cli(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(Path(__file__).parent / "build_ar3_opus.py"), str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and "ops 345" in r.stdout and (tmp_path / "p0-ar3-opus.bin").exists()
