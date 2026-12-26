"""Add scoped PRO-MIST blending, white balance and LEICA M mixing to BODY 1.L."""
import json
from hashlib import sha256
from pathlib import Path
from struct import pack
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from port_ep1_looks import BODIES, ROOT, apply, check_ranges, op, source, unpack, verify

BLEND = 0x6EA7F400


def assemble():
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        output = Path(tmp) / "blend.bin"
        subprocess.run([ROOT / "build/toolchain/bin/mn10300-elf-gcc", "-nostdlib",
                        f"-Wl,-Ttext={BLEND:#x},-e,live,--oformat=binary",
                        HERE / "blend.S", "-o", output], check=True)
        return output.read_bytes()


def combine(main, code):
    if sha256(code).hexdigest() != "e41ee700b82bb3c31e382543ef7586dc4bf7b3c00200b39cb1d62a39e52c7d11":
        raise ValueError("unexpected PRO-MIST getter")
    ops = source("e-p3-v27-films", "2bae1c70e6bf508c1dcb9c5e9ca7a577b7f96fa7b371fef0b410c08ca0ccf037")
    ops[8].update(new="%X.C\0".encode("utf-16le").hex(), note="BODY 1.C in the extended reset copy")
    films = source("e-p1-no-ibis-peaking-films-v21", "f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b")
    ep1 = {int(o["offset"], 16): bytes.fromhex(o["new"]) for o in films if not o["block"] and "new" in o}
    for at, src, name in [(0x6E95056C, 0x171568, "ORANGE & TEAL white balance"),
                          (0x6E950570, 0x17156C, "CINE 800 white balance"),
                          (0x6E9506FA, 0x171696, "LEICA M monochrome matrix")]:
        ops.append(op(main, at, ep1[src], name))
    ops.append(op(main, BLEND, code, "PRO-MIST sharp weight for live 69/78 and still Picture Mode 101"))
    for at, target in [(0x6E8A1D78, BLEND), (0x6E8DEA17, BLEND + 32)]:
        ops.append(op(main, at, pack("<BiBB", 0xDD, target - at, 0, 0), "Dispatch the scoped blend getter"))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, assemble())
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-colour", stock=name, stock_sha256=digest,
                description="#142 BODY 1.C: BODY 1.L plus LEICA M matrix, ORANGE & TEAL and CINE 800 "
                            "white balance and scoped PRO-MIST blend. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
