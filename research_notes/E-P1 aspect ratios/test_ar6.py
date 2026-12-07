"""Decode-back checks for build_ar6.py (ar6, ar6b); every expected value is written out by hand (ar5p bytes read in the stage 5 notes).
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar6.py -q"""
import contextlib, copy, io, json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar6 as B
import build_ar4 as b4
import make
from oe import unpack

BASE = 0x6F191420
REC = 0x6F33A230
AR5P_RECS = [(1, 320, 240, 0, 0), (2, 320, 212, 0, 14), (3, 320, 180, 0, 30), (4, 240, 240, 40, 0), (960, 240, 640, 436, 640),
             (524, 800, 600, 640, 480), (960, 180, 640, 326, 640), (392, 800, 450, 640, 360), (392, 800, 450, 640, 360)]
AR6_RECS = AR5P_RECS[:8] + [(9, 320, 118, 0, 61)]
AR6B_RECS = AR6_RECS[:4] + [(5, 304, 240, 8, 0)] + AR6_RECS[5:7] + [(8, 320, 138, 0, 51)] + AR6_RECS[8:]
# address: (ar5p byte, ar6 byte) for every byte ar6 changes
CHANGED = {0x6F595280: (21, 65), 0x6F595281: (9, 24),                                                       # ratio entry 8 (21,9) -> (65,24)
           0x6F5AD388: (51, 61), 0x6F5AD38A: (189, 179),                                                    # AF row 9 y0, y1
           0x6F5AD4BE: (51, 61), 0x6F5AD4C2: (138, 118), 0x6F5AD4C6: (51, 61), 0x6F5AD4CA: (189, 179),     # face row 9 y, h, ymin, ymax
           0x6F410D1E: (51, 61), 0x6F410D32: (189, 179), 0x6F410D36: (51, 61)}                              # element 3207 bars
REC8 = {REC + 80 + i: (a, b) for i, (a, b) in enumerate(zip(struct.pack("<5H", 392, 800, 450, 640, 360), struct.pack("<5H", 9, 320, 118, 0, 61))) if a != b}


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar6")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        shas = B.main(out)
    spec = json.loads(B.AR5P.read_text())
    st = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blk = lambda ops: unpack(make.apply(st, ops)[0])[0][0].code
    return {"shas": shas, "out": buf.getvalue(), "spec": spec, "stock": st, "ar5p": blk(spec["ops"]), "out_dir": out,
            "6": json.loads((out / "e-p1-ar6-oplist.json").read_text()), "6b": json.loads((out / "e-p1-ar6b-oplist.json").read_text()),
            "bin6": (out / "p0-ar6.bin").read_bytes(), "bin6b": (out / "p0-ar6b.bin").read_bytes()}


def recs(img, n=9): return [struct.unpack_from("<5H", img, REC - BASE + 10 * i) for i in range(n)]


def diff(a, b): return {BASE + i: (a[i], b[i]) for i in range(len(a)) if a[i] != b[i]}


def test_ops_are_ar5p_with_six_new_values(r):
    a, p = r["spec"]["ops"], r["6"]["ops"]
    assert len(a) == len(p) == 352 and r["6"]["name"] == "e-p1-v26-ar6" and "sha256" not in r["6"] and r["6"]["stock"] == r["spec"]["stock"]
    changed = {o["offset"]: o for o, q in zip(a, p) if o != q}
    assert [(o["block"], o["offset"]) for o in a] == [(q["block"], q["offset"]) for q in p]
    assert set(changed) == {hex(x - BASE) for x in (0x6F59527E, 0x6F5AD384, 0x6F5AD4BC, 0x6F410D1C, 0x6F410D30, REC)}
    new = {int(q["offset"], 16) + BASE: q["new"] for q in p if "new" in q}
    assert new[0x6F59527E] == "15094118"                                         # (21,9) (65,24)
    assert new[0x6F5AD384] == "000040013d00b300"                                 # x 0-320, y 61-179
    assert new[0x6F5AD4BC] == "00003d004001760027003d001701b300"                 # 0, 61, 320, 118, 39, 61, 279, 179
    assert new[0x6F410D1C] == "40013d00" and new[0x6F410D30] == "0000b30040013d00"
    assert [struct.unpack_from("<5H", bytes.fromhex(new[REC]), 10 * i) for i in range(9)] == AR6_RECS


def test_exact_diff_against_ar5p(r):
    assert diff(r["ar5p"], r["bin6"]) == {**CHANGED, **REC8}
    assert len(REC8) == 10 and len(CHANGED) == 11


def test_rect_table_records_0_7_are_ar5p_and_readers_unmoved(r):
    assert recs(r["ar5p"]) == AR5P_RECS and recs(r["bin6"]) == AR6_RECS
    u32 = lambda img, x: struct.unpack_from("<I", img, x - BASE)[0]
    assert u32(r["bin6"], 0x6F532B64) == u32(r["bin6"], 0x6F532CB9) == REC
    assert r["bin6"][REC + 90 - BASE] == 0xFF and r["bin6"][REC - 1 - BASE] == 0xFF


def test_ar6_reads_back_as_65_24(r):
    img = r["bin6"]
    assert [struct.unpack_from("BB", img, 0x6F595270 - BASE + 2 * i) for i in range(10)] == [
        (4, 3), (3, 2), (16, 9), (6, 6), (19, 15), (7, 6), (6, 5), (21, 9), (65, 24), (16, 9)]
    assert struct.unpack_from("<4H", img, 0x6F5AD384 - BASE) == (0, 320, 61, 179) and struct.unpack_from("<4H", img, 0x6F5AD37C - BASE) == (0, 320, 51, 189)
    assert struct.unpack_from("<8H", img, 0x6F5AD4BC - BASE) == (0, 61, 320, 118, 39, 61, 279, 179)
    assert struct.unpack_from("<2H", img, 0x6F410D1C - BASE) == (320, 61) and struct.unpack_from("<4H", img, 0x6F410D30 - BASE) == (0, 179, 320, 61)
    assert struct.unpack_from("<H", img, 0x6F410CD6 - BASE) == (51,)              # element 3206 (21:9) keeps its 51
    # window of 65:24 in the height class: 240 * 24 / (3 * 65) = 29 of 60 cells
    assert 240 * 24 // (3 * 65) == 29
    # both jump tables send index 8 where index 7 and 1, 2 go (the height handler)
    for t, h in ((0x6F595B28, 0x6F533BDD), (0x6F595AD8, 0x6F532C65)):
        e = struct.unpack_from("<9I", img, t - BASE)
        assert e[1] == e[2] == e[7] == e[8] == h


def test_ar6b_is_ar6_plus_records_4_and_7(r):
    assert len(r["6b"]["ops"]) == 352 and r["6b"]["name"] == "e-p1-v26-ar6b" and "sha256" not in r["6b"]
    assert recs(r["bin6b"]) == AR6B_RECS
    assert r["shas"]["ar6"] != r["shas"]["ar6b"]
    assert "proper LCD rect records" in r["6b"]["description"] and "proper LCD rect records" not in r["6"]["description"]
    d = diff(r["bin6"], r["bin6b"])
    assert set(d) <= set(range(REC + 40, REC + 50)) | set(range(REC + 70, REC + 80)) and {REC + 40, REC + 70} <= set(d)
    others = {a: v for a, v in diff(r["ar5p"], r["bin6b"]).items() if not REC <= a < REC + 90}
    assert others == CHANGED


def test_no_new_space_and_no_pointer_into_the_table(r):
    s0 = unpack(r["stock"])[0][0].code
    assert set(s0[REC - BASE:REC + 90 - BASE]) == {0xFF}
    for name in ("bin6", "bin6b"):
        img = r[name]
        hits = [BASE + i for i in range(len(img) - 3) if (REC & 0x0FFFFFFF) - 0x10 <= struct.unpack_from("<I", img, i)[0] & 0x0FFFFFFF < (REC & 0x0FFFFFFF) + 90]
        assert hits == [0x6F532B64, 0x6F532CB9]


def test_stdout_and_sha(r):
    assert r["out"] == (f"ar6: ops 352; apply+verify OK; sha256 {r['shas']['ar6']}\n" f"ar6b: ops 352; apply+verify OK; sha256 {r['shas']['ar6b']}\n")
    assert all(len(v) == 64 for v in r["shas"].values())


def test_refuses_other_base_and_changed_inputs(r, tmp_path):
    with pytest.raises(AssertionError, match="ar5p"):
        B.main(tmp_path, b4.AR3)
    def mod(addr, new):
        s = copy.deepcopy(r["spec"])
        for o in s["ops"]:
            if int(o["offset"], 16) + BASE == addr: o["new"] = new
        return s
    for addr, new in ((0x6F59527E, "15094118"), (0x6F5AD384, "000040013d00b300"), (0x6F5AD4BC, "00003d004001760027003d001701b300"),
                      (0x6F410D1C, "40013d00"), (0x6F410D30, "0000b30040013d00")):
        with pytest.raises(AssertionError):
            B.ar6(mod(addr, new))
    with pytest.raises(AssertionError, match="rect table"):
        B.ar6(mod(REC, "ff" * 80 + "00" * 10))
    ops = B.ar6(r["spec"])
    k = [i for i, o in enumerate(ops) if int(o["offset"], 16) + BASE == REC][0]
    ops[k] = dict(ops[k], new=ops[k]["new"][:80] + "00" * 10 + ops[k]["new"][100:])          # record 4 no longer what index 4 reads today
    with pytest.raises(AssertionError):
        B.ar6b(ops)


def test_cli(r, tmp_path):
    p = subprocess.run([sys.executable, "-I", str(Path(B.__file__)), str(tmp_path)], capture_output=True, text=True, check=True)
    assert p.stdout.startswith(f"ar6: ops 352; apply+verify OK; sha256 {r['shas']['ar6']}\n")
    assert (tmp_path / "p0-ar6.bin").read_bytes() == r["bin6"]
