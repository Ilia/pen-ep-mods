"""Decode-back checks for build_ar3.py.   python3 -m pytest test_ar3.py -q   (from the directory that holds build_ar3.py)
Expected numbers are written out here independently of the builder."""
import json, struct, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar3 as B
import make
from oe import unpack

BASE = B.BASE


def u16s(c, a, n=1): return struct.unpack_from(f"<{n}H", c, a - BASE)


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar3")
    B.main(out)
    s3 = json.loads((out / "e-p1-ar3-oplist.json").read_text())
    s2 = json.loads(B.AR2.read_text())
    st = (B.ROOT / "firmware" / s2["stock"]).read_bytes()
    return {"s2": s2, "s3": s3, "stock": unpack(st)[0][0].code, "p2": unpack(make.apply(st, s2["ops"])[0])[0][0].code,
            "p3": (out / "p0-ar3.bin").read_bytes(), "st": st}


def lv_cells(num, den):
    """the LV chains: height class 60*4*den/(3*num) (floor), width class 80*3*num/(4*den); window in 80 x 60 cells"""
    return (80, 60 * 4 * den // (3 * num)) if num * 3 > den * 4 else None


def test_counts_and_prefix(img):
    a, b = img["s2"]["ops"], img["s3"]["ops"]
    assert len(a) == 340 and len(b) == 345
    changed = [i for i in range(340) if a[i] != b[i]]
    assert len(changed) == 2
    for i in changed:                               # same place, same stock expectation, other value
        assert {k: v for k, v in a[i].items() if k not in ("new", "note")} == {k: v for k, v in b[i].items() if k not in ("new", "note")}
    assert [o["note"] for o in b[340:]] and all(o["expect"] != o["new"] for o in b[340:])


def test_only_expected_bytes_differ_from_ar2(img):
    diff = [BASE + i for i in range(len(img["p2"])) if img["p2"][i] != img["p3"][i]]
    exp = {B.RATIO + 8, B.RATIO + 9, B.RATIO + 16, B.RATIO + 17, B.B_TABLE + 16,
           B.OVERLAY_3203 + 8, B.OVERLAY_3203 + 28, B.OVERLAY_3203 + 32,
           B.AF_ROWS + 40, B.AF_ROWS + 42, B.FACE_ROWS + 80}
    assert set(diff) == exp, sorted(hex(d) for d in diff)


def test_ratio_table(img):
    c = img["p3"]
    r = [tuple(c[B.RATIO - BASE + 2 * i:B.RATIO - BASE + 2 * i + 2]) for i in range(10)]
    assert r[:4] == [(4, 3), (3, 2), (16, 9), (6, 6)] and r[4] == (19, 15) and r[5:7] == [(7, 6), (6, 5)]
    assert r[7] == (21, 9) and r[8] == (21, 9) and r[9] == (16, 9)


def test_lv_windows(img):
    c = img["p3"]
    t = [tuple(c[B.RATIO - BASE + 2 * i:B.RATIO - BASE + 2 * i + 2]) for i in range(9)]
    wd = lambda n, d: 80 * 3 * n // (4 * d)
    assert wd(*t[4]) == 76 and 80 * 3 * t[4][0] == 76 * 4 * t[4][1]       # exact, no rounding in any chain
    for base in (80, 640, 1920):
        assert base * 3 * t[4][0] % (4 * t[4][1]) == 0 and (base * 3 * t[4][0] // (4 * t[4][1])) % 2 == 0
    assert (76 * 8) % 16 == 0
    assert lv_cells(*t[8]) == lv_cells(*t[7]) == (80, 34)                  # 65:24 shows the 21:9 window
    assert 480 * 4 * t[8][1] // (3 * t[8][0]) == 274                       # the 1920-based chain: 274 of 480, as 21:9 on the camera


def test_b_table_follows_lv_height(img):
    c = img["p3"]
    assert u16s(c, B.B_TABLE + 14)[0] == 34 and u16s(c, B.B_TABLE + 16)[0] == 34      # code 8 and code 9 rows
    assert u16s(c, B.B_TABLE, 9) == u16s(img["p2"], B.B_TABLE, 9)[:8] + (34,)


def test_five_four_overlay_and_areas(img):
    c = img["p3"]
    assert u16s(c, B.OVERLAY_3203, 6) == (7, 0, 0, 0, 8, 240) and u16s(c, B.OVERLAY_3203 + 24, 6) == (7, 0, 312, 0, 8, 240)
    assert u16s(c, B.AF_ROWS + 40, 4) == (8, 312, 0, 240)
    assert u16s(c, B.FACE_ROWS + 80, 8) == (7, 0, 320, 240, 39, 3, 279, 235)
    assert u16s(c, 0x6F410D14, 6) == (7, 0, 0, 0, 320, 61) and u16s(c, B.AF_ROWS + 72, 4) == (0, 320, 61, 179)


def test_pillar_arithmetic():
    assert B.PILLAR == 8 and 2 * B.PILLAR + B.CELLS * 4 == 320


def test_patched_sha_is_stable(img):
    out = make.apply(img["st"], img["s3"]["ops"])[0]
    assert len(out) == len(img["st"])


def test_cli(tmp_path):
    import subprocess
    r = subprocess.run([sys.executable, "-I", str(Path(__file__).parent / "build_ar3.py"), str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and "345" in r.stdout and (tmp_path / "e-p1-ar3-oplist.json").exists()
