"""Runs harness.S against a block-0 image in mn10300-elf-run (shared by the tests and the exploration)."""
import struct, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "build/toolchain/bin"
BASE = 0x6F191420
FAKE = 0x6F700800            # the fake settings getter (harness.S, section .fake)
GETTER = 0x6F34CA1E          # stock settings getter, replaced by `jmp fake_get` in the copy that is run
LD = f"""ENTRY(_start)
fn_variant = 0x6F3E1F60; fn_cond = 0x6F35D71F;
SECTIONS {{ .blk0 {BASE:#x} : {{ blk0.o(.blk0) }}
 .h 0x6F700000 : {{ harness.o(.text) }}
 .fake {FAKE:#x} : {{ harness.o(.fake) }} }}
"""


def rows(vcases, ccases):
    v = "".join(f"\t.long {','.join(map(str, r))}\n" for r in vcases)
    c = "".join(f"\t.long {','.join(map(str, r))}\n" for r in ccases)
    return f"vcases:\n{v}\t.long -1\nccases:\n{c}\t.long -1\n"


def run_sim(b0: bytes, vcases, ccases, work: Path, timeout=300) -> int:
    """vcases: (s168, s408, s35, s65, want variant); ccases: (item, s168, s408, s35, s65, want greyed 0/1). Returns the exit code
    (0 = all pass, 100 + n = case n failed first, 5 = hang)."""
    img = bytearray(b0)
    img[GETTER - BASE:GETTER - BASE + 5] = b"\xdc" + struct.pack("<i", FAKE - GETTER)
    work.mkdir(parents=True, exist_ok=True)
    (work / "blk0.bin").write_bytes(bytes(img))
    (work / "cases.inc").write_text(rows(vcases, ccases))
    (work / "t.ld").write_text(LD)
    tb = lambda t: str(TOOLS / f"mn10300-elf-{t}")
    sh = lambda *a: subprocess.run(a, cwd=work, capture_output=True, text=True, timeout=timeout)
    for r in (sh(tb("objcopy"), "-I", "binary", "-O", "elf32-mn10300", "-B", "mn10300", "--rename-section", ".data=.blk0,alloc,load,readonly,code,contents", "blk0.bin", "blk0.o"),
              sh(tb("as"), str(Path(__file__).parent / "harness.S"), "-I", str(work), "-o", "harness.o"),
              sh(tb("ld"), "-T", "t.ld", "-o", "t.elf", "harness.o", "blk0.o")):
        assert r.returncode == 0, r.stderr
    return sh(tb("run"), "--watch-cycles-int", "20000000", "--memory-region", f"{BASE:#x},0x520000", "--memory-region", "0x6F700000,0x10000",
              "--memory-region", "0x60000000,0x400000", "t.elf").returncode
