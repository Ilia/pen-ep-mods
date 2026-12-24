"""Find E-P1 (E068 1.4) code in the E-P3 (E085 1.6) by its instructions, operands a rebuild moves masked (#175).

    python3 -I "research_notes/E-P3 emulator parity/twin.py" find 0x6F52FB4E 40 [--rel8] [--src 068|101]
    python3 -I "research_notes/E-P3 emulator parity/twin.py" dis 085 0x6E... [LEN]
    python3 -I "research_notes/E-P3 emulator parity/twin.py" imm 085 0x0AD7D861      (32-bit immediates / data words)

find: the run of E068 instructions from the address (LEN bytes, whole instructions) as a regex with the operands of 3+
byte instructions masked (the masking of emulator/findpat.py, om-emu src/fw/xmap.mjs), and with --rel8 also the 8-bit
branch displacements; prints every E085 hit and, for each, the two listings side by side (twin(): same mnemonics and
same non-address operands). Needs build/OLY_E_068_1402_0000_0000/b0.bin and build/OLY_E_085_1600_0000_0000/b0.bin
(tools/oe.py unpack). Light: one objdump of a few hundred bytes per call.
"""
from __future__ import annotations

import re, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OD = ROOT / "build/toolchain/bin/mn10300-elf-objdump"
BODIES = {"068": (0x6F191420, ROOT / "build/OLY_E_068_1402_0000_0000/b0.bin"),
          "085": (0x6E601420, ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin"),
          "101": (0x7E421020, ROOT / "build/OLY_E_101_1600_0000_0000/b0.bin")}
_cache: dict[str, bytes] = {}


def img(body: str) -> bytes:
    if body not in _cache:
        _cache[body] = BODIES[body][1].read_bytes()
    return _cache[body]


def dis(body: str, addr: int, n: int) -> list[tuple[int, bytes, str]]:
    """[(address, bytes, text)] of whole instructions in [addr, addr + n)."""
    base, path = BODIES[body]
    out = subprocess.run([OD, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}", f"--start-address={addr}",
                          f"--stop-address={addr + n}", path], capture_output=True, text=True, check=True).stdout
    res: list[list] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0].strip().endswith(":"):
            continue
        a, raw = int(parts[0].strip()[:-1], 16), bytes.fromhex(parts[1].replace(" ", ""))
        if len(parts) >= 3 and parts[2].strip():
            res.append([a, raw, " ".join(p.strip() for p in parts[2:])])
        elif res:
            res[-1][1] += raw
    return [tuple(r) for r in res]


def masked(ins: bytes, i: int) -> bool:
    """Byte i of instruction ins is an operand a rebuild may move (emulator/findpat.py)."""
    op, n = ins[0], len(ins)
    if i == 0:
        return False
    if 0xF0 <= op <= 0xFE and op != 0xF7:
        if i == 1 or op in (0xF8, 0xF9):
            return False
        if op == 0xFE:
            return i >= 3
        return n >= 4
    if op == 0xCD:
        return i <= 2
    if op == 0xDD:
        return i <= 4
    if op in (0xDE, 0xDF):
        return False
    return n >= 3


def pattern(run: list[bytes], rel8: bool) -> bytes:
    pat = b""
    for x in run:
        for i in range(len(x)):
            loose = rel8 and i == 1 and len(x) == 2 and 0xC0 <= x[0] <= 0xCA
            pat += b"." if masked(x, i) or loose else re.escape(bytes([x[i]]))
    return pat


def find(addr: int, n: int, rel8: bool = False, src: str = "068", dst: str = "085") -> list[int]:
    run = [b for _, b, _ in dis(src, addr, n)]
    base = BODIES[dst][0]
    return [base + m.start() for m in re.finditer(pattern(run, rel8), img(dst), re.S)]


def shape(t: str) -> tuple[str, list[str]]:
    """Mnemonic and the operands that must agree: numbers of 0x6.. / 0xa.. addresses and branch targets dropped."""
    words = t.replace(",", " ").split()
    keep = [w for w in words[1:] if not re.fullmatch(r"\(?(0x)?[0-9a-f]{8}\)?", w) and not re.fullmatch(r"\(0x[0-9a-f]{8}\)", w)
            and not re.fullmatch(r"-?\d{6,}", w)]
    return words[0], keep


def twin(a1: int, a2: int, n: int, src: str = "068", dst: str = "085") -> list[tuple[str, str, bool]]:
    i1, i2 = dis(src, a1, n), dis(dst, a2, n + 16)[: len(dis(src, a1, n))]
    return [(f"{x1:#x} {t1}", f"{x2:#x} {t2}", shape(t1) == shape(t2)) for (x1, _, t1), (x2, _, t2) in zip(i1, i2)]


def imm(body: str, value: int) -> list[int]:
    base, data = BODIES[body][0], img(body)
    pat = struct.pack("<I", value)
    return [base + m.start() for m in re.finditer(re.escape(pat), data)]


def main(argv: list[str]) -> int:
    cmd = argv[0]
    if cmd == "find":
        addr, n, rel8 = int(argv[1], 16), int(argv[2], 0), "--rel8" in argv
        src = argv[argv.index("--src") + 1] if "--src" in argv else "068"
        hits = find(addr, n, rel8, src)
        print(f"{addr:#x}+{n}: {len(hits)} hit(s): {' '.join(hex(h) for h in hits[:12])}")
        for h in hits[:3]:
            for l, r, ok in twin(addr, h, n, src):
                print(f"  {l[:60]:60} {'==' if ok else '!='} {r[:60]}")
    elif cmd == "dis":
        for a, raw, t in dis(argv[1], int(argv[2], 16), int(argv[3], 0) if len(argv) > 3 else 64):
            print(f"{a:#x}  {raw.hex():16} {t}")
    elif cmd == "imm":
        print(" ".join(hex(h) for h in imm(argv[1], int(argv[2], 16))[:40]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
