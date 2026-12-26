"""Regenerate the standalone E085 stabiliser spec from the three linked stubs."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fetch import BODIES
from make import apply, verify

BASE = 0x6E601420
START = 0x6E87A680
NAME = "e-p3-v27-ibis"
GCC = ROOT / "build/toolchain/bin/mn10300-elf-gcc"
STUB_HASH = "a77ed9cf7831488c190b0e0f13955a5466f3985908c258b78054777c35da6ccc"


def assemble():
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "ibis.bin"
        subprocess.run([GCC, "-nostdlib", "-Wl,-T,ibis.ld,--oformat=binary", "ibis.S", "-o", out],
                       cwd=HERE, check=True)
        return out.read_bytes()


def operations(code):
    if hashlib.sha256(code).hexdigest() != STUB_HASH:
        raise ValueError("linked stubs differ from the reviewed disassembly")
    ops = []
    for addr, old, new, note in [
        (0x6EF001C0, "2449643a206e746f732e", "250058002e0049000000", "BODY format %X.I"),
        (0x6F058326, "0888186f", "c001f06e", "BODY line only: use the private format"),
        (0x6E87A518, "cdc5000004", "cbcbcbcbcb", "Disable the exp still info printer dispatch"),
        (0x6E7094A6, "92f70200", "db111700", "Call S1 before controller initialisation"),
        (0x6E867583, "dd061eedff0004", "dc1d310100cbcb", "Jump to S2 for the GUI status"),
        (0x6E738FCE, "fca805f55560", "dc02171400cb", "Jump to S3 for request 30"),
    ]:
        ops.append(dict(block=0, offset=hex(addr - BASE), expect=old, new=new, note=note))
    # Skip the linker's alignment gaps. S2 ends at 0x6E87A6C4 inclusive.
    for offset, size, digest, note in [
        (0, 29, "7a4318c7788422953b1907e032446ceb6ef79a9e74b1739fd78497096252a8b0", "S1: read IS at boot"),
        (32, 37, "fb2df0cbe4dabc2cfd5ce4b88cefdbe7bc3728012a0a461ebb9eca2a367bd060", "S2: hide damage when IS is off"),
        (80, 29, "3bc852bd916181817d15863fe341d16453dd7f86f4071100a49cf23bb626d71a", "S3: gate on boot type"),
    ]:
        ops.append(dict(block=0, offset=hex(START + offset - BASE), expect_sha256=digest,
                        new=code[offset:offset + size].hex(), note=note))
    return ops


def build(stock, code):
    _, filename, digest = BODIES["e-p3"]
    if hashlib.sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = operations(code)
    patched, edits = apply(stock, ops)
    failures = verify(stock, patched, edits)
    if failures:
        raise ValueError(failures)
    return dict(name=NAME, description="#139 E-P3 BODY 1.I: IS OFF at boot skips stabiliser startup. "
                "I.S. 1/2/3 keep stock startup. The IS menu remains available.",
                stock=filename, stock_sha256=digest, ops=ops)


if __name__ == "__main__":
    source = ROOT / "firmware" / BODIES["e-p3"][1]
    spec = build(source.read_bytes(), assemble())
    Path(sys.argv[1]).write_text(json.dumps(spec, indent=2) + "\n")
