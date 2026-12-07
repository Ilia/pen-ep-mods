"""Decode-back checks for build_ar5.py; expected values are written out by hand from the ar4a / stock bytes.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_ar5.py -q"""
import contextlib, io, json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import build_ar5 as B
import build_ar4 as b4
import make
from oe import unpack

BASE = 0x6F191420
CH9 = {0x6F5567B3: (0x41, 0x65), 0x6F56ECA8: (0x4D, 0x1D), 0x6F56F012: (0x51, 0x16), 0x6F56F98A: (0x40, 0x14)}   # beq displacement of code 9
CAP = 0x6F54FF1F


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    out = tmp_path_factory.mktemp("ar5")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = B.main(out)
    spec = json.loads(B.AR4A.read_text())
    st = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    blocks = lambda ops: [x.code for x in unpack(make.apply(st, ops)[0])[0][:2]]
    d = {"res": res, "stdout": buf.getvalue(), "spec": spec, "stock": [x.code for x in unpack(st)[0][:2]], "ar4a": blocks(spec["ops"]), "out": out}
    for n in ("ar5t", "ar5s", "ar5i", "ar5x"):
        d[n] = json.loads((out / f"e-p1-{n}-oplist.json").read_text())
        d[n + "_img"] = blocks(d[n]["ops"])
        d[n + "_p0"] = (out / f"p0-{n}.bin").read_bytes()
    return d


def diff(x, y, base=BASE): return {base + i: (x[i], y[i]) for i in range(len(x)) if x[i] != y[i]}


def test_base_is_ar4a_and_specs_are_unpinned(r):
    assert len(r["spec"]["ops"]) == 349
    assert {n: r["res"][n][0] for n in r["res"]} == {"ar5t": 349, "ar5s": 344, "ar5i": 350, "ar5x": 345}
    for n in ("ar5t", "ar5s", "ar5i", "ar5x"):
        s = r[n]
        assert s["name"] == f"e-p1-v26-{n}" and "sha256" not in s and s["stock"] == r["spec"]["stock"] and "stage 5" in s["description"]
        assert r["ar5s_p0"] == r["ar5s_img"][0] and r[n + "_p0"] == r[n + "_img"][0]
        assert len(r["res"][n][1]) == 64
        assert f"{n}: ops {r['res'][n][0]}; apply+verify OK; sha256 {r['res'][n][1]}" in r["stdout"]


def test_ar5t_changes_only_the_text(r):
    assert diff(r["ar4a"][0], r["ar5t_img"][0]) == {}
    d = diff(r["ar4a"][1], r["ar5t_img"][1], 0x0)
    # block 1 offset 0x21efe6: ar4a '65:24' record (len 5) -> 'XPAN' record (len 4), still zero padded to 28 B
    assert d == {0x21EFE6: (5, 4), 0x21EFEA: (0x36, 0x58), 0x21EFEC: (0x35, 0x50), 0x21EFEE: (0x3A, 0x41), 0x21EFF0: (0x32, 0x4E),
                 0x21EFF2: (0x34, 0)}
    c = r["ar5t_img"][1]
    assert c[0x21EFE6:0x21F002] == bytes.fromhex("0400" "0100" "5800" "5000" "4100" "4e00") + bytes(16)
    assert c[0x21F002:0x21F010] == r["ar4a"][1][0x21F002:0x21F010]       # 21:9 record untouched
    assert len(r["ar5t"]["ops"]) == 349 and r["ar5t"]["ops"][:] != r["spec"]["ops"]


def test_ar5i_is_one_byte(r):
    assert diff(r["ar4a"][0], r["ar5i_img"][0]) == {0x6F595B6C: (0x0B, 0x07)}
    assert diff(r["ar4a"][1], r["ar5i_img"][1]) == {}
    jt = struct.unpack_from("<10I", r["ar5i_img"][0], 0x6F595B4C - BASE)
    assert [hex(x) for x in jt] == ["0x6f533e0f", "0x6f533df0", "0x6f533df3", "0x6f533df7", "0x6f533dfb", "0x6f533dff", "0x6f533e03",
                                    "0x6f533e07", "0x6f533e07", "0x6f533e38"]
    assert r["ar5i"]["ops"][:349] == r["spec"]["ops"] and len(r["ar5i"]["ops"]) == 350
    code = r["ar5i_img"][0]
    assert code[0x6F533E07 - BASE:0x6F533E09 - BASE] == bytes([0x8A, 0x07]) and code[0x6F533E0B - BASE:0x6F533E0D - BASE] == bytes([0x8A, 0x08])


def test_ar5s_chains_send_9_to_code_8(r):
    c, s = r["ar5s_img"][0], r["stock"][0]
    for a, (old, new) in CH9.items():
        assert s[a - BASE] == old and c[a - BASE] == new
        assert s[a - 1 - BASE] == 0xC8 and s[a - 2 - BASE] == 9 and s[a - 3 - BASE] == 0xA0     # cmp 9,d0 ; beq
        assert (a - 1) + new == {0x6F5567B3: 0x6F556817, 0x6F56ECA8: 0x6F56ECC4, 0x6F56F012: 0x6F56F027, 0x6F56F98A: 0x6F56F99D}[a]
        assert c[a - 1 - BASE] == 0xC8
    # the dead code-9 blocks are stock again, the stubs are 0xFF again
    for a, n in ((0x6F5567F3, 5), (0x6F56ECF4, 5), (0x6F56F062, 9), (0x6F56F9C9, 6)):
        assert c[a - BASE:a - BASE + n] == s[a - BASE:a - BASE + n] != b"\xff" * n
    assert set(c[0x6F1B4B00 - BASE:0x6F1B4B60 - BASE]) == {0xFF}
    # code 8's own blocks keep the ar2 edits
    for a in (0x6F556819, 0x6F56ECC8, 0x6F56F02B, 0x6F56F9A0):
        assert c[a - BASE:a - BASE + 3] == r["ar4a"][0][a - BASE:a - BASE + 3]


def test_ar5s_cap_chain(r):
    c = r["ar5s_img"][0]
    # cmp 9,d0 ; bne 0x6F54FF33 ; mov 8,d0 ; jmp 0x6F54FF05 (rel32 = 0x6F54FF05 - 0x6F54FF21) ; 4 nops ; code 8 block unchanged
    assert c[0x6F54FF1B - BASE:0x6F54FF2A - BASE] == bytes.fromhex("a009" "c916" "8008" "dc" "e4ffffff" "cbcbcbcb")
    assert 0x6F54FF21 + struct.unpack("<i", c[0x6F54FF22 - BASE:0x6F54FF26 - BASE])[0] == 0x6F54FF05
    assert c[0x6F54FF05 - BASE:0x6F54FF1B - BASE] == bytes.fromhex("a008" "c914" "86" "1e" "faca000a" "c30c" "2c000a" "f070" "2c4804" "ca16")


# every table cell that carries a code-9 value: (address of code 9's bytes, bytes, distance to code 8's)
CELLS = [(0x6F5ADDD0, 36, 36), (0x6F5ADF14, 36, 36)] + [(a, 4, 8) for a in (0x6F3EE6C8, 0x6F3EEB30, 0x6F3EEAE0, 0x6F3EEA90, 0x6F3EEA40, 0x6F3EE9F0, 0x6F3EE900, 0x6F3EE860, 0x6F3EE720)] \
    + [(a, 4, 4) for a in (0x6F344954, 0x6F34497C, 0x6F344A48, 0x6F344A1C, 0x6F344A70, 0x6F3449A4, 0x6F344A98, 0x6F3449CC, 0x6F3449F4, 0x6F344AC0, 0x6F5A3528)] \
    + [(a, 2, 2) for a in (0x6F5AE07A, 0x6F5AE08C, 0x6F5AE09E, 0x6F5AE0B0, 0x6F5AE0C2, 0x6F5AE0E6, 0x6F5AE15C, 0x6F5AE16E)] \
    + [(0x6F5AD8F4, 1, 1), (0x6F5AD8FD, 1, 1)] + [(0x6F5ADFCF + 9 * i + 1, 1, 1) for i in range(18)]


def test_ar5s_code_9_values_are_code_8s(r):
    c = r["ar5s_img"][0]
    assert len(CELLS) == 2 + 9 + 11 + 8 + 2 + 18
    for a, n, k in CELLS:
        assert c[a - BASE:a - BASE + n] == c[a - k - BASE:a - k + n - BASE], hex(a)
    # spot values written by hand: W row 4032 x 1728 for both, size set 1920 x 824, area % 57, T2 14, pair (18,14)
    assert c[0x6F5ADDD0 - BASE:0x6F5ADDD0 - BASE + 4] == bytes.fromhex("c00f0000") and c[0x6F5ADF14 - BASE:0x6F5ADF14 - BASE + 4] == bytes.fromhex("c0060000")
    assert c[0x6F344954 - BASE:0x6F344958 - BASE] == bytes.fromhex("80073803")
    assert c[0x6F5ADFD0 - BASE] == 57 and c[0x6F5AD8FD - BASE] == 14 and c[0x6F5A3528 - BASE:0x6F5A352C - BASE] == bytes.fromhex("12000e00")


def test_ar5s_exact_diff_against_ar4a(r):
    d = diff(r["ar4a"][0], r["ar5s_img"][0])
    regions = [(0x6F1B4B00, 0x6F1B4B52)] + [(a, a + 11) for a in (0x6F5567F3, 0x6F56ECF4, 0x6F56F062, 0x6F56F9C9, CAP)] + [(a, a + 1) for a in CH9] \
        + [(a, a + n) for a, n, _ in CELLS]
    assert all(any(lo <= a < hi for lo, hi in regions) for a in d), [hex(a) for a in d if not any(lo <= a < hi for lo, hi in regions)]
    # nothing in the LV / menu / label / AF / face / bars / GUI ranges moved
    for lo, hi in ((0x6F33A100, 0x6F33A230), (0x6F410C00, 0x6F410D50), (0x6F5AD33C, 0x6F5AD4D0), (0x6F595270, 0x6F595280), (0x6F3E5800, 0x6F3E5808), (0x6F4BC140, 0x6F4BC1E0)):
        assert not [a for a in d if lo <= a < hi]
    assert diff(r["ar4a"][1], r["ar5s_img"][1], 0) == {}
    assert len(d) == 192 and len([a for a in d if 0x6F1B4B00 <= a < 0x6F1B4B60]) == 12 + 13 + 13 + 12 + 26
    removed = {int(o["offset"], 16) + BASE for o in r["spec"]["ops"] if o["block"] == 0} - {int(o["offset"], 16) + BASE for o in r["ar5s"]["ops"] if o["block"] == 0}
    assert removed == {0x6F1B4B00, 0x6F1B4B0C, 0x6F1B4B1C, 0x6F1B4B2C, 0x6F1B4B38, 0x6F5567F3, 0x6F56ECF4, 0x6F56F062, 0x6F56F9C9}      # the cap hook is replaced in place


def test_ar5x_is_the_union(r):
    assert diff(r["ar5s_img"][0], r["ar5x_img"][0]) == {0x6F595B6C: (0x0B, 0x07)}
    assert diff(r["ar5t_img"][1], r["ar5x_img"][1], 0) == {}
    assert diff(r["ar4a"][0], r["ar5x_img"][0]) == {**diff(r["ar4a"][0], r["ar5s_img"][0]), 0x6F595B6C: (0x0B, 0x07)}
    assert len(r["ar5x"]["ops"]) == 345


def test_label_op_refuses_a_longer_text():
    mk = lambda n: [{"block": 1, "offset": hex(B.LABEL_OFF), "expect": "00" * n, "new": "00" * n, "note": ""}]
    B.label(mk(14))                                     # 'XPAN' record: 4 + 8 + 2 bytes fits exactly
    ops = mk(12)
    with pytest.raises(AssertionError):
        B.label(ops)
    with pytest.raises(AssertionError):
        B.find(ops, 0, B.LABEL_OFF)


def test_main_refuses_another_base(tmp_path):
    spec = json.loads(B.AR4A.read_text())
    spec["ops"] = spec["ops"][:-1]
    p = tmp_path / "x.json"
    p.write_text(json.dumps(spec))
    with pytest.raises(AssertionError):
        B.main(tmp_path / "o", p)


def test_cli_passes_out_dir_and_spec(tmp_path):
    p = subprocess.run([sys.executable, "-I", B.__file__, str(tmp_path / "o"), str(tmp_path / "missing.json")], capture_output=True, text=True)
    assert p.returncode != 0 and "FileNotFoundError" in p.stderr and "missing.json" in p.stderr
