"""What a built E-P3 file changes, and who else points at it.

    python3 -I tools/e3_audit.py build/e-p3-no-ibis-films-v110/card/DCOLYMP/E0859999.BIN [stock.BIN]

Per block, every run of bytes that differs from the stock file; for block 0 each run is then looked up in the stock
image as a pointer target: every 32-bit word (any alignment, plain 0x6E.. or uncached 0xAE.. view) inside the run's
addresses that sits outside the run itself. A table edit with such a reader besides the one the notes name is the
static risk to read first. Block 0 runs at BASE; the other blocks are not RAM-mapped, so they are listed only.
"""
import re, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import oe

BASE = 0x6E601420            # block 0 runtime base (bodies/e-p3/NOTES.md, check 2)
ALIAS = 0x40000000           # the uncached view of the same RAM
STOCK = Path(__file__).resolve().parent.parent / "firmware/OLY_E_085_1600_0000_0000.BIN"
_HI = re.compile(rb"(?s)(?=(.{3}[\x6e\xae]))")   # a LE word whose top byte is 0x6E or 0xAE, at every alignment


def runs(a: bytes, b: bytes, gap: int = 0) -> list[tuple[int, int]]:
    """Half-open [start, end) offsets where a and b differ; runs closer than gap equal bytes are merged."""
    out: list[list[int]] = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            if out and i - out[-1][1] <= gap:
                out[-1][1] = i + 1
            else:
                out.append([i, i + 1])
    return [(s, e) for s, e in out]


def pointers(code: bytes, lo: int, hi: int) -> list[int]:
    """Offsets of every LE32 word in code whose value (either view) lies in the runtime range [lo, hi)."""
    hits = []
    for m in _HI.finditer(code):
        v = struct.unpack("<I", m.group(1))[0]
        if v >> 24 == 0xAE:
            v -= ALIAS
        if lo <= v < hi:
            hits.append(m.start())
    return hits


def kind(code: bytes, o: int) -> str:
    """data (4-aligned word: a table or record), imm32 (operand of an FC-prefix instruction), or noise (neither)."""
    if o % 4 == 0:
        return "data"
    return "imm32" if o >= 2 and code[o - 2] == 0xFC else "noise"


def audit(stock: bytes, build: bytes, gap: int = 16, slack: int = 0x40) -> list[str]:
    sb, _ = oe.unpack(stock)
    bb, _ = oe.unpack(build)
    lines = []
    for n, (s, b) in enumerate(zip(sb, bb)):
        rs = runs(s.code, b.code, gap)
        lines.append(f"block {n}: {len(rs)} runs, {sum(e - st for st, e in rs)} bytes changed")
        for st, e in rs:
            row = f"  {st:#09x}-{e:#09x} ({e - st} B)"
            if n == 0:
                outside = [o for o in pointers(s.code, BASE + st - slack, BASE + e) if not st - 3 <= o < e]
                row += f"  addr {BASE + st:#x}  pointers from outside (from {slack:#x} below):"
                for k in ("data", "imm32", "noise"):
                    at = [o for o in outside if kind(s.code, o) == k]
                    row += f" {k} {len(at)}" + (" at " + " ".join(f"{BASE + o:#x}" for o in at[:4]) if at and k != "noise" else "")
            lines.append(row)
    return lines


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    stock = Path(argv[1]) if len(argv) > 1 else STOCK
    print("\n".join(audit(stock.read_bytes(), Path(argv[0]).read_bytes())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
