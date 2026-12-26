import json
import os
import subprocess
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ring as br

sys.path.insert(0, str(br.HOME / "test"))
import scenarios
import scenarios6
import scenarios27


def test_passive_comparison(tmp_path):
    script = scenarios27.build(tmp_path, full=True)
    (tmp_path / "script.h").write_text(scenarios.header(script))
    subprocess.run([br.HOME / "test/run.sh", tmp_path], env=dict(os.environ, VARIANT="27"), check=True)
    pinned = json.loads((br.ROOT / "builds/e-p1-v27-ringprobe27.json").read_text())
    assert pinned["name"] == "e-p1-v27-ringprobe27" and pinned["name"] in br.FAMILY
    assert len(pinned["sha256"]) == 64
    beta = json.loads((br.ROOT / br.BETA_SPEC).read_text())
    code = br.unpack((br.ROOT / "firmware" / beta["stock"]).read_bytes())[0][0].code
    ops = br.elf_ops.to_ops(br.link(tmp_path / "prod", "ringprobe27").read_bytes(), code)
    merged = br.beta_ops(beta, ops)
    br.check_places(merged, {})
    assert br.spec_text(beta, merged, pinned["sha256"], "ringprobe27") == pinned
    # Only the owner call's displacement changes in the released beta.
    (before, after), = [(a, b) for a, b in zip(beta["ops"], merged) if a != b]
    old, new = bytes.fromhex(before["new"]), bytes.fromhex(after["new"])
    assert new[:15] == old[:15] and new[19:] == old[19:]
    assert 0x6F33420E + int.from_bytes(new[15:19], "little") == 0x6F33D000
    assert merged[:-4] == [after if o == before else o for o in beta["ops"]]
    for bad in (ops[:-1], ops + [ops[0]]):
        with pytest.raises(AssertionError):
            br.beta_ops(beta, bad)
    for bad in ({"offset": "0x200"}, {"new": old[:14].hex() + "00" + old[15:].hex()}):
        with pytest.raises(AssertionError):
            br.beta_ops({"ops": [before | bad]}, ops)
    raw = tmp_path / "sim.bin"
    subprocess.run([br.ROOT / "build/toolchain/bin/mn10300-elf-objcopy", "-O", "binary",
                    "-j", ".ring", tmp_path / "test.elf", raw], check=True)
    shipped = bytes.fromhex(next(o["new"] for o in ops if br.kind(o) == ".ring"))
    sim = raw.read_bytes()
    assert len(sim) == len(shipped)
    # Only the two return jumps target fake stock calls.
    for end, target in ((len(sim) - 26, 0x6F1D8AF3), (len(sim), 0x6F1D8B7C)):
        assert shipped[end - 5] == 0xDC
        assert 0x6F33D000 + end - 5 + int.from_bytes(shipped[end - 4:end], "little", signed=True) == target
    assert sim[:-30] == shipped[:-30] and sim[-26:-4] == shipped[-26:-4]


def test_beta_base_and_pin(tmp_path, monkeypatch, capsys):
    pinned = br.ROOT / "builds/e-p1-v27-ringprobe27.json"
    out = tmp_path / "rebuilt.json"
    assert br.main(tmp_path, out, "ringprobe27") == json.loads(pinned.read_text())["sha256"]
    assert capsys.readouterr().out.startswith("ops: 577 (2.7 beta 1) + 4 new = 581; ")
    assert out.read_bytes() == pinned.read_bytes()
    monkeypatch.setattr(br, "BETA_SHA", "0" * 64)
    with pytest.raises(AssertionError):
        br.main(tmp_path, out, "ringprobe27")


def test_dispatch_and_lcd(tmp_path):
    (tmp_path / "script.h").write_text(scenarios.header(scenarios6.build()))
    subprocess.run([br.HOME / "test/run.sh", tmp_path], env=dict(os.environ, VARIANT="6"), check=True)
    objcopy = br.ROOT / "build/toolchain/bin/mn10300-elf-objcopy"
    pinned = json.loads((br.ROOT / "builds/e-p1-v27-ringprobe6.json").read_text())
    # Fake stock calls have different destinations. Compare through the two
    # observer functions and all constants, up to the final 50-byte shim.
    raw = tmp_path / "sim.bin"
    subprocess.run([objcopy, "-O", "binary", "-j", ".ring", tmp_path / "test.elf", raw], check=True)
    shipped = bytes.fromhex(next(o["new"] for o in pinned["ops"] if br.kind(o) == ".ring"))
    sim = raw.read_bytes()
    assert len(sim) == len(shipped) == 1740
    for start, end in ((0, 1710), (1714, 1736)):
        assert sim[start:end] == shipped[start:end]
    for end, target in ((1714, 0x6F1D8AF3), (1740, 0x6F1D8B7C)):
        assert shipped[end - 5] == 0xDC
        assert 0x6F33D000 + end - 5 + int.from_bytes(shipped[end - 4:end], "little", signed=True) == target


def test_observer_sites(tmp_path):
    from oe import unpack
    spec = json.loads((br.ROOT / br.S0_SPEC).read_text())
    code = unpack((br.ROOT / "firmware" / spec["stock"]).read_bytes())[0][0].code
    ops = br.elf_ops.to_ops(br.link(tmp_path, "ringprobe6").read_bytes(), code)
    pinned = json.loads((br.ROOT / "builds/e-p1-v27-ringprobe6.json").read_text())
    assert br.merge_ops(spec, ops, extra=br.VARIANTS["ringprobe6"]["extra"]) == pinned["ops"]
    assert br.spec_text(spec, pinned["ops"], pinned["sha256"], "ringprobe6") == pinned
    assert pinned["name"] in br.FAMILY
    check_sites(ops)


def check_sites(ops):
    br.check_places(ops, {})
    assert {br.kind(o) for o in ops} == {".text", ".startup", ".data", ".lvhook", ".ring", ".ringdata", ".infohook", ".pollhook"}
    for o in ops:
        if br.kind(o) in (".infohook", ".pollhook"):
            for field, value in (("expect", "00" * (len(o["expect"]) // 2)), ("offset", "0x200"), ("new", o["new"] + "00")):
                with pytest.raises(AssertionError):
                    br.check_places([op if op is not o else o | {field: value} for op in ops], {})
