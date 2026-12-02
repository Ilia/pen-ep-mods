"""Disassemble the same routine in two bodies and compare it instruction by instruction.

    python3 -I tools/compare_dis.py           (the Disable IBIS sites, E-PM2 against E-P3)

Addresses (anything >= 0x10000) are replaced by ADDR before comparing, so a routine that is the same code at
another place compares equal. Needs build/toolchain (GNU binutils, --target=mn10300-elf) and `oe.py unpack`.
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OBJDUMP = ROOT / "build/toolchain/bin/mn10300-elf-objdump"
BODIES = {  # stem, runtime base of block 0 (string-pointer vote, tools notes)
    "E-PM2": ("OLY_E_101_1600_0000_0000", 0x7E421020),
    "E-P3": ("OLY_E_085_1600_0000_0000", 0x6E601420),
}
ADDR = re.compile(r"0x[0-9a-f]{5,}|\b\d{8,}\b")   # hex or decimal addresses


def disasm(body: str, off: int, length: int) -> list[str]:
    stem, base = BODIES[body]
    out = subprocess.run([OBJDUMP, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}",
                          f"--start-address={base + off}", f"--stop-address={base + off + length}",
                          str(ROOT / "build" / stem / "b0.bin")], capture_output=True, text=True, check=True).stdout
    return [l.split("\t", 2)[2].strip() for l in out.splitlines() if l.count("\t") >= 2 and l.split("\t", 2)[2].strip()]


def norm(ins: str) -> str:
    return ADDR.sub("ADDR", ins)


def compare(name: str, a: tuple[str, int], b: tuple[str, int], length: int) -> bool:
    da, db = disasm(*a, length), disasm(*b, length)
    n = min(len(da), len(db))
    same = sum(norm(x) == norm(y) for x, y in zip(da, db))
    ok = same == n
    print(f"\n== {name}: {same}/{n} instructions equal {'OK' if ok else 'DIFFERENT'}")
    for x, y in zip(da, db):
        print(f"  {'  ' if norm(x) == norm(y) else '!!'} {x:40} | {y}")
    return ok


SITES = [  # name, E-PM2 block-0 offset, E-P3 block-0 offset, bytes
    ("stabiliser type setter + getter", 0xE5FC2, 0x10ADED, 0x14),
    ("start-up call to the setter (Usr0)", 0xE2F80, 0x107D74, 0x20),
    ("updater, type != 1 branch of caller 6 (NON_STAB)", 0x122C89, 0x13E28C, 0x30),
    ("updater, type != 1 branch of caller 7 (skip stabiliser firmware)", 0x1233BC, 0x13E8D5, 0x30),
    ("request 30 handler (edit 2 at +0x0B)", 0x11CCB3, 0x137BAE, 0x40),
    *[(f"getter caller {i + 1}", a, b, 0x20) for i, (a, b) in enumerate(zip(
        (0x11CF3D, 0x11D01F, 0x11D070, 0x11D1AC, 0x11D30F, 0x122C3B, 0x123374, 0xC5FA9B),
        (0x137DF3, 0x137EBF, 0x137F10, 0x138069, 0x13826B, 0x13E23E, 0x13E88D, 0xCFF09C)))],
]

if __name__ == "__main__":
    results = [compare(n, ("E-PM2", a), ("E-P3", b), ln) for n, a, b, ln in SITES]
    print(f"\n{sum(results)}/{len(results)} sites equal")
