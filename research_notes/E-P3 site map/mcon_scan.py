"""E-P3 mode-controller value lists (one process, read-only). The table around the Picture Mode record 0x6EA15C50 holds
20-byte records {u16 info, u16 key, ptr raw, ptr gui (0 = no conversion), u16 total bytes, u16 width, u8 clamp, u8 type,
u16 0} (EPM2Mod feature map 09a s1.1). Walks it both ways from that record and prints the records of the settings asked
for. A record of a plain setting has gui = 0: fn_scan.py's first pass wrongly required a gui pointer.
    python3 -I "research_notes/E-P3 site map/mcon_scan.py" [setting ...]      default 392 72 169 425
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import Body, body, imm32_refs  # noqa: E402

KNOWN, SIZE = 0x6EA15C50, 20


def record(b: Body, a: int) -> tuple | None:
    """(info, key, raw, gui, total, width, clamp, type) of a well-formed record at a, else None."""
    info, key, raw, gui, tot, w, cl, ty = struct.unpack("<HHIIHHBB", b.at(a, 18))
    top = b.base + len(b.b0)
    ok = (info < 0x8000 and b.base <= raw < top and (gui == 0 or b.base <= gui < top)
          and w in (1, 2, 4, 64) and tot and tot % w == 0 and cl < 2 and 1 <= ty <= 6)
    return (info, key, raw, gui, tot, w, cl, ty) if ok else None


def table(b: Body, known: int = KNOWN) -> tuple[int, int]:
    """(first record, end) of the run of well-formed records around `known`."""
    lo = known
    while record(b, lo - SIZE):
        lo -= SIZE
    hi = known
    while record(b, hi):
        hi += SIZE
    return lo, hi


def raw_values(b: Body, raw: int, tot: int, w: int) -> list[int]:
    return [int.from_bytes(b.at(raw + w * k, min(w, 4)), "little") for k in range(tot // w)]


def main(argv: list[str]) -> int:
    want = [int(x) for x in argv] or [392, 72, 169, 425]
    b = body("e085")
    lo, hi = table(b)
    print(f"table {lo:#x}-{hi:#x}, {(hi - lo) // SIZE} records; refs to its start:",
          {k: [hex(x) for x in v] for k, v in imm32_refs(b, lo).items() if v})
    for a in range(lo, hi, SIZE):
        r = record(b, a)
        if r and r[0] in want:
            print(f"{a:#x} info {r[0]} key {r[1]} raw {r[2]:#x} gui {r[3]:#x} total {r[4]} width {r[5]} clamp {r[6]} "
                  f"type {r[7]}: {raw_values(b, r[2], r[4], r[5])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
