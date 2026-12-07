"""Decode-back checks for build_ar5_opus.py (ar5p); expected values written out by hand from the ar4a bytes.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar5_opus.py -q"""
import contextlib, io, json, struct, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar5_opus as B
import build_ar4 as b4
import make
from oe import unpack

BASE = 0x6F191420
RECS = [(1, 320, 240, 0, 0), (2, 320, 212, 0, 14), (3, 320, 180, 0, 30), (4, 240, 240, 40, 0), (960, 240, 640, 436, 640),
        (524, 800, 600, 640, 480), (960, 180, 640, 326, 640), (392, 800, 450, 640, 360), (392, 800, 450, 640, 360)]


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar5p")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sha = B.main(out)
    spec = json.loads(B.b5.AR4A.read_text())
    st = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blk = lambda ops: unpack(make.apply(st, ops)[0])[0][0].code
    return {"sha": sha, "out": buf.getvalue(), "spec": spec, "ar4a": blk(spec["ops"]),
            "p": json.loads((out / "e-p1-ar5p-oplist.json").read_text()), "bin": (out / "p0-ar5p.bin").read_bytes()}


def test_ops_are_ar4a_plus_three(r):
    ops = r["p"]["ops"]
    assert len(ops) == 352 and ops[:349] == r["spec"]["ops"] and r["p"]["name"] == "e-p1-v26-ar5p" and "sha256" not in r["p"]
    new = {int(o["offset"], 16) + BASE: (o["expect"], o["new"]) for o in ops[349:]}
    assert new[0x6F532B64] == new[0x6F532CB9] == ("8852596f", "30a2336f")
    assert new[0x6F33A230][0] == "ff" * 90
    assert [struct.unpack_from("<5H", bytes.fromhex(new[0x6F33A230][1]), 10 * i) for i in range(9)] == RECS


def test_exact_diff_against_ar4a(r):
    a, p = r["ar4a"], r["bin"]
    d = {BASE + i for i in range(len(a)) if a[i] != p[i]}
    assert d <= set(range(0x6F33A230, 0x6F33A28A)) | set(range(0x6F532B64, 0x6F532B68)) | set(range(0x6F532CB9, 0x6F532CBD))
    assert {0x6F532B64, 0x6F532CB9, 0x6F33A230, 0x6F33A289} <= d


def test_readers_see_ar4a_records_and_index8_gets_21_9(r):
    a, p = r["ar4a"], r["bin"]
    u32 = lambda img, x: struct.unpack_from("<I", img, x - BASE)[0]
    assert u32(a, 0x6F532B64) == u32(a, 0x6F532CB9) == 0x6F595288
    assert u32(p, 0x6F532B64) == u32(p, 0x6F532CB9) == 0x6F33A230
    old = [struct.unpack_from("<5H", a, 0x6F595288 - BASE + 10 * i) for i in range(9)]
    assert old[:8] == RECS[:8] and old[8] == (0, 0, 0, 0, 0)
    assert [struct.unpack_from("<5H", p, 0x6F33A230 - BASE + 10 * i) for i in range(9)] == RECS
    assert p[0x6F33A28A - BASE] == 0xFF and p[0x6F33A22F - BASE] == 0xFF


def test_stdout_and_sha(r):
    assert r["out"] == f"ar5p: ops 352; apply+verify OK; sha256 {r['sha']}\n" and len(r["sha"]) == 64


def test_refuses_used_space_and_other_base(r, tmp_path):
    img = bytearray(r["ar4a"])
    img[0x6F33A289 - BASE] = 0
    with pytest.raises(AssertionError):
        B.ops(bytes(img))
    with pytest.raises(AssertionError, match="ar4a"):
        B.main(tmp_path, b4.AR3)
