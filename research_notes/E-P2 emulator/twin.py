"""#174 evidence: E068 -> E070 twin checks for the addresses the E070 emulator checks use.

    python3 -I "research_notes/E-P2 emulator/twin.py" [E068 E070 ...]     hex pairs; no arguments: the built-in list

A pair is V when both functions decode to the same instructions up to their first ret (or 24 instructions), with every
number masked (addresses and immediates may differ between the bodies), and every masked number that is an E068 code
address maps through the om-emu pair map (build/xmap-e068-e070.i32, emulator/ep2/xlate.mjs) to the E070 number in the
same place. Read-only on both stock images. Needs tools/oe.py unpack of both files and build/toolchain.
"""
import array
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OD = ROOT / "build/toolchain/bin/mn10300-elf-objdump"
BODIES = {"068": ("build/OLY_E_068_1402_0000_0000/b0.bin", 0x6F191420),
          "070": ("build/OLY_E_070_1302_0000_0000/b0.bin", 0x6F181420)}
NUM = re.compile(r"-?(?:0x[0-9a-f]+|\d+)")


def disasm(body: str, start: int, n: int = 0x100) -> list[tuple[int, str]]:
    path, base = BODIES[body]
    out = subprocess.run([OD, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}", f"--start-address={start}",
                          f"--stop-address={start + n}", ROOT / path], capture_output=True, text=True, check=True).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and re.fullmatch(r"\s*[0-9a-f]+:", parts[0]) and parts[2].strip():
            rows.append((int(parts[0].strip()[:-1], 16), " ".join(p.strip() for p in parts[2:] if p.strip())))
    return rows


def body_insns(rows: list[tuple[int, str]], limit: int = 24) -> list[str]:
    """The instructions up to and including the first ret / retf / rets, at most `limit`."""
    out = []
    for _, text in rows[:limit]:
        out.append(text)
        if re.match(r"(ret|retf|rets|rti)\b", text):
            break
    return out


def numbers(text: str) -> list[int]:
    return [int(x, 0) & 0xFFFFFFFF for x in NUM.findall(text)]


class Pairs:
    def __init__(self, path: Path | None = None):
        path = path or Path(os.environ.get("XMAP_E068_E070", ROOT / "build/xmap-e068-e070.i32"))
        self.a = array.array("i")
        self.a.frombytes(path.read_bytes())

    def code(self, addr: int) -> int | None:
        o = addr - BODIES["068"][1]
        if 0 <= o < len(self.a) and self.a[o] >= 0:
            return BODIES["070"][1] + self.a[o]
        return None


def twin(pairs: Pairs, a1: int, a2: int) -> tuple[bool, str]:
    i1, i2 = body_insns(disasm("068", a1)), body_insns(disasm("070", a2))
    if len(i1) != len(i2):
        return False, f"{len(i1)} vs {len(i2)} instructions"
    for k, (t1, t2) in enumerate(zip(i1, i2)):
        if NUM.sub("#", t1) != NUM.sub("#", t2):
            return False, f"insn {k}: {t1!r} vs {t2!r}"
        for n1, n2 in zip(numbers(t1), numbers(t2)):
            mapped = pairs.code(n1) if BODIES["068"][1] <= n1 < BODIES["068"][1] + 0x51FFC0 else None
            if mapped is not None and mapped != n2:
                return False, f"insn {k}: target {n1:#x} maps to {mapped:#x}, E070 has {n2:#x}"
    return True, f"{len(i1)} instructions"


if __name__ == "__main__":
    args = [int(x, 16) for x in sys.argv[1:]]
    pairs = Pairs()
    for a1, a2 in zip(args[::2], args[1::2]):
        ok, why = twin(pairs, a1, a2)
        print(f"{a1:#010x} {a2:#010x} {'V' if ok else 'differs'}: {why}")
