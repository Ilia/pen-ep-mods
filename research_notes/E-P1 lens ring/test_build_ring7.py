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
import scenarios14
import scenarios15
import scenarios16
import scenarios17
import scenarios18
import scenarios19
import scenarios20
import scenarios21
import scenarios22
import scenarios23
import scenarios24
import scenarios25


@pytest.mark.parametrize("variant", [*map(str, range(7, 26)), "17-faults", "18-faults", "19-faults",
                                    "20-faults", "21-faults", "22-faults", "19-timing", "20-timing",
                                    "21-timing", "22-timing", "22-restart", "23-live", "23-timing",
                                    "23-restart", "23-faults", "24-capture", "24-live", "24-restart",
                                    "24-timing", "24-faults"])
def test_capability(tmp_path, variant):
    scenarios7.stock(tmp_path)
    if variant.startswith("24"):
        variant, _, suite = variant.partition("-")
        script = {"": scenarios24.build, "live": scenarios24.live, "restart": scenarios24.restart,
                  "capture": lambda: scenarios23.build(scenarios24.Continuous),
                  "timing": lambda: scenarios20.timing(scenarios24.Continuous),
                  "faults": lambda: scenarios18.faults(scenarios24.Continuous)}[suite]()
    elif variant.endswith("-restart"):
        variant = variant.split("-")[0]
        script = scenarios22.restart(scenarios23.Release if variant == "23" else scenarios22.Manual)
    elif variant == "23-live":
        variant, script = "23", scenarios23.live()
    elif variant.endswith("-timing"):
        variant = variant.split("-")[0]
        script = scenarios20.timing({"19": scenarios19.Resume, "20": scenarios20.Renew,
                                     "21": scenarios21.Beyond, "22": scenarios22.Manual,
                                     "23": scenarios23.Release}[variant])
    elif variant.endswith("-faults"):
        variant = variant.split("-")[0]
        script = {"17": scenarios17, "18": scenarios18, "19": scenarios19,
                  "20": scenarios20, "21": scenarios21, "22": scenarios22, "23": scenarios23}[variant].faults()
    else:
        script = {"7": scenarios7, "8": scenarios8, "9": scenarios9, "10": scenarios10, "11": scenarios11,
                  "12": scenarios12, "13": scenarios13, "14": scenarios14, "15": scenarios15,
                  "16": scenarios16, "17": scenarios17, "18": scenarios18, "19": scenarios19,
                  "20": scenarios20, "21": scenarios21, "22": scenarios22, "23": scenarios23, "25": scenarios25}[variant].build()
    (tmp_path / "script.h").write_text(scenarios.header(script))
    env = dict(os.environ, VARIANT=variant)
    cmd = [br.HOME / "test/run.sh", tmp_path]
    rc = subprocess.run(cmd, env=env).returncode
    if rc >= 100:
        high = subprocess.run(cmd, env=env | {"REPORT": "1"}).returncode
        n = (high - 100) * 128 + rc - 100
        if len(script.ops) > 16384:
            n += (subprocess.run(cmd, env=env | {"REPORT": "2"}).returncode - 100) * 16384
        pytest.fail(f"op {n}: {script.labels[n]}")
    assert rc == 0
    pinned = json.loads((br.ROOT / f"builds/e-p1-v27-ringprobe{variant}.json").read_text())
    for section in ((".text",) if variant == "10" or 12 <= int(variant) <= 24 else ()) + (".ring", ".ringdata", *br.VARIANTS["ringprobe" + variant]["extra"]):
        raw = tmp_path / "section.bin"
        subprocess.run([br.ROOT / "build/toolchain/bin/mn10300-elf-objcopy", "-O", "binary",
                        "-j", section, tmp_path / "test.elf", raw], check=True)
        # The stage-0 prefix calls simulated display functions at different addresses.
        skip = 829 if section == ".text" else 0
        expected = bytes.fromhex(next(o["new"] for o in pinned["ops"] if br.kind(o) == section))
        assert len(expected) > skip and raw.read_bytes()[skip:] == expected[skip:]


def check_ui_sites(variant, ops, stock):
    if variant == "ringprobe14":
        ui = next(o for o in ops if br.kind(o) == ".avhook")
        assert br.span(ui) == (0x6F4B3BE4, 0x6F4B3BE8)
        assert ui["expect"] == "63003c6f"
        assert stock[0x3227BC:0x3227CC] == bytes.fromhex("600002040100000063003c6f00000000")
    if 15 <= int(variant.removeprefix("ringprobe")) <= 24:
        ui = next(o for o in ops if br.kind(o) == ".rxhook")
        assert br.span(ui) == (0x6F34AA96, 0x6F34AA9B)
        assert ui["expect"] == "cd3f008008" and ui["new"].startswith("dc")
        assert not any(br.kind(o) == ".avhook" for o in ops)
        assert stock[0x1B9674:0x1B9680] == bytes.fromhex("5834cd3f008008cd09060004")
        assert stock[0x22FD2C:0x22FD33] == bytes.fromhex("dd4098f8fff054")
        if variant != "ringprobe15":
            assert stock[0x228E0A:0x228E11] == bytes.fromhex("dd6207f9fff054")
            assert stock[0x228E99:0x228E9E] == bytes.fromhex("cda1000004")
            assert stock[0x320568:0x320578] == bytes.fromhex("60000204010000004f983c6f00000000")
            assert stock[0x320848:0x320858] == bytes.fromhex("400003020100000074633c6f00000000")
        with pytest.raises(AssertionError):
            br.check_places([o if o is not ui else ui | {"offset": "0x1b9677"} for o in ops], {})


@pytest.mark.parametrize("variant", [f"ringprobe{n}" for n in range(7, 26)])
def test_pinned_sites(tmp_path, variant):
    scenarios7.stock(tmp_path)
    stock = (tmp_path / "b0.bin").read_bytes()
    s0 = json.loads((br.ROOT / br.S0_SPEC).read_text())
    pinned = json.loads((br.ROOT / f"builds/e-p1-v27-{variant}.json").read_text())
    ops = br.elf_ops.to_ops(br.link(tmp_path, variant).read_bytes(), stock)
    assert br.merge_ops(s0, ops, extra=br.VARIANTS[variant]["extra"]) == pinned["ops"]
    assert br.spec_text(s0, pinned["ops"], pinned["sha256"], variant) == pinned
    assert pinned["name"] in br.FAMILY
    if variant == "ringprobe11":
        assert br.VARIANTS[variant]["asm"] == ("capability",)
        assert not any(br.kind(o) == ".timerhook" for o in ops)
    hook = next(o for o in ops if br.kind(o) == ".caphook")
    assert br.span(hook) == (0x6F1D8985, 0x6F1D898C)
    assert hook["expect"] == "8001f0732cc200"
    check_ui_sites(variant, ops, stock)
    if variant not in ("ringprobe7", "ringprobe8", "ringprobe11", "ringprobe25"):
        hook = next(o for o in ops if br.kind(o) == ".timerhook")
        assert br.span(hook) == (0x6F1D895F, 0x6F1D8964)
        assert hook["expect"] == "2cc100ca1c"
    br.check_places(ops, {})
    if variant in ("ringprobe23", "ringprobe24"):
        # Scanner descriptors, then half/full key records with active-low polarity.
        for address, expected in ((0x6F2DC4F8, "f8c22d6f5c5d1e6001050500"),
                                  (0x6F2DC504, "58c32d6f485d1e6001080500"),
                                  (0x6F2DC300, "0001000002000000"),
                                  (0x6F2DC358, "0101000002000000")):
            off = address - 0x6F191420
            assert stock[off:off + len(expected)//2] == bytes.fromhex(expected)
    for field, value in (("expect", "00" * 7), ("offset", "0x200"), ("new", hook["new"] + "00")):
        with pytest.raises(AssertionError):
            br.check_places([o if o is not hook else hook | {field: value} for o in ops], {})
