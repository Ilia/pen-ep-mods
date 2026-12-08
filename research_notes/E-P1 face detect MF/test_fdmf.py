"""Checks for build_fdmf.py (e-p1-v26-fdmf) and fdget.S; every expected value is written out by hand from the stock disassembly.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_fdmf.py -q
"""
import json, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_fdmf as B
sys.path.insert(0, str(B.ROOT / "tools"))
import make, merge_specs
from oe import unpack

BASE = 0x6F191420
TOOLS = B.ROOT / "build/toolchain/bin"
SPEC = B.ROOT / "builds/e-p1-v26-fdmf.json"
V25 = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())
FL08 = json.loads((B.ROOT / "builds/e-p1-v26-fl08.json").read_text())
STOCK = (B.ROOT / "firmware" / V25["stock"]).read_bytes()
B0 = unpack(STOCK)[0][0].code
MOV_FD = bytes.fromhex("fccc11910000")                  # mov 37137,d0
# every `mov 37137,d0` in stock block 0 (V: whole-file byte scan = the disassembly's 8 hits)
READERS = {0x6F20BEB3: "AF predicate 0x6F20BE9E, kept", 0x6F20EB53: "AF face-priority start, kept", 0x6F20F02B: "AF request packet, kept",
           0x6F2116D4: "PATCHED face predicate", 0x6F219B36: "PATCHED exposure packet", 0x6F235A4C: "PATCHED exposure packet",
           0x6F2530C2: "PATCHED packet", 0x6F56E4BA: "frame record copy (message 0x1003), kept",
           0x6F62F86C: "data bytes at 0x6F62F86C, no instruction"}
SITES = [0x6F2116DD, 0x6F219B3F, 0x6F235A55, 0x6F2530CB]


def dis(code: bytes, start: int, stop: int, tmp_path) -> str:
    p = tmp_path / "d.bin"
    p.write_bytes(code)
    return subprocess.run([str(TOOLS / "mn10300-elf-objdump"), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={BASE:#x}",
                           f"--start-address={start:#x}", f"--stop-address={stop:#x}", str(p)], capture_output=True, text=True, check=True).stdout


@pytest.fixture(scope="module")
def built():
    spec = json.loads(SPEC.read_text())
    patched, edits = make.apply(STOCK, spec["ops"])
    assert make.verify(STOCK, patched, edits) == []
    v25p, _ = make.apply(STOCK, V25["ops"])
    return {"spec": spec, "b0": unpack(patched)[0][0].code, "v25": unpack(v25p)[0][0].code}


def test_stub_bytes_are_the_assembled_source(tmp_path):
    subprocess.run([str(TOOLS / "mn10300-elf-as"), str(HERE / "fdget.S"), "-o", str(tmp_path / "f.o")], check=True)
    (tmp_path / "l.ld").write_text("SECTIONS { .text 0x6F32E3D0 : { *(.text) } getter = 0x6F1C0401; }\n")
    subprocess.run([str(TOOLS / "mn10300-elf-ld"), "-T", str(tmp_path / "l.ld"), "-o", str(tmp_path / "f.elf"), str(tmp_path / "f.o")], check=True)
    subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", str(tmp_path / "f.elf"), str(tmp_path / "f.bin")], check=True)
    asm = (tmp_path / "f.bin").read_bytes()
    assert asm == B.stub() == bytes.fromhex("fca8a5791f60a001c80dfccc11910000dc2120e9ff00dfc00c") and len(asm) == 25


def test_simulator_behaviour(tmp_path):
    r = subprocess.run([str(HERE / "run.sh"), str(tmp_path)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "fdget.bin").read_bytes() == B.stub()      # the simulator ran these bytes


def test_ops_are_v25_plus_stub_and_four_sites(built):
    ops, v = built["spec"]["ops"], V25["ops"]
    digit = next(o for o in FL08["ops"] if o["offset"] == "0x205E0")
    assert [o["offset"] for o in v if o not in ops] == ["0x205E0"] and [o for o in ops[:len(v)] if o not in v] == [digit]
    assert [o["offset"] for o in ops[len(v):]] == ["0x19CFB0"] + [f"0x{a - BASE:X}" for a in SITES]
    assert built["spec"]["name"] == "e-p1-v26-fdmf" and "sha256" not in built["spec"] and built["spec"]["stock_sha256"] == V25["stock_sha256"]


def test_committed_spec_is_regenerated(tmp_path):
    B.main(str(tmp_path / "x.json"))
    assert (tmp_path / "x.json").read_text() == SPEC.read_text()


def test_command_line_writes_the_named_file(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(HERE / "build_fdmf.py"), str(tmp_path / "y.json")], capture_output=True, text=True, check=True)
    assert r.stdout == f"{tmp_path / 'y.json'}: 198 ops\n"
    assert (tmp_path / "y.json").read_text() == SPEC.read_text()


def test_block0_differs_from_v25_only_at_digit_stub_and_four_displacements(built):
    a, b = built["v25"], built["b0"]
    diff = {BASE + i for i in range(len(a)) if a[i] != b[i]}
    want = {0x6F32E3D0 + i for i in range(25) if B.stub()[i] != 0xFF}   # the displacement's top byte is 0xFF like the stock fill
    for site in SITES:
        old, new = struct.pack("<i", 0x6F1C0401 - site), struct.pack("<i", 0x6F32E3D0 - site)
        want |= {site + 1 + i for i in range(4) if old[i] != new[i]}
    digit = {BASE + i for i in range(0x205E0, 0x205F2) if a[i] != b[i]}
    assert digit and diff == want | digit
    assert b[0x205E0:0x205E2] == bytes.fromhex("8036")               # mov 0x36,d0: minor digit 6, as fl08 / sa-both2 / ar6bx


def test_site_context_in_stock():
    for site in SITES:
        o = site - BASE
        assert B0[o - 9:o] == MOV_FD + bytes.fromhex("900004"), hex(site)                  # mov 37137,d0 / mov 0,a0 / clr d1
        assert B0[o:o + 7] == b"\xdd" + struct.pack("<i", 0x6F1C0401 - site) + bytes.fromhex("c00c"), hex(site)    # call getter,[d2,d3],12


def test_every_reader_of_the_value_is_accounted_for():
    hits = {BASE + i for i in range(len(B0) - 5) if B0[i:i + 6] == MOV_FD}
    assert hits == set(READERS)
    assert {a + 9 for a in READERS if READERS[a].startswith("PATCHED")} == set(SITES)


def test_patched_disassembly(built, tmp_path):
    text = dis(built["b0"], 0x6F32E3D0, 0x6F32E3E9, tmp_path)
    for frag in ("movbu\t(0x601f79a5),d0", "cmp\t1,d0", "beq\t0x6f32e3e5", "mov\t37137,d0", "jmp\t0x6f1c0401", "clr\td0", "ret\t[d2,d3],12"):
        assert frag in text, (frag, text)
    for site in SITES:
        assert "call\t0x6f32e3d0,[d2,d3],12" in dis(built["b0"], site, site + 7, tmp_path), hex(site)


def test_free_space_is_free():
    lo, hi = 0x6F32E3D0, 0x6F32E3D0 + 25
    assert B0[lo - BASE:hi - BASE] == b"\xff" * 25 and B0[lo - BASE - 16:lo - BASE + 48] == b"\xff" * 64
    for i in range(len(B0) - 3):        # no 32-bit word of stock points into the stub (any alias)
        v = struct.unpack_from("<I", B0, i)[0]
        assert not (v >> 28 in (6, 0xA) and lo - 4 <= (v & 0x0FFFFFFF | 0x60000000) < hi), hex(BASE + i)
    for f in sorted((B.ROOT / "builds").glob("*.json")):         # no other build writes there
        for o in json.loads(f.read_text())["ops"]:
            if f.name not in (SPEC.name, "e-p1-v26-fdmf2.json", "e-p1-v26-rc3.json") and o["block"] == 0 and "new" in o:      # fdmf2 replaces fdmf and reuses the region; rc3 is the merge that contains fdmf
                s = int(o["offset"], 16) + BASE
                assert not (s < hi and lo < s + len(o["new"]) // 2), (f.name, o["offset"])


def test_no_conflict_with_the_other_2_6_parts():
    specs = {n: json.loads((B.ROOT / f"builds/e-p1-v26-{n}.json").read_text())["ops"] for n in ("fl08", "sa-both2", "ar6bx", "fdmf")}
    ops, rep = merge_specs.merge(V25["ops"], specs)
    assert rep["conflicts"] == [] and len(ops) > len(V25["ops"])
