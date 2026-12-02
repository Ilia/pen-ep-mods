"""Find an E101 instruction run in E085 by its opcodes, with the operands a rebuild moves (16/32-bit immediates,
displacements, call targets) as wildcards: the masking of om-emu's src/fw/xmap.mjs.

    python3 -I emulator/findpat.py 0x7E425FA8 [LEN] [--skip N]

Prints every E085 address where the run matches (instruction-aligned in E101; LEN bytes, default 24), and the
offset of the asked address in the run (--skip N starts the run N bytes before it, for a return address).
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A_BASE, B_BASE = 0x7E421020, 0x6E601420
OD = ROOT / "build/toolchain/bin/mn10300-elf-objdump"


def insns(addr: int, n: int) -> list[bytes]:
    out = subprocess.run([OD, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={A_BASE}", f"--start-address={addr}",
                          f"--stop-address={addr + n}", ROOT / "build/OLY_E_101_1600_0000_0000/b0.bin"],
                         capture_output=True, text=True).stdout
    res, cur = [], b""
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0].strip().endswith(":"):
            continue
        hexb = bytes.fromhex(parts[1].replace(" ", ""))
        if len(parts) >= 3 and parts[2].strip():      # a new instruction
            if cur: res.append(cur)
            cur = hexb
        else:                                         # objdump's continuation line of a long instruction
            cur += hexb
    if cur: res.append(cur)
    return res


def masked(ins: bytes, i: int) -> bool:
    op, L = ins[0], len(ins)
    if i == 0: return False
    if 0xF0 <= op <= 0xFE and op != 0xF7:
        if i == 1 or op in (0xF8, 0xF9): return False
        if op == 0xFE: return i >= 3
        return L >= 4
    if op == 0xCD: return i <= 2
    if op == 0xDD: return i <= 4
    if op in (0xDE, 0xDF): return False
    return L >= 3


def pattern(run: list[bytes]) -> bytes:
    return b"".join(b"".join(b"." if masked(x, i) else re.escape(bytes([x[i]])) for i in range(len(x))) for x in run)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    skip = int(sys.argv[sys.argv.index("--skip") + 1]) if "--skip" in sys.argv else 0
    addr = int(args[0], 16); n = int(args[1]) if len(args) > 1 else 24
    run = insns(addr - skip, n + skip)
    code = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
    hits = [m.start() for m in re.finditer(pattern(run), code, re.S)]
    print(f"{addr:#x}: {len(run)} instructions, {len(hits)} match(es):",
          " ".join(f"{B_BASE + h + skip:#x}" for h in hits[:10]))
