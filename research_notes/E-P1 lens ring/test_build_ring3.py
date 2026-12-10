"""Checks for e-p1-v27-ringprobe3 (issue #117, R1 probe P-a): the builder's third variant, src/ring3.c in the simulator (test/scenarios.py build(v3=True)),
its spec against ringprobe2's, its places in the #117 claim, and the README's section 9. Expected values are written out by hand, not read back from the build.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_build_ring3.py -q
"""
import contextlib, io, json, struct, subprocess, sys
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
SPEC = ROOT / "builds/e-p1-v27-ringprobe3.json"
V2 = json.loads((ROOT / "builds/e-p1-v27-ringprobe2.json").read_text())
V1 = json.loads((ROOT / "builds/e-p1-v27-ringprobe.json").read_text())
S0 = json.loads((ROOT / "builds/e-p1-v26-s0.json").read_text())
V25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
BASE = 0x6F191420
RING_OFF, STATE_OFF, TEXT_OFF = 0x1ABBE0, 0x1AC5E0, 0x1A2DE0       # the code run is 0xA00 long: the state at +0xA00
README = (HOME / "README.md").read_text()
STOCK = (ROOT / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes()
CODE = unpack(STOCK)[0][0].code


def off(op): return int(op["offset"], 16)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("ring3") / "a" / "b"
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        sha = B.main(d, d.parent / "spec.json", "ringprobe3")
    return {"dir": d, "sha": sha, "stdout": out.getvalue(), "spec": json.loads((d.parent / "spec.json").read_text()), "text": (d.parent / "spec.json").read_text()}


def test_build_is_the_committed_pinned_spec(built):
    s = built["spec"]
    assert SPEC.read_text() == built["text"] and built["text"].endswith("}\n")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"]
    assert s["name"] == "e-p1-v27-ringprobe3" and s["sha256"] == built["sha"] and built["sha"] in s["description"]
    assert s["stock"] == "OLY_E_068_1402_0000_0000.BIN"
    assert s["stock_sha256"] == "5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654"
    for word in ("BODY 2.6", "0x80", "0xFF", "get(0x8481)+2", "12th pass", "0x601E9B52"):
        assert word in s["description"]
    assert len(s["ops"]) == 197 and len(built["sha"]) == 64
    assert built["stdout"] == f"ops: 195 (stage 0) - 0 + 2 new = 197; 26050 stock bytes changed; sha256 {built['sha']}\n"


def test_the_pinned_spec_makes_the_pinned_file():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/make.py"), str(SPEC)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0 and "(pinned)" in r.stdout, r.stdout + r.stderr


def test_ops_are_ringprobe2s_but_the_text_the_ring_code_and_the_state(built):
    ops = built["spec"]["ops"]
    assert [off(o) for o in ops] == [off(o) for o in V2["ops"][:-1]] + [STATE_OFF]          # the state moved up with the longer code
    assert [off(o) for o, p in zip(ops, V2["ops"]) if o != p] == [TEXT_OFF, RING_OFF, STATE_OFF]      # the text: the calls into the ring code moved
    ring = next(o for o in ops if off(o) == RING_OFF)
    assert len(ring["new"]) // 2 > 2109 and len(ring["new"]) // 2 <= 0xA00                       # more code than ringprobe2, inside the 0xA00 run
    s2, s3 = (bytes.fromhex(next(o for o in x if off(o) == TEXT_OFF)["new"]) for x in (V2["ops"], ops))
    assert len(s2) == len(s3) == 829 and sum(a != b for a, b in zip(s2, s3)) <= 8              # only call displacements differ


def test_sections_and_the_places_they_take(built):
    out = subprocess.run([str(TOOLS / "mn10300-elf-size"), "-A", str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    size = {l.split()[0]: (int(l.split()[1]), int(l.split()[2])) for l in out.splitlines() if l.startswith(".")}
    ring = next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)
    state = next(o for o in built["spec"]["ops"] if off(o) == STATE_OFF)
    assert size[".ring"] == (len(ring["new"]) // 2, 0x6F33D000) and 0 < size[".ring"][0] <= 0xA00
    assert size[".ringdata"] == (34, 0xAF33DA00) and size[".shadow"] == (390, 0xAF33DA40) and size[".data"] == (2, 0xAF339E00)      # 15 rows x 26
    assert state["new"] == "00" * 34 and state["expect"] == "ff" * 34 and ring["expect"] == "ff" * size[".ring"][0]
    assert RING_OFF + 0xA00 == STATE_OFF and STATE_OFF + 0x40 + 390 <= RING_OFF + 0xC00 and 0xAF33DA40 + 390 == scenarios.SHADOW_END3      # in the claim, no overlap


def test_startup_call_and_the_thunk(built):
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    new = bytes.fromhex(next(o for o in built["spec"]["ops"] if off(o) == 0x205E0)["new"])
    assert 0x6F1B1A00 + struct.unpack_from("<i", new, 1)[0] == sym["_s0_canary"]
    assert sym["_ring_sample"] >= 0x6F33D000 and sym["_ring_cmd"] > sym["_ring_draw"] and sym["_ring_cmd"] + 0x18 <= 0x6F33DA00
    ring = bytes.fromhex(next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)["new"])       # the thunk: packet at (4,sp), call 0x6F23D886,[a2],52
    at = sym["_ring_cmd"] - 0x6F33D000
    expect = bytes.fromhex("f8fef8" "f89304" "f89606" "3c" "2004")
    assert ring[at:at + len(expect)] == expect
    call = at + len(expect)
    assert ring[call] == 0xDD and 0x6F33D000 + call + struct.unpack_from("<i", ring, call + 1)[0] == 0x6F23D886 and ring[call + 5:call + 7] == bytes.fromhex("2034")
    assert ring[call + 7:call + 12] == bytes.fromhex("f8fe08" "f0fc")


def test_new_bytes_are_ff_in_stock_and_v25_and_only_the_family_writes_there(built):
    v25c = unpack(__import__("make").apply(STOCK, V25["ops"])[0])[0][0].code
    for op in built["spec"]["ops"][-2:]:
        lo = off(op)
        assert set(CODE[lo:lo + len(op["new"]) // 2]) == {0xFF} and set(v25c[lo:lo + len(op["new"]) // 2]) == {0xFF}
    writers = set()
    for p in sorted((ROOT / "builds").glob("e-p1-*.json")):
        if p.stem == "e-p1-v27-ringprobe3":
            continue
        for o in json.loads(p.read_text())["ops"]:
            n = len(o["new"]) // 2 if "new" in o else sum(len(x["hex"]) // 2 if "hex" in x else x["length"] for x in o["parts"])
            if o["block"] == 0 and off(o) < 0x1ABBE0 + 0xC00 and off(o) + n > 0x1ABBE0:
                writers.add(p.stem)
    assert writers == {"e-p1-v27-ringprobe", "e-p1-v27-probe1", "e-p1-v27-ringprobe2", "e-p1-v27-ringprobe5", "e-p1-v27-ringprobe5b"} == B.FAMILY - {"e-p1-v27-ringprobe3"}
    assert V1["name"] == "e-p1-v27-ringprobe"


def test_variant_table_and_cli(tmp_path):
    v = B.VARIANTS["ringprobe3"]
    assert (v["name"], v["pin"], v["asm"], v["ring"], v["ld"], v["s0c"]) == ("e-p1-v27-ringprobe3", True, ("ringcmd",), "ring3.c", "ring3.ld", HOME / "src/s0mf.c")
    s = B.spec_text(S0, [], "ab" * 32, "ringprobe3")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"] and s["sha256"] == "ab" * 32 and ("ab" * 32) in s["description"]
    out = tmp_path / "o.json"
    r = subprocess.run([sys.executable, "-I", str(HOME / "build_ring.py"), str(tmp_path / "w"), str(out), "ringprobe3"], capture_output=True, text=True)
    spec = json.loads(out.read_text())
    assert r.returncode == 0 and spec["name"] == "e-p1-v27-ringprobe3" and spec["sha256"] in r.stdout and r.stdout.startswith("ops: 195 (stage 0) - 0 + 2 new = 197; ")


def test_simulator_script_v3(tmp_path):
    script = scenarios.build(v3=True)
    assert scenarios.run(tmp_path, v3=True) is None
    assert len(script.screens) >= 30 and len(script.ops) > 400 and all(len(sc) == 15 for sc in script.screens)
    assert "#define SROWS 15" in scenarios.header(script) and "#define SROWS 12" in scenarios.header(scenarios.build())


def test_the_simulator_ran_the_bytes_that_ship_v3(built, tmp_path):
    script = scenarios.build(v3=True)
    (tmp_path / "script.h").write_text(scenarios.header(script))
    subprocess.run([str(HOME / "test/run.sh"), str(tmp_path)], capture_output=True, check=True, env={"PATH": "/usr/bin:/bin", "VARIANT": "3"})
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
    """break one expectation (5 commands instead of 1): scenarios.run names the op"""
    real = scenarios.build
    try:
        def broken(v2=False, v3=False, v5=False):
            s = real(v2, v3)
            i = next(k for k, lab in enumerate(s.labels) if lab.startswith("A S-AF entered: 1 lens"))
            s.ops[i] = (s.ops[i][0], s.ops[i][1], 5)
            return s
        scenarios.build = broken
        got = scenarios.run(tmp_path, v3=True)
    finally:
        scenarios.build = real
    assert got is not None and got[0] > 128 and got[1].startswith("A S-AF entered: 1 lens")


def test_the_value_table_and_every_changed_region_are_in_the_readme(built):
    sec = README[README.index("## 9."):]
    for op in [o for o, p in zip(built["spec"]["ops"], V2["ops"]) if o != p]:
        assert op["expect"][:16] in sec and hex(BASE + off(op)).upper().replace("X", "x") in sec.replace("0X", "0x"), op["note"]
    assert built["sha"] in sec
    for row in ("| A | `get(0x8481) + 2`", "| S | `0x80`", "| M | `0xFF`", "| P |"):
        assert row in sec
