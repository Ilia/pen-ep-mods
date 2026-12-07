"""Decode-back checks for build_ar4_opus.py (expected values written out by hand from the stock bytes).
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar4_opus.py -q"""
import json, struct, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4_opus as B
import build_ar4 as b4
import make
from oe import unpack

BASE = 0x6F191420
NEW = {0x6F3E5804: ("ab0e356f", "a30e356f"), 0x6F4BC16D: ("dd23c43c", "c43cc43c"),
       0x6F4BC19F: ("d828bf41", "bf41bf41"), 0x6F4BC1D1: ("d32dba46", "ba46ba46")}


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar4o")
    sha = B.main(out)
    spec = json.loads(b4.AR3.read_text())
    st = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blk = lambda ops: unpack(make.apply(st, ops)[0])[0][0].code
    lst = lambda n: json.loads((out / f"e-p1-{n}-oplist.json").read_text())
    return {"spec": spec, "sha": sha, "ar3": blk(spec["ops"]), "ar4": blk(b4.build(spec, "all")), "stock": unpack(st)[0][0].code,
            "o": lst("ar4-opus"), "oa": lst("ar4a-opus"), "p": (out / "p0-ar4-opus.bin").read_bytes(), "pa": (out / "p0-ar4a-opus.bin").read_bytes()}


def diff(x, y): return {BASE + i: (x[i], y[i]) for i in range(len(x)) if x[i] != y[i]}


def test_ops_are_ar4_plus_four(img):
    for part, sp in (("all", img["o"]), ("lv", img["oa"])):
        ops = sp["ops"]
        assert len(ops) == 349 and ops[:345] == b4.build(img["spec"], part)
        assert {int(o["offset"], 16) + BASE: (o["expect"], o["new"]) for o in ops[345:]} == NEW
        assert all(o["block"] == 0 for o in ops[345:])
    assert img["o"]["name"] == "e-p1-ar4-opus" and img["oa"]["name"] == "e-p1-ar4a-opus" and "sha256" not in img["o"]
    assert img["o"]["stock"] == img["spec"]["stock"] and img["o"]["description"] == img["spec"]["description"]


def test_seven_bytes_against_ar4(img):
    assert diff(img["ar4"], img["p"]) == {0x6F3E5804: (0xab, 0xa3), 0x6F4BC16D: (0xdd, 0xc4), 0x6F4BC16E: (0x23, 0x3c),
                                         0x6F4BC19F: (0xd8, 0xbf), 0x6F4BC1A0: (0x28, 0x41), 0x6F4BC1D1: (0xd3, 0xba), 0x6F4BC1D2: (0x2d, 0x46)}


def test_ar4a_opus_is_ar4a_plus_the_same_bytes(img):
    d = diff(img["ar3"], img["pa"])
    gui = {a for a in d if 0x6F3E5800 <= a < 0x6F3E5808 or 0x6F4BC140 <= a < 0x6F4BC1E0}
    assert len(gui) == 7 and len(d) == 16           # ar4a: 9 bytes (AF row 9, face row 9, bars 3207)
    assert all(0x6F410D1C <= a < 0x6F410D38 or 0x6F5AD384 <= a < 0x6F5AD38C or 0x6F5AD4BC <= a < 0x6F5AD4CC for a in set(d) - gui)


def test_decode(img):
    s, p = img["stock"], img["p"]
    jt = lambda c: list(struct.unpack_from("<10I", c, B.AFBOX_JT - BASE))
    assert jt(p) == jt(s)[:9] + [0x6F350EA3] and jt(s)[8:] == [0x6F350EA3, 0x6F350EAB]
    for t in B.TARGETS:
        rec = lambda c, k: list(c[t + 5 * (k - 1) - BASE:t + 5 * k - BASE])
        assert [rec(p, k) for k in range(1, 9)] == [rec(s, k) for k in range(1, 9)]
        assert rec(p, 9) == [9] + rec(s, 8)[1:] and p[t + 45 - BASE] == 0xFF


def test_only_the_lv_parts_differ_between_ar4_and_ar4a_opus(img):
    assert set(diff(img["pa"], img["p"])) == set(diff(img["ar3"], img["ar4"])) - set(diff(img["ar3"], img["pa"]))
    assert len(img["sha"]) == 2 and all(len(v) == 64 for v in img["sha"].values())


def test_gui_ops_refuse_a_no_op():
    s0 = bytearray(B.AFBOX_JT + 0x10000 - BASE)
    with pytest.raises(AssertionError):
        B.gui_ops(bytes(s0))


def test_cli_passes_out_dir_and_spec(tmp_path):
    import subprocess
    r = subprocess.run([sys.executable, "-I", B.__file__, str(tmp_path / "o"), str(tmp_path / "missing-ar3.json")], capture_output=True, text=True)
    assert r.returncode != 0 and "FileNotFoundError" in r.stderr and "missing-ar3.json" in r.stderr
