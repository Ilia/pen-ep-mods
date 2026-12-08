"""Checks for build_ring.py (e-p1-v27-ringprobe), src/ring.c in the simulator, and the README's patch table. Expected values are
written out by hand from the stock bytes and the spec, not read back from the build.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_build_ring.py -q
"""
import copy, json, struct, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ring as B
HOME = B.HOME                                  # the real folder (mutmut runs the tests from a copy)
sys.path.insert(0, str(HOME / "test"))
import scenarios

ROOT = B.ROOT
TOOLS = ROOT / "build/toolchain/bin"
SPEC = ROOT / "builds/e-p1-v27-ringprobe.json"
S0 = json.loads((ROOT / "builds/e-p1-v26-s0.json").read_text())
V25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
BASE = 0x6F191420
RING_OFF, STATE_OFF, TEXT_OFF, STARTUP_OFF, HOOK_OFF, DATA_OFF = 0x1ABBE0, 0x1AC3A0, 0x1A2DE0, 0x205E0, 0x39E72E, 0x1A89E0
README = (HOME / "README.md").read_text()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("ring") / "a" / "b"            # a scratch dir that does not exist yet
    seen, real = {}, B.check_places
    B.check_places = lambda ops, others: (seen.update(others), real(ops, others))
    try:
        sha = B.main(d, d.parent / "spec.json")
    finally:
        B.check_places = real
    return {"dir": d, "sha": sha, "spec": json.loads((d.parent / "spec.json").read_text()), "text": (d.parent / "spec.json").read_text(), "others": seen}


def off(op): return int(op["offset"], 16)


def test_build_is_the_committed_spec(built):
    """first test on the fixture: whatever main() writes must be the committed spec, from the right inputs"""
    names = sorted(p.name for p in (ROOT / "builds").glob("*.json") if p.name != "e-p1-v27-ringprobe.json")
    assert sorted(built["others"]) == names and "e-p1-v26-s0.json" in names and "e-p1-v25.json" in names and len(names) > 50
    assert SPEC.read_text() == built["text"] and built["text"].endswith("}\n") and '\n "name": "e-p1-v27-ringprobe"' in built["text"]
    assert built["spec"]["name"] == "e-p1-v27-ringprobe" and "sha256" not in built["spec"]      # not pinned: no camera pass yet
    assert built["spec"]["stock"] == "OLY_E_068_1402_0000_0000.BIN"
    assert built["spec"]["stock_sha256"] == "5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654"
    assert built["sha"] in built["spec"]["description"] and "BODY 2.6" in built["spec"]["description"]
    assert built["spec"]["description"].startswith("E-P1 1.4, 2.7 stage P of issue #117: the lens-ring probe")
    assert sorted(built["spec"]) == ["description", "name", "ops", "stock", "stock_sha256"] and len(built["spec"]["ops"]) == 197
    assert len(built["sha"]) == 64 and set(built["sha"]) <= set("0123456789abcdef")
    assert {p.name for p in built["dir"].iterdir()} >= {"ring.elf", "ring.map", "ring.su", "s0.su", "ring.o", "s0.o", "fw.o", "entry.o"}


def test_link_is_repeatable_and_makes_its_dir(built, tmp_path):
    elf = B.link(tmp_path / "x" / "y")                                      # nested, new
    assert elf.read_bytes() == (built["dir"] / "ring.elf").read_bytes()
    assert B.link(tmp_path / "x" / "y").read_bytes() == elf.read_bytes()    # an existing dir is fine


def test_check_unreferenced():
    clean = bytes(64)
    B.check_unreferenced(clean)
    B.check_unreferenced(clean[:10] + (0x6F33CFFF).to_bytes(4, "little") + clean[14:])        # just below the claim
    B.check_unreferenced(clean[:10] + (0x6F33DC00).to_bytes(4, "little") + clean[14:])        # just above
    for w in (0x6F33D000, 0xAF33D400, 0x6F33DBFF):                                              # either alias, both ends
        with pytest.raises(AssertionError, match="^v25 references the #117 claim$"):
            B.check_unreferenced(clean[:10] + w.to_bytes(4, "little") + clean[14:])
    code = bytearray(64)
    code[8:13] = bytes([0xDD]) + (0x6F33D100 - (0x6F191420 + 8)).to_bytes(4, "little", signed=True)       # call rel32 into the claim
    with pytest.raises(AssertionError, match="references"):
        B.check_unreferenced(bytes(code))


def test_ops_are_stage_0_with_its_text_and_startup_replaced_and_two_added(built):
    ops, s0 = built["spec"]["ops"], S0["ops"]
    assert len(ops) == len(s0) + 2 == 197
    changed = [i for i, (a, b) in enumerate(zip(ops, s0)) if a != b]
    assert [off(s0[i]) for i in changed] == [STARTUP_OFF, TEXT_OFF]            # replaced in place, nothing else of stage 0 moved
    assert [off(o) for o in ops[len(s0):]] == [RING_OFF, STATE_OFF]
    kept = {0x1DC646, DATA_OFF, HOOK_OFF}                                   # digit, data and hook ops: stage 0's, byte for byte
    assert {off(o) for o in ops if o["block"] == 0} >= kept
    assert [o for o in ops if off(o) in kept and o["block"] == 0] == [o for o in s0 if off(o) in kept and o["block"] == 0]


def test_firmware_digit_ops_and_startup_stub(built):
    ops = {off(o): o for o in built["spec"]["ops"] if o["block"] == 0}
    d = ops[0x1DC646]                                                      # movbu (36,sp),d0 -> mov 0x32,d0: the major digit '2'
    assert (d["expect"], d["new"]) == ("f8b824", "2c3200")
    s = ops[STARTUP_OFF]
    assert s["expect"] == "ff" * 23 and len(s["new"]) == 46
    new = bytes.fromhex(s["new"])
    assert new[0] == 0xDD and new[5:7] == b"\0\0"                          # call _s0_canary,[],0
    assert new[7:13] == bytes.fromhex("fc8273da36af")                      # movbu d0,(0xAF36DA73): the minor digit from the canary
    assert new[13:] == bytes.fromhex("dd21ed36000004df0004")               # call 0x6F20... update check,[],4 ; ret [],4
    h = ops[HOOK_OFF]
    assert (h["expect"], h["new"]) == ("3e5298fccc61d8d70a", "dcb246e0ffcbcbcbcb")      # jmp s0_lv at 0x6F334200, 4 nops


def test_startup_call_reaches_the_canary(built):
    nm = subprocess.run([str(TOOLS / "mn10300-elf-nm"), str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    new = bytes.fromhex(next(o for o in built["spec"]["ops"] if off(o) == STARTUP_OFF)["new"])
    assert 0x6F1B1A00 + struct.unpack_from("<i", new, 1)[0] == sym["_s0_canary"]
    assert sym["s0_lv"] == 0x6F334200 and sym["_ring_sample"] >= 0x6F33D000 and sym["_ring_draw"] < 0x6F33D7C0


def test_section_sizes(built):
    out = subprocess.run([str(TOOLS / "mn10300-elf-size"), "-A", str(built["dir"] / "ring.elf")], capture_output=True, text=True, check=True).stdout
    size = {l.split()[0]: (int(l.split()[1]), int(l.split()[2])) for l in out.splitlines() if l.startswith(".")}
    assert size[".shadow"] == (312, 0xAF33D800) and size[".ringdata"] == (28, 0xAF33D7C0) and size[".data"] == (2, 0xAF339E00)   # 12 x 26 B cells; struct st
    assert size[".ring"][1] == 0x6F33D000 and size[".ring"][0] == len(next(o for o in built["spec"]["ops"] if off(o) == RING_OFF)["new"]) // 2


def test_new_bytes_are_in_the_claim_and_stock_is_0xff(built):
    ring, state = built["spec"]["ops"][-2:]
    assert 0 < len(ring["new"]) // 2 <= 0x7C0 and ring["expect"] == "ff" * (len(ring["new"]) // 2)
    assert state["new"] == "00" * 28 and state["expect"] == "ff" * 28       # zero state is explicit: nothing zeroes .bss
    text = built["spec"]["ops"][next(i for i, o in enumerate(S0["ops"]) if off(o) == TEXT_OFF)]
    assert text["expect"] == "ff" * (len(text["new"]) // 2) and len(text["new"]) // 2 < 0x6F33A000 - 0x6F334200


def test_simulator_script(tmp_path):
    script = scenarios.build()
    (tmp_path / "script.h").write_text(scenarios.header(script))
    r = subprocess.run([str(HOME / "test/run.sh"), str(tmp_path)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    code = r.returncode
    assert code == 0, f"op {code - 100}: {script.labels[code - 100] if 100 <= code < 100 + len(script.labels) else r.stdout + r.stderr}"
    assert len(script.screens) >= 20 and len(script.ops) < 150               # exit code = 100 + op index must fit


def test_the_simulator_ran_the_bytes_that_ship(built, tmp_path):
    script = scenarios.build()
    (tmp_path / "script.h").write_text(scenarios.header(script))
    subprocess.run([str(HOME / "test/run.sh"), str(tmp_path)], capture_output=True, check=True, env={"PATH": "/usr/bin:/bin"})
    for sec, op in ((".ring", built["spec"]["ops"][-2]), (".ringdata", built["spec"]["ops"][-1])):
        subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", "-j", sec, str(tmp_path / "test.elf"), str(tmp_path / "s.bin")], check=True)
        assert (tmp_path / "s.bin").read_bytes().hex() == op["new"], sec


def test_every_changed_region_is_in_the_readme_table(built):
    for op in [built["spec"]["ops"][i] for i, (a, b) in enumerate(zip(built["spec"]["ops"], S0["ops"])) if a != b] + built["spec"]["ops"][-2:]:
        assert op["expect"][:16] in README and hex(BASE + off(op)).upper().replace("X", "x") in README.replace("0X", "0x"), op["note"]


# ---- the builder's own refusals (so a changed check cannot go unnoticed) ----

def test_sh_runs_and_raises(tmp_path):
    B.sh("touch", tmp_path / "made")
    assert (tmp_path / "made").exists()
    with pytest.raises(subprocess.CalledProcessError):
        B.sh("false")


def test_startup_shifted():
    old = "dd" + "8a281800" + "000000" + "ff"
    assert B.startup_shifted("dd" + "9a281800" + "000000" + "ff", old, 16)
    assert not B.startup_shifted("dd" + "9a281800" + "000000" + "ff", old, 15)         # wrong distance
    assert not B.startup_shifted("dd" + "9a281800" + "000001" + "ff", old, 16)         # tail differs
    assert not B.startup_shifted("dc" + "9a281800" + "000000" + "ff", "dc" + "8a281800" + "000000" + "ff", 16)   # not a call
    assert B.startup_shifted("dd" + "7a281800" + "000000" + "ff", old, -16)            # signed displacement
    assert B.startup_shifted("dd" + "08000000" + "000000" + "ff", "dd" + "f8ffffff" + "000000" + "ff", 16)   # -8 -> +8, across zero


def sections(built):
    """what elf_ops gives for the build, rebuilt from the spec: .startup .lvhook .text .data .ring .ringdata (in that order)"""
    ops = {off(o): o for o in built["spec"]["ops"] if o["block"] == 0}
    return [dict(ops[k]) for k in (STARTUP_OFF, HOOK_OFF, TEXT_OFF, DATA_OFF, RING_OFF, STATE_OFF)]


def tweak(field, value):
    """a different value for an op field: offset + 1, or hex with its last digit changed"""
    return hex(int(value, 16) + 1) if field == "offset" else value[:-1] + ("1" if value[-1] == "0" else "0")


def test_merge_ops_refuses_what_it_should(built):
    good = sections(built)
    assert B.merge_ops(S0, good) == built["spec"]["ops"]
    for i, field in ((0, "offset"), (0, "expect"), (1, "new"), (1, "expect"), (1, "offset"), (2, "offset"), (3, "new"), (3, "expect"), (3, "offset")):
        bad = copy.deepcopy(good)
        bad[i][field] = tweak(field, bad[i][field])
        with pytest.raises(AssertionError, match="^stage 0's text moved$" if i == 2 else r"^(\.\w+ differs from stage 0's|the start-up stub is not at stage 0's place)$"):
            B.merge_ops(S0, bad)
    bad = copy.deepcopy(good)
    bad[0]["new"] = bad[0]["new"][:-1] + "1"                                # start-up tail differs
    with pytest.raises(AssertionError, match="^the start-up stub differs from stage 0's$"):
        B.merge_ops(S0, bad)
    bad = copy.deepcopy(good)
    bad[0]["new"] = bad[0]["new"][:2] + "ffffff7f" + bad[0]["new"][10:]     # start-up call moved by another distance
    with pytest.raises(AssertionError, match="^the start-up stub differs from stage 0's$"):
        B.merge_ops(S0, bad)
    with pytest.raises(AssertionError, match="unexpected"):
        B.merge_ops(S0, good[:5])                                           # a section missing
    with pytest.raises(AssertionError, match="unexpected"):
        B.merge_ops(S0, good + [dict(good[0], note=".extra at x")])         # a section more
    broken = {**S0, "ops": [o for o in S0["ops"] if off(o) != DATA_OFF or o["block"] != 0]}
    with pytest.raises(AssertionError, match="^stage 0's ops changed shape$"):
        B.merge_ops(broken, good)
    extra = {**S0, "ops": S0["ops"] + [{"block": 0, "offset": "0x1", "expect": "ff", "new": "00", "note": ".other thing"}]}
    n = len(S0["ops"])
    assert B.merge_ops(extra, good) == built["spec"]["ops"][:n] + [extra["ops"][-1]] + built["spec"]["ops"][n:]   # a dotted note alone does not make an op stage 0's C


def test_check_places(built):
    ops = built["spec"]["ops"]
    B.check_places(ops, {})
    B.check_places(ops, {"x": [{"block": 1, "offset": "0x1ABBE0", "new": "00"}, {"block": 0, "offset": "0x1ABBDF", "new": "00"}]})   # block 1, or just below
    for other in ({"block": 0, "offset": "0x1ABBDF", "new": "0000"}, {"block": 0, "offset": hex(0x1ABBE0 + 0xBFF), "new": "0000"}):
        with pytest.raises(AssertionError, match="claim"):
            B.check_places(ops, {"x": [other]})
    B.check_places(ops, {"x": [{"block": 0, "offset": hex(0x1ABBE0 + 0xC00), "new": "00"}]})                                       # just above
    fits = copy.deepcopy(ops)
    fits[-2]["new"], fits[-2]["expect"], fits[-2]["offset"] = "00" * 4, "ff" * 4, hex(0x1ABBE0 + 0xC00 - 4)                       # ends exactly at the claim end
    B.check_places(fits, {})
    moved = copy.deepcopy(ops)
    moved[-2]["offset"] = hex(0x1ABBE0 + 0xC00 - 1)                                                                               # last byte over
    with pytest.raises(AssertionError, match="claim"):
        B.check_places(moved, {})
    moved = copy.deepcopy(ops); moved[-2]["offset"] = hex(0x1ABBE0 - 1)
    with pytest.raises(AssertionError, match="claim"):
        B.check_places(moved, {})
    stale = copy.deepcopy(ops); stale[-1]["expect"] = "ff" * 27 + "fe"
    with pytest.raises(AssertionError, match="0xFF"):
        B.check_places(stale, {})
    big = copy.deepcopy(ops)
    t = next(o for o in big if off(o) == TEXT_OFF)
    t["new"] = t["expect"] = "ff" * (0x6F33A000 - 0x6F334200 + 1)
    with pytest.raises(AssertionError, match="^stage 0's text outgrew its run$"):
        B.check_places(big, {})
    t["new"] = t["expect"] = "ff" * (0x6F33A000 - 0x6F334200)
    B.check_places(big, {})                                                  # exactly the run is fine
    t["offset"] = hex(TEXT_OFF - 1)                                          # starts one byte below the run, ends inside it
    with pytest.raises(AssertionError, match="^stage 0's text outgrew its run$"):
        B.check_places(big, {})


def test_check_digit(built):
    ops = built["spec"]["ops"]
    B.check_digit(ops, S0)
    other = [dict(o, new="2c3300") if off(o) == 0x1DC646 and o["block"] == 0 else o for o in ops]
    with pytest.raises(AssertionError, match="^the FIRMWARE digit op is not stage 0's$"):
        B.check_digit(other, S0)
    with pytest.raises(StopIteration):
        B.check_digit([o for o in ops if off(o) != 0x1DC646], S0)


def test_span_and_overlap():
    assert B.span({"block": 0, "offset": "0x10", "new": "aabb"}) == (BASE + 0x10, BASE + 0x12)
    assert B.span({"block": 0, "offset": "0x10", "parts": [{"hex": "aa"}, {"copy": "0x0", "length": 3}]}) == (BASE + 0x10, BASE + 0x14)
    assert B.overlaps((0, 4), (3, 5)) and B.overlaps((3, 5), (0, 4)) and B.overlaps((0, 9), (2, 3))
    assert not B.overlaps((0, 4), (4, 6)) and not B.overlaps((4, 6), (0, 4))
    assert B.kind({"note": ".ring at 0x6f33d000 (1 B)"}) == ".ring"
