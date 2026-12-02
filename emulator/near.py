"""Where an E101 address falls in E085: the nearest paired instructions around it (build/xmap-e101-e085.i32 from
emulator/xlate.mjs) and both builds' disassembly from there.

    python3 -I emulator/near.py 0x7E425FA8 [...]
"""
import array, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A_BASE, B_BASE = 0x7E421020, 0x6E601420
OD = ROOT / "build/toolchain/bin/mn10300-elf-objdump"
pairs = array.array("i"); pairs.frombytes((ROOT / "build/xmap-e101-e085.i32").read_bytes())


def dis(stem: str, base: int, addr: int, n: int = 40) -> list[str]:
    out = subprocess.run([OD, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}", f"--start-address={addr}",
                          f"--stop-address={addr + n}", ROOT / "build" / stem / "b0.bin"], capture_output=True, text=True).stdout
    return [l.strip() for l in out.splitlines() if l.count("\t") >= 2]


def near(addr: int) -> None:
    o = addr - A_BASE
    lo = next((i for i in range(o, max(o - 0x400, 0), -1) if pairs[i] >= 0), None)
    hi = next((i for i in range(o, o + 0x400) if pairs[i] >= 0), None)
    print(f"\n== {addr:#x}  paired before: " + (f"{A_BASE + lo:#x}->{B_BASE + pairs[lo]:#x} (-{o - lo:#x})" if lo is not None else "none")
          + "  after: " + (f"{A_BASE + hi:#x}->{B_BASE + pairs[hi]:#x} (+{hi - o:#x})" if hi is not None else "none"))
    if lo is not None:
        guess = B_BASE + pairs[lo] + (o - lo)
        print(f"   guess by the pair before: {guess:#x}")
        for a, b in zip(dis("OLY_E_101_1600_0000_0000", A_BASE, addr), dis("OLY_E_085_1600_0000_0000", B_BASE, guess)):
            print(f"   {a[:58]:58} | {b[:58]}")


for a in sys.argv[1:]:
    near(int(a, 16))
