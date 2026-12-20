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


@pytest.mark.parametrize("variant", ["7", "8"])
def test_capability(tmp_path, variant):
    scenarios7.stock(tmp_path)
    script = (scenarios7 if variant == "7" else scenarios8).build()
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
    for section in (".ring", ".caphook", ".ringdata"):
        raw = tmp_path / "section.bin"
        subprocess.run([br.ROOT / "build/toolchain/bin/mn10300-elf-objcopy", "-O", "binary",
                        "-j", section, tmp_path / "test.elf", raw], check=True)
        assert raw.read_bytes() == bytes.fromhex(next(o["new"] for o in pinned["ops"] if br.kind(o) == section))


@pytest.mark.parametrize("variant", ["ringprobe7", "ringprobe8"])
def test_pinned_sites(tmp_path, variant):
    scenarios7.stock(tmp_path)
    s0 = json.loads((br.ROOT / br.S0_SPEC).read_text())
    pinned = json.loads((br.ROOT / f"builds/e-p1-v27-{variant}.json").read_text())
    ops = br.elf_ops.to_ops(br.link(tmp_path, variant).read_bytes(), (tmp_path / "b0.bin").read_bytes())
    assert br.merge_ops(s0, ops, extra=br.VARIANTS[variant]["extra"]) == pinned["ops"]
    assert br.spec_text(s0, pinned["ops"], pinned["sha256"], variant) == pinned
    assert pinned["name"] in br.FAMILY
    hook = next(o for o in ops if br.kind(o) == ".caphook")
    assert br.span(hook) == (0x6F1D8985, 0x6F1D898C)
    assert hook["expect"] == "8001f0732cc200"
    br.check_places(ops, {})
    for field, value in (("expect", "00" * 7), ("offset", "0x200"), ("new", hook["new"] + "00")):
        with pytest.raises(AssertionError):
            br.check_places([o if o is not hook else hook | {field: value} for o in ops], {})
