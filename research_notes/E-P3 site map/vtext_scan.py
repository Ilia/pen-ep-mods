"""E-P3 value -> text lists (one process, read-only): lists of 8-byte entries {s32 value, s32 text id} ended by value
-15 (e.g. Image Aspect 0x6F1E62F0 {1, 292 "4:3"} ... {9, 295 "3:4"}), and every directory (cluster of words) that points
at them. The Custom Menu's directory is what a new row needs for its value text (#147).
    python3 -I "research_notes/E-P3 site map/vtext_scan.py" [--dump]
"""
from __future__ import annotations

import array
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import Body, body, english  # noqa: E402

END, MAXN = -15, 140


def vlist(b: Body, a: int, maxn: int = MAXN) -> list[tuple[int, int]] | None:
    """Entries of the list at a, or None when no end mark follows within maxn entries or an entry is implausible."""
    out, o = [], a - b.base
    while len(out) < maxn and 0 <= o and o + 8 <= len(b.b0):
        v, t = struct.unpack_from("<ii", b.b0, o)
        if v == END:
            return out or None
        if not -40000 <= v <= 40000 or not -70000 <= t <= 70000:
            return None
        out.append((v, t))
        o += 8
    return None


def pointers(b: Body, lo: int, hi: int) -> list[tuple[int, int]]:
    """(address, value) of every aligned word whose value lies in [lo, hi)."""
    w = array.array("I")
    w.frombytes(b.b0[:len(b.b0) // 4 * 4])
    return [(b.base + 4 * i, v) for i, v in enumerate(w) if lo <= v < hi]


def clusters(addrs: list[int], gap: int = 64) -> list[list[int]]:
    """Sorted addresses grouped while neighbours are at most `gap` bytes apart."""
    out: list[list[int]] = []
    for a in sorted(addrs):
        if out and a - out[-1][-1] <= gap:
            out[-1].append(a)
        else:
            out.append([a])
    return out


def main(argv: list[str]) -> int:
    b = body("e085")
    good = [(a, v) for a, v in pointers(b, 0x6F1D0000, 0x6F1E9288) if vlist(b, v)]
    val = dict(good)
    for c in clusters([a for a, _ in good]):
        if len(c) < 3:
            continue
        print(f"directory {c[0]:#x}-{c[-1] + 4:#x}: {len(c)} lists")
        if "--dump" in argv:
            for a in c:
                e = vlist(b, val[a])
                print(f"   +{a - c[0]:#x} [{(a - c[0]) // 4}] {val[a]:#x}",
                      [(v, (english(t) or "")[:14] if 0 <= t < 1341 else t) for v, t in e[:5]])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
