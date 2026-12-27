"""Tests of #203's vignette stubs: the seven ops applied to the stock block in memory, disassembled and run.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with pytest-cov pytest -q test_vignette.py
"""
import json
from hashlib import sha256
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "E-P3 site map")]
import vignette_ops as V  # noqa: E402
import build_vignette as builder  # noqa: E402
import e3map  # noqa: E402
from am33run import Cpu  # noqa: E402
from e3map import Body  # noqa: E402

REC, OBJ, SP = 0x100000, 0x200000, 0x300000
FX = (15590, 15591, 15592, 15593, 15594, 15595)         # master, soft focus, pin hole, ..., ..., ...
FILTERS = [1, 2, 7, 99, *range(100, 110), 110, 255]


class Img:
    def __init__(self, path):
        self.stock = e3map.body("e085")
        self.ops, self.sym = V.ops(self.stock)
        d = bytearray(self.stock.b0)
        for o in self.ops:
            i, new = int(o["offset"], 16), bytes.fromhex(o["new"])
            assert d[i:i + len(new)].hex() == o["expect"]
            d[i:i + len(new)] = new
        path.write_bytes(d)
        self.path, self.body, self.cache = path, Body("e085", bytes(d), self.stock.base), {}
        for lo, n in ((V.REGION, self.sym["VTAB"] - V.REGION), *((a & ~0xF, 0x40) for a, _ in V.JUMPS.values())):
            self.listing(lo, n)

    def listing(self, a, n):
        r = subprocess.run([str(e3map.OBJDUMP), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={self.body.base:#x}",
                            f"--start-address={a:#x}", f"--stop-address={a + n:#x}", str(self.path)],
                           capture_output=True, text=True, check=True)
        out = e3map.parse_objdump(r.stdout)
        self.cache |= {ad: (len(by), t) for ad, by, t in out}
        return out

    def insn(self, a):
        if a not in self.cache:
            self.listing(a, 16)
        return self.cache[a]


@pytest.fixture(scope="module")
def img(tmp_path_factory):
    return Img(tmp_path_factory.mktemp("v") / "p0.bin")


def cells(img, looks):
    """VTAB as a build with these slots' looks leaves it."""
    return {img.sym["VTAB"] + 4 * k: (img.sym["SLOTS"] + 128 * k if k in looks or k == 5 else 0) for k in range(6)}


def record(filt, fx):
    return {REC + 14947: filt} | {REC + o: v for o, v in zip(FX, fx)}


def want(filt, fx, looks):
    """The six effect bytes after a look with a vignette is taken into account."""
    if filt - 100 not in looks or not 100 <= filt < 105:
        return fx
    return (1, fx[1], 1, *fx[3:]) if fx[0] == 1 else (1, 0, 1, 0, 0, 0)


FXS = [(0, 0, 0, 0, 0, 0), (0, 1, 0, 1, 1, 1), (1, 1, 0, 0, 1, 0), (1, 0, 1, 0, 0, 0)]


@pytest.mark.parametrize("site,rec,back", [("S1", "d2", 0x6E794031), ("S2", "a2", 0x6EB5BAE1)])
def test_record_fill(img, site, rec, back):
    for looks in (set(), {0, 1, 4, 9}, set(range(10))):
        for filt in FILTERS:
            for fx in FXS:
                r = dict(d0=fx[5], d1=9, d2=REC + 15595 if site == "S2" else 0, d3=7, a0=1, a1=2, a2=3, a3=4, sp=SP)
                r[rec] = REC
                keep = {k: r[k] for k in ("d2", "d3", "a2", "a3", "sp")}
                mem = record(filt, (*fx[:5], 0xEE)) | cells(img, looks)
                assert Cpu(img.insn, img.body, r, mem).run(V.JUMPS[site][0], {back}) == back
                assert tuple(mem[REC + o] for o in FX) == want(filt, fx, looks), (looks, filt, fx)
                assert {k: r[k] for k in keep} == keep
                assert site == "S1" or r["d0"] == 17601


def test_bracketing_takes_each_filters_own_look(img):
    for base_fx in FXS:                                         # the user's settings
        for filt in range(100, 110):
            looks = {0, 3}
            asked = []

            def getter(c):
                asked.append(c.r["d0"])
                val = {25089: base_fx[0], 25041: base_fx[2]}[c.r["d0"]]
                assert c.r["a0"] == 0 and c.r["d1"] == 0
                c.r.update(d0=val, d1=88, a0=77, a1=66)
            polluted = want(100, base_fx, looks)                # the base filter's look had set the copied bytes
            mem = record(filt, (*polluted[:5], 0xEE)) | cells(img, looks) | {SP + 0: 5, SP + 4: 6}
            r = dict(d0=polluted[5], d1=0, d2=1, d3=2, a0=REC, a1=0, a2=3, a3=4, sp=SP)
            assert Cpu(img.insn, img.body, r, mem, {V.SYMS["GETPRM"]: getter}).run(V.JUMPS["S3"][0], set()) == -1
            got = tuple(mem[REC + o] for o in FX)
            assert asked == [25089, 25041]
            assert (got[0], got[2]) == ((1, 1) if filt - 100 in looks else (base_fx[0], base_fx[2]))
            assert (r["sp"], r["d2"], r["a2"], mem[SP], mem[SP + 4]) == (SP, 1, 3, 5, 6)      # saved registers untouched


def test_buffer_plan_agrees_with_the_record(img):
    for looks in (set(), {0, 2, 8}):
        for filt in FILTERS:
            for master in (0, 1):
                r = dict(d0=0, d1=0, d2=master, d3=filt, a0=0, a1=0, a2=0, a3=0, sp=SP)
                end = Cpu(img.insn, img.body, r, cells(img, looks)).run(V.JUMPS["W"][0], {0x6E8E6267, 0x6E8E61EB})
                heavy = master or want(filt, FXS[0], looks)[0] or filt == 105
                assert end == (0x6E8E6267 if heavy else 0x6E8E61EB), (looks, filt, master)
                assert r["d3"] == filt


def test_map_build_takes_the_slots_table(img):
    for name, site in V.CALLS.items():
        ins = img.listing(site, 7)[0]
        assert ins[2] == f"call\t{img.sym[name]:#x},[d2,d3,a2],28"
        for filt in FILTERS:
            r = dict(d0=0, d1=0, d2=1, d3=2, a0=0x5000, a1=0, a2=OBJ if name == "T2" else 0x44, a3=4, sp=SP)
            mem = {OBJ + 76: REC, REC + 14947: filt} | cells(img, {0, 1}) | ({SP + 32: OBJ} if name == "T1" else {})
            Cpu(img.insn, img.body, r, mem).run(img.sym[name], {img.sym["BODY"]})
            k = filt - 100
            tab = img.sym["SLOTS"] + 128 * k if k in (0, 1, 5) else V.SLOT105
            assert mem[SP + 12] == tab and r["a0"] == 0x5000, (name, filt)
    n = 0x6E744249 - V.STAGE
    assert img.body.at(img.sym["BODY"], n) == img.stock.at(V.STAGE, n)
    end = [t for _, _, t in img.listing(img.sym["BODY"] + n, 13)]
    assert end[:4] == ["mov\t(12,sp),a1", f"call\t{V.BUILD:#x},[d2,d3,a2,a3],80", "exthu\td0", "ret\t[d2,d3,a2],28"]
    assert img.body.at(V.SLOT105, 128) == img.stock.at(V.SLOT105, 128)
    assert img.body.at(img.sym["VTAB"], 24) == bytes(20) + (img.sym["SLOTS"] + 640).to_bytes(4, "little")
    assert img.body.at(img.sym["SLOTS"] + 640 + 48, 2) == (692).to_bytes(2, "little")


def test_no_branch_lands_inside_a_patched_site(img):
    for a, stock in V.JUMPS.values():
        inside = range(a + 1, a + len(stock) // 2)
        lst = subprocess.run([str(e3map.OBJDUMP), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={img.stock.base:#x}",
                              f"--start-address={a - 0x400:#x}", f"--stop-address={a + 0x400:#x}",
                              str(e3map.ROOT / "build" / e3map.BODIES["e085"][0] / "b0.bin")], capture_output=True, text=True, check=True).stdout
        assert not [t for _, _, t in e3map.parse_objdump(lst) if t[0] == "b" and any(hex(x) in t for x in inside)]


def test_plan_function_reads_the_filter_setting(img):
    t = [x for _, _, x in img.listing(0x6E8E6179, 0x20)]
    assert (t[0], t[4], t[5]) == ("mov\t38017,d0", "mov\td0,d3", "mov\t25089,d0")


def test_refusals_and_main(img, tmp_path, capsys, monkeypatch):
    assert V.main([]) == 0
    assert "site W" in capsys.readouterr().out
    assert not (tmp_path / "o.json").exists()
    assert V.main([str(tmp_path / "o.json")]) == 0
    assert json.loads((tmp_path / "o.json").read_text()) == img.ops and "site W" in capsys.readouterr().out
    bad = bytearray(img.stock.b0)
    bad[img.stock.off(0x6E8E61E4)] ^= 1
    with pytest.raises(ValueError, match="site W"):
        V.ops(Body("e085", bytes(bad), img.stock.base))
    monkeypatch.setattr(V, "REGION_END", V.REGION + 16)
    with pytest.raises(ValueError, match="full"):
        V.ops(img.stock)


def test_combined_build(img, monkeypatch):
    root = e3map.ROOT
    monkeypatch.setattr(builder, "unpack", lambda stock: ([type("Main", (), {"code": img.stock.b0})], None))
    monkeypatch.setattr(builder, "apply", lambda stock, ops: (b"packed", {1: 2}))
    monkeypatch.setattr(builder, "verify", lambda stock, packed, edits: [] if (packed, edits) == (b"packed", {1: 2}) else ["bad"])
    spec = builder.build()
    assert spec["name"] == "e-p3-v27-vignette" and "#203" in spec["description"]
    assert "sha256" not in spec
    assert spec["stock_sha256"] == sha256((root / "firmware" / spec["stock"]).read_bytes()).hexdigest()
    base = json.loads((root / "builds/e-p3-v27-colour.json").read_bytes())["ops"]
    ops = spec["ops"]
    assert len(ops) == 507
    assert ops[:8] + ops[9:500] == base[:8] + base[9:]
    assert bytes.fromhex(ops[8]["new"]).decode("utf-16le") == "%X.V\0"
    region = ops[500]
    prefix, copied, suffix = region["parts"]
    assert copied == {"copy": "0x142dfa", "length": 47}
    data = bytes.fromhex(prefix["hex"]) + img.stock.at(0x6E74421A, 47) + bytes.fromhex(suffix["hex"])
    assert int(region["offset"], 16) == img.stock.off(0x6EA7F600)
    assert region["expect_sha256"] == sha256(b"\xff" * 1088).hexdigest()
    assert data == img.body.at(0x6EA7F600, 1088)
    assert sha256(data).hexdigest() == "a5907e9207e3ff39187a62c1231b8ebfb213dbe579e87f9b9a388afb812c508e"
    assert all("address" not in op for op in ops[500:])
    assert {int(op["offset"], 16) + img.stock.base for op in ops[501:]} == {
        0x6E79402B, 0x6EB5BADA, 0x6E8E2DBE, 0x6E8E61E4, 0x6E8DED23, 0x6E8DEE43}
    monkeypatch.setattr(builder, "verify", lambda *args: ["damaged"])
    with pytest.raises(ValueError, match="damaged"):
        builder.build()
    monkeypatch.setattr(Path, "read_bytes", lambda path: b"")
    with pytest.raises(ValueError, match="stock E085"):
        builder.build()


def test_corrupt_or_overlapping_vignette(img, monkeypatch):
    damaged = bytearray(img.stock.b0)
    damaged[img.stock.off(V.STAGE)] ^= 1
    with pytest.raises(ValueError, match="unexpected vignette"):
        builder.combine(bytes(damaged))
    load = builder.source
    collision = dict(block=0, offset=hex(img.stock.off(0x6EA7FA3F)), new="ff")
    monkeypatch.setattr(builder, "source", lambda *args: [*load(*args), collision])
    with pytest.raises(ValueError, match="overlap"):
        builder.combine(img.stock.b0)
