"""#203: E-P3 still vignette for ART 1–6.

    python3 -I "research_notes/E-P3 art vignette/vignette_ops.py" [out.json]

Assemble vig.S with the stock map builder prefix and the E-P1 CINE 800 curve.
Only the two still callers change. Live view and the fallback use the stock table.
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "E-P3 site map"), str(HERE.parent / "E-P3 film looks")]
from e3map import Body, ROOT, body  # noqa: E402
from port_ep1_looks import source

BIN = ROOT / "build" / "toolchain" / "bin"
REGION, REGION_END = 0x6EA7F600, 0x6EA7FC00
BUILD, STAGE, SLOT105 = 0x6E744090, 0x6E74421A, 0x6E93BBA4
SYMS = {"S1_RET": 0x6E794031, "S2_RET": 0x6EB5BAE1, "GETPRM": 0x6E630D6B, "W_HEAVY": 0x6E8E6267, "W_NEXT": 0x6E8E61EB,
        "BUILD": BUILD}
JUMPS = {"S1": (0x6E79402B, "f1e8fa50eb3c"), "S2": (0x6EB5BADA, "f1e8f0502cc144"), "S3": (0x6E8E2DBE, "fa50eb3cca11"),
         "W": (0x6E8E61E4, "16aa00c804ca7e")}
CALLS = {"T1": 0x6E8DED23, "T2": 0x6E8DEE43}


def assemble(b: Body) -> tuple[bytes, dict[str, int]]:
    """(image at REGION, symbol addresses)."""
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / "body.bin").write_bytes(b.at(STAGE, 0x6E744249 - STAGE))
        films = source("e-p1-no-ibis-peaking-films-v21", "f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b")
        cine, = (bytes.fromhex(o["new"]) for o in films if o["block"] == 0 and int(o["offset"], 16) == 0x166740)
        (d / "cine.bin").write_bytes(cine)
        run = lambda *a: subprocess.run([str(x) for x in a], cwd=d, check=True, capture_output=True, text=True).stdout  # noqa: E731
        run(BIN / "mn10300-elf-as", "-o", "v.o", "--defsym", f"SLOT105={SLOT105:#x}", HERE / "vig.S")
        run(BIN / "mn10300-elf-ld", "--no-relax", f"-Ttext={REGION:#x}", "-e", "S1", *(f"--defsym={k}={v:#x}" for k, v in SYMS.items()),
            "-o", "v.elf", "v.o")
        run(BIN / "mn10300-elf-objcopy", "-O", "binary", "-j", ".text", "v.elf", "v.bin")
        syms = {f[2]: int(f[0], 16) for f in (ln.split() for ln in run(BIN / "mn10300-elf-nm", "v.elf").splitlines()) if len(f) == 3}
        return (d / "v.bin").read_bytes(), syms


def ops(b: Body) -> tuple[list[dict], dict[str, int]]:
    image, syms = assemble(b)
    if REGION + len(image) > REGION_END:
        raise ValueError("region full")
    out = []

    def op(a: int, stock: bytes, new: bytes, note: str) -> None:
        if b.at(a, len(stock)) != stock or len(new) != len(stock):
            raise ValueError(f"{a:#x}: {note}")
        out.append({"block": 0, "address": a, "offset": f"{a - b.base:#x}", "expect": stock.hex(), "new": new.hex(), "note": note})

    op(REGION, b"\xff" * len(image), image, "Still vignette stubs, six gain tables and CINE 800")
    for name, (a, stock) in JUMPS.items():
        old = bytes.fromhex(stock)
        op(a, old, (b"\xdc" + struct.pack("<i", syms[name] - a)).ljust(len(old), b"\xcb"), f"site {name}")
    for name, a in CALLS.items():
        op(a, b"\xdd" + struct.pack("<i", STAGE - a) + b"\xe0\x18", b"\xdd" + struct.pack("<i", syms[name] - a) + b"\xe0\x1c",
           f"site {name}: map build with the slot's table")
    return out, syms


def main(argv: list[str]) -> int:
    o, syms = ops(body("e085"))
    for x in o:
        print(f"{x['address']:#x} {x['offset']:>9} {x['expect'][:32]} -> {x['new'][:32]}  {x['note']} ({len(x['new']) // 2} B)")
    print({k: hex(v) for k, v in sorted(syms.items(), key=lambda kv: kv[1])})
    if argv:
        Path(argv[0]).write_text(json.dumps(o, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
