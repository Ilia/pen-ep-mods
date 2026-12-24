"""#113 ops on the real 2.7 base: bytes, disassembly, the addresses read from the base, the refusals, and the pinned overlays15.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 art vignette/test"
"""
import functools, hashlib, json, re, struct, subprocess, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import artvig as av
from artvig import B, ROOT

sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

# docs/specs/issue-113-art-2-5-vignette.md 3.1: the researched bytes (assembled and disassembled by hand on 2026-12-09)
SPEC = {0x22B72: "fcadc03a1b6fa500c90edde6b63b00f03cdcfcb83b00dcd6ffffff"
                 "fcad003d1b6fa500c90eddcbb63b00f03cdc5cbb3b00dcc5ffffff",
        0x3DE47A: "dcf846c4ff", 0x3DE6F5: "dc9844c4ff"}


@functools.lru_cache(None)
def stock():
    spec = json.loads((ROOT / "builds/e-p1-v27-overlays14.json").read_text())
    return (ROOT / "firmware" / spec["stock"]).read_bytes()


@functools.lru_cache(None)
def image(name="e-p1-v27-overlays14"):
    """Block 0 of a pinned build."""
    patched, _ = make.apply(stock(), json.loads((ROOT / f"builds/{name}.json").read_text())["ops"])
    return bytes(unpack(patched)[0][0].code)


def stock0():
    return bytes(unpack(stock())[0][0].code)


def put(img: bytes, at: int, data: bytes) -> bytes:
    b = bytearray(img)
    b[at - B:at - B + len(data)] = data
    return bytes(b)


@functools.lru_cache(None)
def made():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        return av.ops(Path(d), stock0(), image())


def test_three_ops_with_the_researched_bytes_over_stock():
    ops = made()
    assert [(o["block"], int(o["offset"], 16), o["new"]) for o in ops] == [(0, k, v) for k, v in SPEC.items()]
    s0 = stock0()
    for o in ops:
        at = int(o["offset"], 16)
        assert o["expect"] == s0[at:at + len(o["new"]) // 2].hex() and o["note"].startswith("#113: ")
    assert ops[0]["expect"] == "ff" * 54 and ops[1]["expect"] == "cde8fdf03c" and ops[2]["expect"] == "cd6dfbf03c"


def test_the_gates_disassemble_to_the_design(tmp_path):
    img = bytearray(image())
    for o in made():
        at = int(o["offset"], 16)
        img[at:at + len(o["new"]) // 2] = bytes.fromhex(o["new"])
    (tmp_path / "b0").write_bytes(img)

    def dis(lo, hi):
        out = subprocess.run([ROOT / "build/toolchain/bin/mn10300-elf-objdump", "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={B:#x}",
                              f"--start-address={lo:#x}", f"--stop-address={hi:#x}", tmp_path / "b0"], check=True, capture_output=True, text=True).stdout
        return [re.sub(r"\s+", " ", l.split("\t", 2)[2]).strip() for l in out.splitlines() if re.match(r"^\s*6f[0-9a-f]+:\t[0-9a-f ]+\t", l)]

    def gate(rec, back, tail, on):
        return [f"movhu (0x{rec:x}),d1", "cmp 0,d1", f"bne 0x{on:x}", "call 0x6f56f682,[d2,d3,a2,a3],60", f"jmp 0x{back:x}", f"jmp 0x{tail:x}"]
    assert dis(0x6F1B3F92, 0x6F1B3FC8) == gate(0x6F1B3AC0, 0x6F56F89F, 0x6F1B3F7E, 0x6F1B3FA8) + gate(0x6F1B3D00, 0x6F56FB1A, 0x6F1B3F88, 0x6F1B3FC3)
    assert dis(0x6F56F899, 0x6F56F8A3) == ["mov a2,a0", "jmp 0x6f1b3f92", "exthu d0", "ret [d2,a2],80"]
    assert dis(0x6F56FB14, 0x6F56FB20) == ["mov a2,a0", "jmp 0x6f1b3fad", "mov d0,d2", "mov d2,d0", "exthu d0", "ret [d2,a2],80"]


def test_the_records_are_read_from_rectab_through_ts_vig_and_sel(tmp_path):
    assert av.records(image()) == (0x6F1B3AC0, 0x6F1B3D00)
    rectab = 0x6F1B3E84                                                     # SEL: mov 0x6F1B3E84,a2
    moved = image()
    for code, rec in ((69, 0x6F1B3A00), (78, 0x6F1B3A00), (74, 0x6F1B3C40), (83, 0x6F1B3C40)):
        moved = put(moved, rectab + 4 * (code - 69), struct.pack("<I", rec))
    assert av.records(moved) == (0x6F1B3A00, 0x6F1B3C40)
    ops = av.ops(tmp_path, stock0(), moved)
    assert ops[0]["new"].startswith("fcad003a1b6f") and "fcad403c1b6f" in ops[0]["new"]


@pytest.mark.parametrize("at, data, why", [
    (0x6F1B3E84 + 4 * 9, struct.pack("<I", 0x6F1B3A00), "RECTAB"),          # 78 not ART 2's record
    (0x6F1B3E84 + 4 * 5, struct.pack("<I", 0), "RECTAB"),                   # 74 has no record
    (0x6F1B3E84 + 4 * 5, struct.pack("<I", 0x6F1B3AC0), "RECTAB"),          # ART 5 = ART 2
    (0x6F1B3F7E, b"\xdd", "not cd"),                                        # TS is not a rel16 call
    (0x6F1B3F89, b"\xa4", "different code"),                                # TG calls elsewhere
    (0x6F1B3F81, b"\xf0\x20", "frame"),                                     # TS frame
    (0x6F1B3F84, b"\x1d", "go back"),                                       # TS jumps elsewhere
    (0x6F1B3F8E, b"\x8e", "go back"),                                       # TG jumps elsewhere
    (0x6F1B3F46, b"\xfa\x60\x3c", "art code"),                              # VIG reads another field before SEL
    (0x6F1B3ED0, b"\x28\xba", "SEL"),                                       # SEL: add -70
    (0x6F1B3ED6, b"\x55", "SEL"),                                           # SEL: not asl2 d0
    (0x6F1B3ED8, b"\xdd", "SEL"),                                           # SEL: mov imm,a1
])
def test_a_base_without_the_v25_vignette_stack_is_refused(tmp_path, at, data, why):
    with pytest.raises(AssertionError, match=why):
        av.ops(tmp_path, stock0(), put(image(), at, data))


@pytest.mark.parametrize("at, data, why", [
    (0x6F56F899, b"\x99", "mov a2,a0"),                                     # S: a0 is not obj
    (0x6F56FB16, b"\x6e", "mov a2,a0"),                                     # G: another call target
    (0x6F56F89D, b"\x38", "mov a2,a0"),                                     # S: another frame
    (0x6F1B3FCF, b"\x00", "pocket"),                                        # pocket used in the base
])
def test_sites_and_pocket_must_be_as_researched(tmp_path, at, data, why):
    with pytest.raises(AssertionError, match=why):
        av.ops(tmp_path, stock0(), put(image(), at, data))
    if why == "pocket":
        with pytest.raises(AssertionError, match=why):
            av.ops(tmp_path, put(stock0(), at, data), image())


def test_a_failed_assembler_stops_the_build_even_with_old_files_there(tmp_path, monkeypatch):
    av.ops(tmp_path, stock0(), image())                                     # leaves artvig.o / .elf behind
    src = tmp_path / "bad"
    (src / "src").mkdir(parents=True)
    (src / "src/artvig.S").write_text("\t.am33\n\tnot_an_instruction d0\n")
    (src / "src/artvig.ld").write_text((av.HERE / "src/artvig.ld").read_text())
    monkeypatch.setattr(av, "HERE", src)
    with pytest.raises(subprocess.CalledProcessError, match="-as"):
        av.ops(tmp_path, stock0(), image())
    (src / "src/artvig.S").write_text((Path(av.__file__).parent / "src/artvig.S").read_text().replace("jmp\tss", "jmp\tnowhere", 1))
    with pytest.raises(subprocess.CalledProcessError, match="-ld"):
        av.ops(tmp_path, stock0(), image())


def test_a_branch_target_given_to_the_assembler_would_be_absolute(tmp_path):
    """Why TS / TG go to the linker only: as an assembler symbol, jmp TS holds 0x6F1B3F7E itself."""
    elf = av.assemble(tmp_path, {"REC2": 0x6F1B3AC0, "REC5": 0x6F1B3D00, "TS": av.TS, "TG": av.TG}, {})
    ops = av.elf_ops.to_ops(elf, stock0())
    assert any("dc7e3f1b6f" in o["new"] for o in ops)


def test_overlays15_is_overlays14_plus_the_three_ops():
    a = json.loads((ROOT / "builds/e-p1-v27-overlays14.json").read_text())
    b = json.loads((ROOT / "builds/e-p1-v27-overlays15.json").read_text())
    assert b["name"] == "e-p1-v27-overlays15" and b["ops"][:len(a["ops"])] == a["ops"] and b["ops"][len(a["ops"]):] == list(made())
    assert b["description"].startswith(a["description"].split(" No lens ring")[0]) and "#113" in b["description"]
    patched, edits = make.apply(stock(), b["ops"])
    assert not make.verify(stock(), patched, edits) and hashlib.sha256(patched).hexdigest() == b["sha256"]
    old, new = image(), image("e-p1-v27-overlays15")
    diff = [i + B for i in range(len(old)) if old[i] != new[i]]
    inside = lambda a: any(lo <= a < lo + n for lo, n in ((0x6F1B3F92, 54), (0x6F56F89A, 5), (0x6F56FB15, 5)))
    assert diff and all(map(inside, diff)) and len(diff) == 58
    p14, _ = make.apply(stock(), a["ops"])
    blocks15, blocks14 = unpack(patched)[0], unpack(p14)[0]
    assert len(blocks15) == len(blocks14) > 1 and all(x.code == y.code for x, y in zip(blocks15[1:], blocks14[1:]))


# ---- #164: gaps found by the 2.7 mutation run (made() is cached before mutmut forks, so these call ops() afresh) ----

def test_ops_afresh_are_the_pinned_ones_with_their_notes(tmp_path):
    b = json.loads((ROOT / "builds/e-p1-v27-overlays15.json").read_text())
    assert av.ops(tmp_path / "new" / "dir", stock0(), image()) == b["ops"][-3:]          # the out folder and its parent are made


@pytest.mark.parametrize("codes, why", [((83,), "RECTAB"), ((74, 83), "RECTAB")])
def test_art5_needs_one_record_for_both_codes_and_not_zero(tmp_path, codes, why):
    """83 another record than 74; 74 and 83 both 0 (equal, but no record)"""
    img = image()
    for c in codes:
        img = put(img, 0x6F1B3E84 + 4 * (c - 69), struct.pack("<I", 0x6F1B3A00 if len(codes) == 1 else 0))
    with pytest.raises(AssertionError, match=why):
        av.records(img)


@pytest.mark.parametrize("n, ok", [(62, True), (63, False)])
def test_the_gate_code_must_fit_the_62_byte_pocket(tmp_path, monkeypatch, n, ok):
    lo = av.POCKET[0]
    made = [{"block": 0, "offset": hex(a - B), "expect": "", "new": "00" * k, "note": ""} for a, k in ((lo, n), (av.SITE_S, 5), (av.SITE_G, 5))]
    monkeypatch.setattr(av, "assemble", lambda *a: b"elf")
    monkeypatch.setattr(av.elf_ops, "to_ops", lambda elf, s0: made)
    if ok:
        assert len(av.ops(tmp_path, stock0(), image())[0]["new"]) == 2 * n
    else:
        with pytest.raises(AssertionError):
            av.ops(tmp_path, stock0(), image())
