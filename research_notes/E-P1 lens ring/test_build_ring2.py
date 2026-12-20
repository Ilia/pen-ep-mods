"""Checks for e-p1-v27-ringprobe2 (issue #117, fallback D1): the builder's second variant, src/ring2.c + ringcmd.S + s0mf.c in the simulator
(test/scenarios.py build(v2=True)), the stock bytes the ring-on logic is modelled on, and the README's patch table. Expected values are
written out by hand from the stock bytes and the spec, not read back from the build.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_build_ring2.py -q
"""
import contextlib, copy, io, json, re, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ring as B
HOME = B.HOME
sys.path.insert(0, str(HOME / "test"))
import scenarios
from oe import unpack

ROOT = B.ROOT
TOOLS = ROOT / "build/toolchain/bin"
SPEC = ROOT / "builds/e-p1-v27-ringprobe2.json"
V1 = json.loads((ROOT / "builds/e-p1-v27-ringprobe.json").read_text())
S0 = json.loads((ROOT / "builds/e-p1-v26-s0.json").read_text())
V25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
BASE = 0x6F191420
RING_OFF, STATE_OFF, TEXT_OFF, STARTUP_OFF, HOOK_OFF, DATA_OFF = 0x1ABBE0, 0x1AC460, 0x1A2DE0, 0x205E0, 0x39E72E, 0x1A89E0
README = (HOME / "README.md").read_text()
STOCK = (ROOT / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes()
CODE = unpack(STOCK)[0][0].code


def off(op): return int(op["offset"], 16)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("ring2") / "a" / "b"
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        sha = B.main(d, d.parent / "spec.json", "ringprobe2")
    return {"dir": d, "sha": sha, "stdout": out.getvalue(), "spec": json.loads((d.parent / "spec.json").read_text()), "text": (d.parent / "spec.json").read_text()}


def test_build_is_the_committed_pinned_spec(built):
    s = built["spec"]
    assert SPEC.read_text() == built["text"] and built["text"].endswith("}\n")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"]          # sha256 right after stock_sha256
    assert s["name"] == "e-p1-v27-ringprobe2" and s["sha256"] == built["sha"] and built["sha"] in s["description"]
    assert s["stock"] == "OLY_E_068_1402_0000_0000.BIN"
    assert s["stock_sha256"] == "5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654"
    assert "BODY 2.6" in s["description"] and "0x6F23D886({256" in s["description"] and "PEAKING" in s["description"]
    assert len(s["ops"]) == 197 and len(built["sha"]) == 64
    assert built["stdout"] == f"ops: 195 (stage 0) - 0 + 2 new = 197; 25884 stock bytes changed; sha256 {built['sha']}\n"


def test_the_pinned_spec_makes_the_pinned_file():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/make.py"), str(SPEC)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0 and "(pinned)" in r.stdout, r.stdout + r.stderr


def test_ops_are_ringprobes_places_and_stage_0s_hook_digit_and_data(built):
    ops, v1 = built["spec"]["ops"], V1["ops"]
    assert [off(o) for o in ops] == [off(o) for o in v1[:-1]] + [STATE_OFF] and len(ops) == len(S0["ops"]) + 2      # the state moved up with the longer code
    changed = [off(o) for o, p in zip(ops, v1) if o != p]
    assert changed == [TEXT_OFF, RING_OFF, STATE_OFF]          # only the C text and the two probe ops differ from ringprobe (the start-up stub is the same)
    kept = {0x1DC646, DATA_OFF, HOOK_OFF}                                    # FIRMWARE digit, stage 0's .data, the 9-byte hook: stage 0's, byte for byte
    assert [o for o in ops if off(o) in kept and o["block"] == 0] == [o for o in S0["ops"] if off(o) in kept and o["block"] == 0]
    d = next(o for o in ops if off(o) == 0x1DC646)
    assert (d["expect"], d["new"]) == ("f8b824", "2c3200")                  # BODY 2.6: major digit from the op, minor from the canary
    s = next(o for o in ops if off(o) == STARTUP_OFF)
    new = bytes.fromhex(s["new"])
    assert len(new) == 23 and new[0] == 0xDD and new[5:13] == bytes.fromhex("0000fc8273da36af") and new[13:] == bytes.fromhex("dd21ed36000004df0004")


def test_the_startup_call_reaches_the_canary_and_the_hook_is_the_same(built):
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    new = bytes.fromhex(next(o for o in built["spec"]["ops"] if off(o) == STARTUP_OFF)["new"])
    assert 0x6F1B1A00 + struct.unpack_from("<i", new, 1)[0] == sym["_s0_canary"]
    assert sym["s0_lv"] == 0x6F334200 and sym["_ring_sample"] >= 0x6F33D000 and sym["_ring_cmd"] > sym["_ring_draw"]
    assert sym["_ring_cmd"] + 0x18 <= 0x6F33D880                                            # the thunk (24 B) is inside the code run


def test_sections_and_the_places_they_take(built):
    out = subprocess.run([str(TOOLS / "mn10300-elf-size"), "-A", str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    size = {l.split()[0]: (int(l.split()[1]), int(l.split()[2])) for l in out.splitlines() if l.startswith(".")}
    ring = next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)
    state = next(o for o in built["spec"]["ops"] if off(o) == STATE_OFF)
    assert size[".ring"] == (len(ring["new"]) // 2, 0x6F33D000) and 0 < size[".ring"][0] <= 0x880          # code + rodata + the thunk
    assert size[".ringdata"] == (34, 0xAF33D880) and size[".shadow"] == (312, 0xAF33D8C0) and size[".data"] == (2, 0xAF339E00)
    assert state["new"] == "00" * 34 and state["expect"] == "ff" * 34 and ring["expect"] == "ff" * size[".ring"][0]
    assert RING_OFF + 0x880 == STATE_OFF and STATE_OFF + 0x40 + 312 <= RING_OFF + 0xC00                  # code, state, shadow: in the #117 claim, no overlap


def test_new_bytes_are_ff_in_stock_and_v25_and_no_other_build_writes_them(built):
    v25c = unpack(__import__("make").apply(STOCK, V25["ops"])[0])[0][0].code
    for op in built["spec"]["ops"][-2:]:
        lo = off(op)
        assert set(CODE[lo:lo + len(op["new"]) // 2]) == {0xFF} and set(v25c[lo:lo + len(op["new"]) // 2]) == {0xFF}
    claim = range(0x1ABBE0, 0x1ABBE0 + 0xC00)                                # the claim, as block-0 offsets
    writers = {}
    for p in sorted((ROOT / "builds").glob("e-p1-*.json")):
        if p.stem == "e-p1-v27-ringprobe2":
            continue
        for o in json.loads(p.read_text())["ops"]:
            n = len(o["new"]) // 2 if "new" in o else sum(len(x["hex"]) // 2 if "hex" in x else x["length"] for x in o["parts"])
            if o["block"] == 0 and off(o) < claim.stop and off(o) + n > claim.start:
                writers.setdefault(p.stem, []).append(o)
    assert set(writers) == B.FAMILY - {"e-p1-v27-ringprobe2"}
    v1ring = [o for o in V1["ops"] if off(o) in (RING_OFF, 0x1AC3A0)]
    assert writers["e-p1-v27-ringprobe"] == v1ring and all(o in v1ring for o in writers["e-p1-v27-probe1"])


def test_check_places_lets_only_the_family_share_the_claim(built):
    ops = built["spec"]["ops"]
    other = [{"block": 0, "offset": hex(RING_OFF + 4), "new": "00"}]
    B.check_places(ops, {"e-p1-v27-ringprobe.json": other, "e-p1-v27-probe1.json": other, "e-p1-v27-ringprobe2.json": other, "e-p1-v27-ringprobe3.json": other, "e-p1-v27-ringprobe5.json": other})
    for name in ("e-p1-v26-fl08.json", "e-p1-v27-ringprobe4.json", "x.json"):
        with pytest.raises(AssertionError, match="writes in the #117 claim"):
            B.check_places(ops, {name: other})
    assert B.FAMILY == {"e-p1-v27-ringprobe", "e-p1-v27-ringprobe2", "e-p1-v27-ringprobe3", "e-p1-v27-ringprobe5", "e-p1-v27-ringprobe5b", "e-p1-v27-ringprobe6", "e-p1-v27-ringprobe7", "e-p1-v27-ringprobe8", "e-p1-v27-ringprobe9", "e-p1-v27-ringprobe10", "e-p1-v27-ringprobe11", "e-p1-v27-ringprobe12", "e-p1-v27-ringprobe13", "e-p1-v27-ringprobe14", "e-p1-v27-ringprobe15", "e-p1-v27-ringprobe16", "e-p1-v27-probe1"}


def test_merge_ops_shift(built):
    n = built["spec"]["ops"]
    sec = [dict(next(o for o in n if off(o) == k)) for k in (STARTUP_OFF, HOOK_OFF, TEXT_OFF, DATA_OFF, RING_OFF, STATE_OFF)]
    assert B.merge_ops(S0, copy.deepcopy(sec)) == n and B.ENTRY_GROWTH == 16
    with pytest.raises(AssertionError, match="^the start-up stub differs from stage 0's$"):
        B.merge_ops(S0, copy.deepcopy(sec), shift=B.ENTRY_GROWTH + 1)
    assert B.merge_ops(S0, copy.deepcopy(sec), shift=16) == n


def test_variants_table():
    assert set(B.VARIANTS) == {"ringprobe", "ringprobe2", "ringprobe3", "ringprobe5", "ringprobe6", "ringprobe7", "ringprobe8", "ringprobe9", "ringprobe10", "ringprobe11", "ringprobe12", "ringprobe13", "ringprobe14", "ringprobe15", "ringprobe16"}
    v1, v2 = B.VARIANTS["ringprobe"], B.VARIANTS["ringprobe2"]
    assert (v1["name"], v1["pin"], v1["asm"], v1["ring"], v1["ld"]) == ("e-p1-v27-ringprobe", False, (), "ring.c", "ring.ld")
    assert (v2["name"], v2["pin"], v2["asm"], v2["ring"], v2["ld"]) == ("e-p1-v27-ringprobe2", True, ("ringcmd",), "ring2.c", "ring2.ld")
    assert v1["s0c"] == B.S0 / "src/s0.c" and v2["s0c"] == HOME / "src/s0mf.c"
    assert B.spec_text(S0, [], "ab" * 32) == B.spec_text(S0, [], "ab" * 32, "ringprobe") and B.spec_text(S0, [], "ab" * 32)["name"] == "e-p1-v27-ringprobe"   # the default is the first probe
    s = B.spec_text(S0, [], "ab" * 32, "ringprobe")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "ops"] and ("ab" * 32) in s["description"]
    s = B.spec_text(S0, [], "ab" * 32, "ringprobe2")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"] and s["sha256"] == "ab" * 32


def test_cli_builds_the_named_variant(tmp_path):
    out = tmp_path / "o.json"
    r = subprocess.run([sys.executable, "-I", str(HOME / "build_ring.py"), str(tmp_path / "w"), str(out), "ringprobe2"], capture_output=True, text=True)
    spec = json.loads(out.read_text())
    assert r.returncode == 0 and spec["name"] == "e-p1-v27-ringprobe2" and spec["sha256"] in r.stdout
    assert r.stdout.startswith("ops: 195 (stage 0) - 0 + 2 new = 197; ") and " stock bytes changed; sha256 " in r.stdout


# ---- the stock behaviour the code is modelled on: bytes at the addresses cited in ring2.c / README (a changed stock file breaks the model) ----

STOCK_FACTS = [
    (0x6F20ED53, "fca0a0791f60"),                      # take_focus_manual: a0 = *0x601F79A0 (TakeFcs)
    (0x6F20ED5A, "f84001a001c80cf84002a001c805"),      # +1 == 1 or +2 == 1 (MF, S-AF+MF) ...
    (0x6F20ED68, "cc6101"),                            # ... else jmp 0x6F20EEC9: only the off
    (0x6F20ED8B, "9006f174f040a000c95f"),              # +6 == 0 ? else jmp 0x6F20EDF2
    (0x6F20ED95, "881cfac80001c9578001"),              # cmd == 256 ? else jmp; mov 1,d0
    (0x6F20ED9D, "8001f85106"),                        # +6 = 1 BEFORE the send
    (0x6F20EDA5, "f89b14fccc81"),                      # u16 cmd at (20,sp); mov 0x8481 (prm 33921),d0
    (0x6F20EDB8, "f8921698ddcaea02002034"),            # byte dir at (22,sp), a0 = packet, call 0x6F23D886,[a2],52 (rel32 0x0002EACA)
    (0x6F20EEC9, "f84006a001c805dfa020891dfac901"),    # not MF: +6 == 1 ? else ret; cmd == 257 ?
    (0x6F20EED3, "891dfac90101c97700f85006fca5487a"),  # cmd 257: +6 = 0 BEFORE the send
    (0x6F20EF13, "dd73e902002034"),                    # call 0x6F23D886,[a2],52 for the 257
    (0x6F20EE7C, "dd0aea02002034"),                    # ... the 259
    (0x6F20EE1E, "dd68ea02002034"),                    # ... the 257 in MF
    (0x6F20C99B, "f84206a000c9072c0001ca112c0301ca0c"),  # mode_update, MF: +6 == 0 -> 256 else 259
    (0x6F20C9AC, "f84206a001c92c2c0101cd9d23"),          # mode_update, not MF: +6 == 1 -> 257
    (0x6F20C8CD, "2005f040a001c90f00f0502c0101cd7824a020"),  # mode_end: +5 == 1 -> +5 = 0, cmd 257
    (0x6F20C80B, "9505f17df041a000c805cc95009e"),      # mode_start: +5 == 0 ?
    (0x6F20C818, "9e498001f05100f853152cff"),          # ... +5 = 1 ...
    (0x6F20C8A0, "2c0001cdb024a020"),                  # ... take_focus_manual(256)
]


@pytest.mark.parametrize("addr,hexs", STOCK_FACTS)
def test_stock_facts(addr, hexs):
    b = bytes.fromhex(hexs)
    assert CODE[addr - BASE:addr - BASE + len(b)] == b


def test_stock_lens_command_sender():
    """0x6F23D886: u16 at +0 is the command (256 / 257 / 259 -> sub 1 / 2 / 3), the byte at +2 the direction; the 4 stock callers' rel32 reach it"""
    for site in (0x6F20EDBC, 0x6F20EE1E, 0x6F20EE7C, 0x6F20EF13):
        assert CODE[site - BASE] == 0xDD and site + struct.unpack_from("<i", CODE, site - BASE + 1)[0] == 0x6F23D886
        assert CODE[site - BASE + 5:site - BASE + 7] == bytes.fromhex("2034")
    body = CODE[0x6F23D886 - BASE:0x6F23D886 - BASE + 0x40]
    assert body[12:16] == bytes.fromhex("f8400200") or body[12:15] == bytes.fromhex("f84002")        # movbu (2,a0),d0 : the direction
    assert bytes.fromhex("fac80001") in body and bytes.fromhex("fac80301") in body and bytes.fromhex("fac80101") in body   # cmp 256 / 259 / 257


def test_the_thunk_makes_the_same_call(built):
    """ringcmd.S: a packet {u16 cmd, u8 dir} at (4,sp), a0 -> it, `call 0x6F23D886,[a2],52`, frame closed"""
    ring = bytes.fromhex(next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)["new"])
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    at = int(next(l.split()[0] for l in nm.splitlines() if l.endswith(" T _ring_cmd")), 16) - 0x6F33D000
    expect = bytes.fromhex("f8fef8" "f89304" "f89606" "3c" "2004")                # add -8,sp ; movhu d0,(4,sp) ; movbu d1,(6,sp) ; mov sp,a0 ; add 4,a0
    assert ring[at:at + len(expect)] == expect
    call = at + len(expect)
    assert ring[call] == 0xDD and 0x6F33D000 + call + struct.unpack_from("<i", ring, call + 1)[0] == 0x6F23D886 and ring[call + 5:call + 7] == bytes.fromhex("2034")
    assert ring[call + 7:call + 7 + 5] == bytes.fromhex("f8fe08" "f0fc")           # add 8,sp ; rets


# ---- s0mf.c is stage 0's s0.c with exactly one clause removed ----

def strip(src):
    return re.sub(r"\s+", " ", re.sub(r"/\*.*?\*/", "", src, flags=re.S)).strip()


def test_s0mf_is_s0_without_the_peaking_clause():
    s0 = (B.S0 / "src/s0.c").read_text()
    clause = """	if (RB(TAKEFCS_MF) == 1 && (unsigned char)(fw_get(PRM_PEAKING) - 1) < 3) {
		owned = 0;
		return 0;
	}
"""
    assert s0.count(clause) == 1
    assert strip((HOME / "src/s0mf.c").read_text()) == strip(s0.replace(clause, ""))


# ---- the simulator ----

def test_simulator_script_v2(tmp_path):
    script = scenarios.build(v2=True)
    assert scenarios.run(tmp_path, v2=True) is None
    assert len(script.screens) >= 30 and len(script.ops) > 300


def test_the_simulator_ran_the_bytes_that_ship_v2(built, tmp_path):
    script = scenarios.build(v2=True)
    (tmp_path / "script.h").write_text(scenarios.header(script))
    subprocess.run([str(HOME / "test/run.sh"), str(tmp_path)], capture_output=True, check=True, env={"PATH": "/usr/bin:/bin", "VARIANT": "2"})
    ring = bytearray(bytes.fromhex(built["spec"]["ops"][-2]["new"]))
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    call = int(next(l.split()[0] for l in nm.splitlines() if l.endswith(" T _ring_cmd")), 16) - 0x6F33D000 + 12        # the thunk's call: rel32 to the fake here
    assert ring[call] == 0xDD
    ring[call + 1:call + 5] = bytes(4)
    for sec, want in ((".ring", bytes(ring).hex()), (".ringdata", built["spec"]["ops"][-1]["new"])):
        subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", "-j", sec, str(tmp_path / "test.elf"), str(tmp_path / "s.bin")], check=True)
        got = bytearray((tmp_path / "s.bin").read_bytes())
        if sec == ".ring":
            got[call + 1:call + 5] = bytes(4)
        assert bytes(got).hex() == want, sec


def test_a_failing_script_is_reported_by_op(tmp_path):
    """scenarios.run names the first failing op (7 bits per run): break an expectation and the label must come back"""
    real = scenarios.build
    try:
        def broken(v2=False, v3=False, v5=False):
            s = real(v2, v3)
            i = next(k for k, lab in enumerate(s.labels) if lab.startswith("A S-AF entered: 1 lens"))
            s.ops[i] = (s.ops[i][0], s.ops[i][1], 5)                              # expects 5 commands instead of 1
            return s
        scenarios.build = broken
        got = scenarios.run(tmp_path, v2=True)
    finally:
        scenarios.build = real
    assert got is not None and got[0] > 128 and got[1].startswith("A S-AF entered: 1 lens")       # the index needs both report runs


def test_every_changed_region_is_in_the_readme_table_v2(built):
    ops = built["spec"]["ops"]
    for op in [o for o, p in zip(ops, V1["ops"]) if o != p]:
        assert op["expect"][:16] in README and hex(BASE + off(op)).upper().replace("X", "x") in README.replace("0X", "0x"), op["note"]
    assert built["sha"] in README
