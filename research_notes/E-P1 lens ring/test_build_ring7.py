import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ring as br

sys.path.insert(0, str(br.HOME / "test"))
import scenarios
import scenarios7
import scenarios8
import scenarios9
import scenarios10
import scenarios11
import scenarios12
import scenarios13


@pytest.mark.parametrize("variant", ["7", "8", "9", "10", "11", "12", "13"])
def test_capability(tmp_path, variant):
    scenarios7.stock(tmp_path)
    script = {"7": scenarios7, "8": scenarios8, "9": scenarios9, "10": scenarios10, "11": scenarios11,
              "12": scenarios12, "13": scenarios13}[variant].build()
    (tmp_path / "script.h").write_text(scenarios.header(script))
    env = dict(os.environ, VARIANT=variant)
    cmd = [br.HOME / "test/run.sh", tmp_path]
    rc = subprocess.run(cmd, env=env).returncode
    if rc >= 100:
        high = subprocess.run(cmd, env=env | {"REPORT": "1"}).returncode
        n = (high - 100) * 128 + rc - 100
        pytest.fail(f"op {n}: {script.labels[n]}")
    assert rc == 0
    pinned = json.loads((br.ROOT / f"builds/e-p1-v27-ringprobe{variant}.json").read_text())
    for section in ((".text",) if variant in ("10", "12", "13") else ()) + (".ring", ".ringdata", *br.VARIANTS["ringprobe" + variant]["extra"]):
        raw = tmp_path / "section.bin"
        subprocess.run([br.ROOT / "build/toolchain/bin/mn10300-elf-objcopy", "-O", "binary",
                        "-j", section, tmp_path / "test.elf", raw], check=True)
        # The stage-0 prefix calls simulated display functions at different addresses.
        skip = 829 if section == ".text" else 0
        expected = bytes.fromhex(next(o["new"] for o in pinned["ops"] if br.kind(o) == section))
        assert len(expected) > skip and raw.read_bytes()[skip:] == expected[skip:]


@pytest.mark.parametrize("variant", ["ringprobe7", "ringprobe8", "ringprobe9", "ringprobe10", "ringprobe11", "ringprobe12", "ringprobe13"])
def test_pinned_sites(tmp_path, variant):
    scenarios7.stock(tmp_path)
    s0 = json.loads((br.ROOT / br.S0_SPEC).read_text())
    pinned = json.loads((br.ROOT / f"builds/e-p1-v27-{variant}.json").read_text())
    ops = br.elf_ops.to_ops(br.link(tmp_path, variant).read_bytes(), (tmp_path / "b0.bin").read_bytes())
    assert br.merge_ops(s0, ops, extra=br.VARIANTS[variant]["extra"]) == pinned["ops"]
    assert br.spec_text(s0, pinned["ops"], pinned["sha256"], variant) == pinned
    assert pinned["name"] in br.FAMILY
    if variant == "ringprobe11":
        assert br.VARIANTS[variant]["asm"] == ("capability",)
        assert not any(br.kind(o) == ".timerhook" for o in ops)
    hook = next(o for o in ops if br.kind(o) == ".caphook")
    assert br.span(hook) == (0x6F1D8985, 0x6F1D898C)
    assert hook["expect"] == "8001f0732cc200"
    if variant in ("ringprobe9", "ringprobe10", "ringprobe12", "ringprobe13"):
        hook = next(o for o in ops if br.kind(o) == ".timerhook")
        assert br.span(hook) == (0x6F1D895F, 0x6F1D8964)
        assert hook["expect"] == "2cc100ca1c"
    br.check_places(ops, {})
    for field, value in (("expect", "00" * 7), ("offset", "0x200"), ("new", hook["new"] + "00")):
        with pytest.raises(AssertionError):
            br.check_places([o if o is not hook else hook | {field: value} for o in ops], {})
