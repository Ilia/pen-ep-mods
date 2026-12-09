"""Checks for e-p1-v27-ringprobe5 (issue #117, clutch / transient ring bits, README section 14): the builder's fourth variant, src/ring5.c in the simulator
(test/scenarios.py build(v5=True)), its spec against ringprobe3's, its places in the #117 claim, and that no ring command can be sent. Expected values are written
out by hand, not read back from the build.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_build_ring5.py -q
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
SPEC = ROOT / "builds/e-p1-v27-ringprobe5.json"
V3 = json.loads((ROOT / "builds/e-p1-v27-ringprobe3.json").read_text())
V25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
BASE = 0x6F191420
RING_OFF, TEXT_OFF = 0x1ABBE0, 0x1A2DE0
STATE_OFF = RING_OFF + 0x900                                       # the code run is 0x900 long: the state at +0x900
README = (HOME / "README.md").read_text()
STOCK = (ROOT / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes()
CODE = unpack(STOCK)[0][0].code


def off(op): return int(op["offset"], 16)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("ring5") / "a" / "b"
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        sha = B.main(d, d.parent / "spec.json", "ringprobe5")
    return {"dir": d, "sha": sha, "stdout": out.getvalue(), "spec": json.loads((d.parent / "spec.json").read_text()), "text": (d.parent / "spec.json").read_text()}


def test_build_is_the_committed_pinned_spec(built):
    s = built["spec"]
    assert SPEC.read_text() == built["text"] and built["text"].endswith("}\n")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"]
    assert s["name"] == "e-p1-v27-ringprobe5" and s["sha256"] == built["sha"] and built["sha"] in s["description"]
    assert s["stock"] == "OLY_E_068_1402_0000_0000.BIN"
    assert s["stock_sha256"] == "5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654"
    for word in ("BODY 2.6", "NO ring-on", "sticky-OR", "rec+5", "XOR mask"):
        assert word in s["description"]
    assert len(s["ops"]) == len(V3["ops"]) and len(built["sha"]) == 64
    assert built["stdout"].startswith("ops: 195 (stage 0) - 0 + 2 new = 197; ") and built["stdout"].endswith(f"sha256 {built['sha']}\n")


def test_the_pinned_spec_makes_the_pinned_file():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/make.py"), str(SPEC)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0 and "(pinned)" in r.stdout, r.stdout + r.stderr


def test_ops_are_ringprobe3s_but_the_text_the_ring_code_and_the_state(built):
    ops = built["spec"]["ops"]
    assert [off(o) for o in ops] == [off(o) for o in V3["ops"][:-1]] + [STATE_OFF]          # the state sits behind the 0x900 code run
    assert [off(o) for o, p in zip(ops, V3["ops"]) if o != p] == [TEXT_OFF, RING_OFF, STATE_OFF]      # the text: the calls into the ring code moved
    ring = next(o for o in ops if off(o) == RING_OFF)
    assert 0 < len(ring["new"]) // 2 <= 0x900 and len(ring["new"]) < len(next(o for o in V3["ops"] if off(o) == RING_OFF)["new"])      # less code than ringprobe3: no ring-on


def test_sections_and_the_places_they_take(built):
    out = subprocess.run([str(TOOLS / "mn10300-elf-size"), "-A", str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    size = {l.split()[0]: (int(l.split()[1]), int(l.split()[2])) for l in out.splitlines() if l.startswith(".")}
    ring = next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)
    state = next(o for o in built["spec"]["ops"] if off(o) == STATE_OFF)
    assert size[".ring"] == (len(ring["new"]) // 2, 0x6F33D000) and 0 < size[".ring"][0] <= 0x900
    assert size[".ringdata"] == (72, 0xAF33D900) and size[".shadow"] == (scenarios.ROWS5 * 26, 0xAF33D980) and size[".data"] == (2, 0xAF339E00)
    assert state["new"] == "00" * 72 and state["expect"] == "ff" * 72 and ring["expect"] == "ff" * size[".ring"][0]
    assert STATE_OFF + 0x80 + 0x1A0 <= RING_OFF + 0xC00 and 0xAF33D980 + scenarios.ROWS5 * 26 == scenarios.SHADOW_END5        # in the claim, no overlap


def test_no_ring_command_can_be_sent(built):
    """the ring-on / ring-off sender (stock 0x6F23D886) is not linked, called or referenced: not as a symbol, not as a call, not as a word"""
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    assert "_ring_cmd" not in sym and "FW_LENS_CMD" not in sym and "_ring_send" not in sym
    for op in built["spec"]["ops"]:
        if off(op) in (RING_OFF, TEXT_OFF):
            raw = bytes.fromhex(op["new"])
            base = 0x6F33D000 if off(op) == RING_OFF else 0x6F334200
            assert (0x6F23D886).to_bytes(4, "little") not in raw
            for i, b in enumerate(raw):                     # a `call rel32` (0xDD) to the stock sender
                if b == 0xDD and i + 5 <= len(raw):
                    assert base + i + struct.unpack_from("<i", raw, i + 1)[0] != 0x6F23D886


def test_new_bytes_are_ff_in_stock_and_v25_and_only_the_family_writes_there(built):
    v25c = unpack(__import__("make").apply(STOCK, V25["ops"])[0])[0][0].code
    for op in built["spec"]["ops"][-2:]:
        lo = off(op)
        assert set(CODE[lo:lo + len(op["new"]) // 2]) == {0xFF} and set(v25c[lo:lo + len(op["new"]) // 2]) == {0xFF}
    writers = set()
    for p in sorted((ROOT / "builds").glob("e-p1-*.json")):
        if p.stem == "e-p1-v27-ringprobe5":
            continue
        for o in json.loads(p.read_text())["ops"]:
            n = len(o["new"]) // 2 if "new" in o else sum(len(x["hex"]) // 2 if "hex" in x else x["length"] for x in o["parts"])
            if o["block"] == 0 and off(o) < RING_OFF + 0xC00 and off(o) + n > RING_OFF:
                writers.add(p.stem)
    assert writers == {"e-p1-v27-ringprobe", "e-p1-v27-probe1", "e-p1-v27-ringprobe2", "e-p1-v27-ringprobe3"} == B.FAMILY - {"e-p1-v27-ringprobe5"}


def test_variant_table_and_cli(tmp_path):
    v = B.VARIANTS["ringprobe5"]
    assert (v["name"], v["pin"], v["asm"], v["ring"], v["ld"], v["s0c"]) == ("e-p1-v27-ringprobe5", True, (), "ring5.c", "ring5.ld", HOME / "src/s0mf.c")
    s = B.spec_text(json.loads((ROOT / "builds/e-p1-v26-s0.json").read_text()), [], "ab" * 32, "ringprobe5")
    assert list(s) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"] and s["sha256"] == "ab" * 32 and ("ab" * 32) in s["description"]
    out = tmp_path / "o.json"
    r = subprocess.run([sys.executable, "-I", str(HOME / "build_ring.py"), str(tmp_path / "w"), str(out), "ringprobe5"], capture_output=True, text=True)
    spec = json.loads(out.read_text())
    assert r.returncode == 0 and spec["name"] == "e-p1-v27-ringprobe5" and spec["sha256"] in r.stdout and r.stdout.startswith("ops: 195 (stage 0) - 0 + 2 new = 197; ")


def test_simulator_script_v5(tmp_path):
    script = scenarios.build(v5=True)
    assert scenarios.run(tmp_path, v5=True) is None
    assert len(script.screens) >= 30 and len(script.ops) > 350 and all(len(sc) == scenarios.ROWS5 for sc in script.screens)
    assert f"#define SROWS {scenarios.ROWS5}" in scenarios.header(script) and "#define SROWS 12" in scenarios.header(scenarios.build())


def test_the_simulator_ran_the_bytes_that_ship_v5(built, tmp_path):
    script = scenarios.build(v5=True)
    (tmp_path / "script.h").write_text(scenarios.header(script))
    subprocess.run([str(HOME / "test/run.sh"), str(tmp_path)], capture_output=True, check=True, env={"PATH": "/usr/bin:/bin", "VARIANT": "5"})
    for sec, want in ((".ring", built["spec"]["ops"][-2]["new"]), (".ringdata", built["spec"]["ops"][-1]["new"])):
        subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", "-j", sec, str(tmp_path / "test.elf"), str(tmp_path / "s.bin")], check=True)
        assert (tmp_path / "s.bin").read_bytes().hex() == want, sec


def test_a_failing_script_is_reported_by_op(tmp_path):
    """break one expectation (a command count of 5 instead of 0): scenarios.run names the op"""
    real = scenarios.build
    try:
        def broken(v2=False, v3=False, v5=False):
            s = real(v2, v3, v5)
            i = next(k for k, lab in enumerate(s.labels) if lab.startswith("no lens command in a settled S-AF"))
            s.ops[i] = (s.ops[i][0], s.ops[i][1], 5)
            return s
        scenarios.build = broken
        got = scenarios.run(tmp_path, v5=True)
    finally:
        scenarios.build = real
    assert got is not None and got[0] > 128 and got[1].startswith("no lens command in a settled S-AF")
