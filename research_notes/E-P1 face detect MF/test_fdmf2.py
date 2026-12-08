"""Checks for build_fdmf2.py (e-p1-v26-fdmf2) and fdmf2.S; every expected value is written out by hand from the stock disassembly.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_fdmf2.py -q
"""
import json, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_fdmf2 as B
sys.path.insert(0, str(B.ROOT / "tools"))
import make, merge_specs
from oe import unpack

BASE = 0x6F191420
TOOLS = B.ROOT / "build/toolchain/bin"
SPEC = B.ROOT / "builds/e-p1-v26-fdmf2.json"
V25 = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())
FL08 = json.loads((B.ROOT / "builds/e-p1-v26-fl08.json").read_text())
STOCK = (B.ROOT / "firmware" / V25["stock"]).read_bytes()
B0 = unpack(STOCK)[0][0].code
HEX = ("fcc811910000" "c91b" "87" "f1d2" "8024" "dd5fe60100c00c" "a001" "c810" "fccc11910000" "8d" "f1e8" "dc2e20e9ff" "00" "dfc00c"      # fdget2, 42 B
       "f8fefc" "8024" "dd3de60100c00c" "a001" "c80a" "fcdc34db356f" "f0f0" "df0004")                                          # cnd16, 27 B
MOV_FD = bytes.fromhex("fccc11910000")                  # mov 37137,d0
READERS = {0x6F20BEB3: "AF predicate 0x6F20BE9E, kept", 0x6F20EB53: "AF face-priority start, kept", 0x6F20F02B: "AF request packet, kept",
           0x6F2116D4: "PATCHED face predicate", 0x6F219B36: "PATCHED exposure packet", 0x6F235A4C: "PATCHED exposure packet",
           0x6F2530C2: "PATCHED packet", 0x6F56E4BA: "frame record copy (message 0x1003), kept",
           0x6F62F86C: "data bytes at 0x6F62F86C, no instruction"}
ENGINE_SITES = [0x6F2116DD, 0x6F219B3F, 0x6F235A55, 0x6F2530CB]
INFO_SITE = 0x6F34CEEE
SITES = ENGINE_SITES + [INFO_SITE]
CODE, CODE_LEN, CND, SLOT = 0x6F32E3B2, 69, 0x6F32E3DC, 0x6F3E77C0


def dis(code: bytes, start: int, stop: int, tmp_path) -> str:
    p = tmp_path / "d.bin"
    p.write_bytes(code)
    return subprocess.run([str(TOOLS / "mn10300-elf-objdump"), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={BASE:#x}",
                           f"--start-address={start:#x}", f"--stop-address={stop:#x}", str(p)], capture_output=True, text=True, check=True).stdout


def u16(a): return struct.unpack_from("<H", B0, a - BASE)[0]
def u32(a): return struct.unpack_from("<I", B0, a - BASE)[0]


@pytest.fixture(scope="module")
def built():
    spec = json.loads(SPEC.read_text())
    patched, edits = make.apply(STOCK, spec["ops"])
    assert make.verify(STOCK, patched, edits) == []
    v25p, _ = make.apply(STOCK, V25["ops"])
    return {"spec": spec, "b0": unpack(patched)[0][0].code, "v25": unpack(v25p)[0][0].code}


def test_code_bytes_are_the_assembled_source(tmp_path):
    subprocess.run([str(TOOLS / "mn10300-elf-as"), str(HERE / "fdmf2.S"), "-o", str(tmp_path / "f.o")], check=True)
    (tmp_path / "l.ld").write_text("SECTIONS { .text 0x6F32E3B2 : { *(.text) } getter = 0x6F1C0401; info = 0x6F34CA1E; cond16 = 0x6F35DB34; }\n")
    subprocess.run([str(TOOLS / "mn10300-elf-ld"), "-T", str(tmp_path / "l.ld"), "-o", str(tmp_path / "f.elf"), str(tmp_path / "f.o")], check=True)
    subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", str(tmp_path / "f.elf"), str(tmp_path / "f.bin")], check=True)
    asm = (tmp_path / "f.bin").read_bytes()
    assert asm == B.code() == bytes.fromhex(HEX) and len(asm) == CODE_LEN


def test_simulator_behaviour(tmp_path):
    r = subprocess.run([str(HERE / "run2.sh"), str(tmp_path)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "fdmf2.bin").read_bytes() == B.code()      # the simulator ran these bytes


def test_ops_are_v25_plus_code_five_sites_and_slot(built):
    ops, v = built["spec"]["ops"], V25["ops"]
    digit = next(o for o in FL08["ops"] if o["offset"] == "0x205E0")
    assert [o["offset"] for o in v if o not in ops] == ["0x205E0"] and [o for o in ops[:len(v)] if o not in v] == [digit]
    assert [o["offset"] for o in ops[len(v):]] == [f"0x{CODE - BASE:X}"] + [f"0x{a - BASE:X}" for a in SITES] + [f"0x{SLOT - BASE:X}"]
    assert built["spec"]["name"] == "e-p1-v26-fdmf2" and "sha256" not in built["spec"] and built["spec"]["stock_sha256"] == V25["stock_sha256"]


def test_committed_spec_is_regenerated(tmp_path):
    B.main(str(tmp_path / "x.json"))
    assert (tmp_path / "x.json").read_text() == SPEC.read_text()


def test_main_reports_the_file_and_the_op_count(tmp_path, capsys):
    B.main(str(tmp_path / "z.json"))
    assert capsys.readouterr().out == f"{tmp_path / 'z.json'}: 200 ops\n"


def test_command_line_writes_the_named_file(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(HERE / "build_fdmf2.py"), str(tmp_path / "y.json")], capture_output=True, text=True, check=True)
    assert r.stdout == f"{tmp_path / 'y.json'}: 200 ops\n"
    assert (tmp_path / "y.json").read_text() == SPEC.read_text()


def test_block0_differs_from_v25_only_at_digit_code_displacements_and_slot(built):
    a, b = built["v25"], built["b0"]
    diff = {BASE + i for i in range(len(a)) if a[i] != b[i]}
    want = {CODE + i for i in range(CODE_LEN) if B.code()[i] != 0xFF}
    for site in SITES:
        old, new = struct.pack("<i", 0x6F1C0401 - site), struct.pack("<i", CODE - site)
        want |= {site + 1 + i for i in range(4) if old[i] != new[i]}
    want |= {SLOT + i for i in range(4) if struct.pack("<I", 0x6F35DB34)[i] != struct.pack("<I", CND)[i]}
    digit = {BASE + i for i in range(0x205E0, 0x205F2) if a[i] != b[i]}
    assert digit and diff == want | digit
    assert b[0x205E0:0x205E2] == bytes.fromhex("8036")               # mov 0x36,d0: minor digit 6, as fl08 / sa-both2 / ar6bx
    assert struct.unpack_from("<I", b, SLOT - BASE)[0] == CND


def test_engine_site_context_in_stock():
    for site in ENGINE_SITES:
        o = site - BASE
        assert B0[o - 9:o] == MOV_FD + bytes.fromhex("900004"), hex(site)                  # mov 37137,d0 / mov 0,a0 / clr d1
        assert B0[o:o + 7] == b"\xdd" + struct.pack("<i", 0x6F1C0401 - site) + bytes.fromhex("c00c"), hex(site)    # call getter,[d2,d3],12


def test_info_getter_site_in_stock():
    o = 0x6F34CEEC - BASE                      # exthu d0 / exthu d1 / call getter,[d2,d3],12 / ret [],4
    assert B0[o:o + 12] == bytes.fromhex("1c1d" "dd1335e7ffc00c" "df0004")
    assert INFO_SITE == 0x6F34CEEC + 2
    # setting id -> tag table 0x6F3E4850: 362 FACE DETECT = 0x9111, 36 AF MODE = 0xC021, 115 S-AF+MF = 0x8DE1 (stays 0 in 0xC021)
    assert (u32(0x6F3E4850 + 4 * 362), u32(0x6F3E4850 + 4 * 36), u32(0x6F3E4850 + 4 * 115)) == (0x9111, 0xC021, 0x8DE1)
    # 0x6F34CA1E (the info getter) reaches 0x6F34CEEC through `call 0x6F34CEEC,[],4` at 0x6F34CA50
    assert B0[0x6F34CA50 - BASE:0x6F34CA55 - BASE] == bytes.fromhex("cd9c040004")


def test_grey_rule_data_in_stock():
    """Item 362 is checked by the rule engine (descriptor flag 0x10), its condition list holds 16, and nothing else uses 16 or its function."""
    T, F = 0x6F3E7DAC, 0x6F3E7780                       # rule records 12 B x 256 {item, list ptr, count}, condition function table
    recs = {u16(T + 12 * i): T + 12 * i for i in range(256)}
    r = recs[362]
    lst = list(B0[u32(r + 4) - BASE:u32(r + 4) - BASE + u32(r + 8)])
    assert lst == [4, 11, 14, 15, 16, 62]
    users = [u16(a) for a in recs.values() if 16 in B0[u32(a + 4) - BASE:u32(a + 4) - BASE + u32(a + 8)]]
    assert users == [362]
    assert u32(F + 4 * 16) == 0x6F35DB34 and F + 4 * 16 == SLOT
    refs = [BASE + i for i in range(len(B0) - 3) if struct.unpack_from("<I", B0, i)[0] == 0x6F35DB34]
    assert refs == [SLOT]                              # the only pointer to the stock condition; no direct call (below)
    # stock condition 16: setting 35 == 67 -> 1
    o, stock16 = 0x6F35DB34 - BASE, bytes.fromhex("cf80" "f8fefc" "08" "8023" "dde2eefeffc00c" "a043" "c904" "8a01" "88" "1c" "df8008")
    assert B0[o:o + len(stock16)] == stock16
    # the descriptor of item 362 (table 0x6F465B1C of pointers, ends at item 2000) has flags 0x10: the grey rule applies to the row
    desc = {}
    for i in range(200):
        p = u32(0x6F465B1C + 4 * i)
        if u16(p) == 2000:
            break
        desc[u16(p)] = p
    assert u16(desc[362] + 2) == 0x10 and u16(desc[36] + 2) == 0x10
    # the rule engine: 0x6F35D71F loops over the list and calls the function at table slot index through `calls (a0)`
    assert B0[0x6F35D786 - BASE:0x6F35D78B - BASE] == bytes.fromhex("54f380f0f0")


def test_patched_disassembly(built, tmp_path):
    text = dis(built["b0"], CODE, CODE + CODE_LEN, tmp_path)
    for frag in ("cmp\t37137,d0", "bne\t0x6f32e3d3", "mov\td1,d3", "mov\ta0,d2", "mov\t36,d0", "call\t0x6f34ca1e,[d2,d3],12", "cmp\t1,d0", "beq\t0x6f32e3d8",
                 "mov\t37137,d0", "mov\td3,d1", "mov\td2,a0", "jmp\t0x6f1c0401", "clr\td0", "ret\t[d2,d3],12", "add\t-4,sp", "beq\t0x6f32e3f4",
                 "mov\t1865800500,a0", "calls\t(a0)", "ret\t[],4"):
        assert frag in text, (frag, text)
    for site in SITES:
        assert "call\t0x6f32e3b2,[d2,d3],12" in dis(built["b0"], site, site + 7, tmp_path), hex(site)


def test_every_reader_of_the_value_is_accounted_for():
    hits = {BASE + i for i in range(len(B0) - 5) if B0[i:i + 6] == MOV_FD}
    assert hits == set(READERS)
    assert {a + 9 for a in READERS if READERS[a].startswith("PATCHED")} == set(ENGINE_SITES)


def test_free_space_is_free():
    lo, hi = CODE, CODE + CODE_LEN
    assert B0[lo - BASE:hi - BASE] == b"\xff" * CODE_LEN and B0[lo - BASE:lo - BASE + 78] == b"\xff" * 78      # the whole stock run up to 0x6F32E3FF
    for i in range(len(B0) - 3):        # no 32-bit word of stock points into the code (any alias)
        v = struct.unpack_from("<I", B0, i)[0]
        assert not (v >> 28 in (6, 0xA) and lo - 4 <= (v & 0x0FFFFFFF | 0x60000000) < hi), hex(BASE + i)
    for f in sorted((B.ROOT / "builds").glob("*.json")):         # no other build writes there, except fdmf and rc3 (= the merge with fdmf), which fdmf2 replaces (same run)
        for o in json.loads(f.read_text())["ops"]:
            if f.name not in (SPEC.name, "e-p1-v26-fdmf.json", "e-p1-v26-rc3.json") and not f.name.startswith("e-p1-v26-rc") and o["block"] == 0 and "new" in o:
                s = int(o["offset"], 16) + BASE
                assert not (s < hi and lo < s + len(o["new"]) // 2), (f.name, o["offset"])
                assert not (s < SLOT + 4 and SLOT < s + len(o["new"]) // 2), (f.name, o["offset"])    # nor in the table slot


def test_no_conflict_with_the_other_2_6_parts():
    specs = {n: json.loads((B.ROOT / f"builds/e-p1-v26-{n}.json").read_text())["ops"] for n in ("fl08", "sa-both2", "ar6bx", "artmenu", "fdmf2")}
    ops, rep = merge_specs.merge(V25["ops"], specs)
    assert rep["conflicts"] == [] and len(ops) > len(V25["ops"])
