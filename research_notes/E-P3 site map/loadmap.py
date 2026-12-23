"""E-P3 (E085 1.6) load map: which parts of block 0 are in RAM at run time, and the 0xFF runs inside them.

    python3 -I "research_notes/E-P3 site map/loadmap.py"            prints the map (markdown)
    python3 -I "research_notes/E-P3 site map/loadmap.py" --min 64   only runs of at least 64 bytes

Block 0 is not copied whole (as on the E-PM2, EPM2Mod docs/reference/code-space-map.md): the reset code and Usr1/Usr2
copy it in pieces with two flash readers, 0x6E601D7C (reset, `call [d2,d3,a2,a3],36`: a0 flash source, a1 uncached
destination, d1 length) and 0x6E62A4FC (tasks, `call [d2,a2],76`: a0 uncached destination, a1 flash source, d0 length,
d1 0x103). Each copy below was decoded from its call site (COPIES: the site, and the immediates the builder checks in
the stock bytes). The flash source of every copy is 0x402C0020 + block-0 offset (the container puts block 0 at
0x402C0000 after a 32-byte header), so the copied bytes are the file's bytes at the same offset.

A 0xFF run outside every copy is never in RAM: bytes put there by a build are not seen by the camera.
"""
from __future__ import annotations

import struct
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import Body, body  # noqa: E402

FLASH0 = 0x402C0020          # flash address of block-0 offset 0
UNCACHED = 0x40000000        # uncached alias = runtime + 0x40000000 (0x6E.. -> 0xAE..)


@dataclass(frozen=True)
class Copy:
    name: str
    start: int               # runtime address of the first copied byte
    end: int                 # runtime address after the last copied byte
    site: int                # the call of the flash reader
    when: str
    checks: tuple            # (address, bytes) that must be in stock: the immediates the range was read from


# Decoded 2026-12-23 from the call sites (V: each `checks` entry is the instruction that holds the value).
COPIES = (
    Copy("kernel", 0x6E610000, 0x6E69827C, 0x6E601774, "reset",
         ((0x6E60174D, bytes.fromhex("fccc7c82696e")),      # mov 0x6E69827C,d0 (end, kept in 0x60505280)
          (0x6E601768, bytes.fromhex("fcdd000061ae")))),     # mov 0xAE610000,a1 (dest)
    Copy("data-image", 0x6EAEEE00, 0x6EB012B0, 0x6E601799, "reset (then copied word by word to RAM 0x60348B80)",
         ((0x6E601735, bytes.fromhex("fcccb012b06e")),                              # mov 0x6EB012B0,d0 (end)
          (0x6E60178D, bytes.fromhex("fcdd00eeaeae")))),                            # mov 0xAEAEEE00,a1
    Copy("image-3", 0x6EB07200, 0x6EB08DFC, 0x6E6017BE, "reset",
         ((0x6E601741, bytes.fromhex("fcccfc8db06e")),
          (0x6E6017B2, bytes.fromhex("fcdd0072b0ae")))),
    Copy("sram-image", 0x6F362E00, 0x6F3633A0, 0x6E6017DA, "reset",
         ((0x6E6017D1, bytes.fromhex("fcdd002e36af")),
          (0x6E6017D7, bytes.fromhex("2da005")))),                                  # mov 1440,d1 (2D A0 05)
    Copy("segment-1", 0x6E69E000, 0x6EA6C974, 0x6E601916, "reset",
         ((0x6E601904, bytes.fromhex("fcdd00e069ae")),
          (0x6E60190A, bytes.fromhex("fccd74c9a66e")))),                            # mov 0x6EA6C974,d1 (end)
    Copy("segment-2", 0x6EB09A00, 0x6EF00964, 0x6E709D1C, "Usr1 (normal start only, I)",
         ((0x6E709D01, bytes.fromhex("fccc6409f06e")),
          (0x6E709D0D, bytes.fromhex("fcdc009ab0ae")))),
    Copy("segment-3", 0x6EFB8A00, 0x6F1E9288, 0x6E709DF4, "Usr1 (normal start only, I)",
         ((0x6E709DD9, bytes.fromhex("fcdc008afbae")),
          (0x6E709DE5, bytes.fromhex("fccc88921e6f")))),
    Copy("overlay-a", 0x6F1FEA00, 0x6F2F4F84, 0x6E70A0E9, "Usr2, on demand (I)",
         ((0x6E70A0D1, bytes.fromhex("fccc844f2f6f")),
          (0x6E70A0DD, bytes.fromhex("fcdc00ea1faf")))),
    Copy("overlay-b", 0x6F2FFA00, 0x6F35EA78, 0x6E70A168, "Usr2, on demand (I)",
         ((0x6E70A150, bytes.fromhex("fccc78ea356f")),
          (0x6E70A15C, bytes.fromhex("fcdc00fa2faf")))),
)


def check_copies(bd: Body, copies=COPIES) -> list[str]:
    """Differences between COPIES and the stock bytes (empty = every decoded value is where the table says)."""
    bad = []
    for c in copies:
        for a, want in c.checks:
            if bd.at(a, len(want)) != want:
                bad.append(f"{c.name}: {a:#x} holds {bd.at(a, len(want)).hex()}, not {want.hex()}")
    return bad


def ff_runs(data: bytes, base: int, lo: int, hi: int, minlen: int) -> list[tuple[int, int]]:
    """(start, end) runtime ranges of 0xFF runs of at least minlen bytes inside [lo, hi)."""
    out, i, end = [], lo - base, hi - base
    while i < end:
        if data[i] != 0xFF:
            i += 1
            continue
        j = i
        while j < end and data[j] == 0xFF:
            j += 1
        if j - i >= minlen:
            out.append((base + i, base + j))
        i = j
    return out


def gaps(copies, lo: int, hi: int) -> list[tuple[int, int]]:
    """Parts of [lo, hi) that no copy covers."""
    out, at = [], lo
    for c in sorted(copies, key=lambda c: c.start):
        if c.start > at:
            out.append((at, min(c.start, hi)))
        at = max(at, c.end)
    if at < hi:
        out.append((at, hi))
    return [(a, b) for a, b in out if a < b]


def aliases(a: int, base: int) -> list[int]:
    """The four names of a block-0 address: runtime, uncached, flash, flash uncached."""
    f = FLASH0 + (a - base)
    return [a, a + UNCACHED, f, f + UNCACHED]


def pointer_hits(data: bytes, base: int, lo: int, hi: int) -> list[tuple[int, int]]:
    """(where, value) of every 4-byte little-endian word at any offset of block 0, outside [lo, hi), whose value lies
    in [lo, hi) under one of the four aliases."""
    import array
    span = [(x, x + (hi - lo)) for x in aliases(lo, base)]
    out = []
    for k in range(4):
        w = array.array("I")
        w.frombytes(data[k:k + (len(data) - k) // 4 * 4])
        for n, v in enumerate(w):
            if any(s <= v < e for s, e in span):
                a = base + k + 4 * n
                if not lo <= a < hi:
                    out.append((a, v))
    return sorted(out)


def main(argv: list[str]) -> int:
    minlen = int(argv[argv.index("--min") + 1]) if "--min" in argv else 32
    bd = body("e085")
    bad = check_copies(bd, COPIES)
    if bad:
        print("\n".join(bad))
        return 1
    top = bd.base + len(bd.b0)
    print("| Copy | Range | Size | When | Site |\n|---|---|---|---|---|")
    for c in COPIES:
        print(f"| {c.name} | {c.start:#x}-{c.end:#x} | {c.end - c.start:,} | {c.when} | {c.site:#x} |")
    print("\nNot copied (never in RAM from the file):\n")
    for a, b in gaps(COPIES, bd.base, top):
        print(f"- {a:#x}-{b:#x} ({b - a:,} B)")
    print(f"\n0xFF runs of at least {minlen} B inside copies:\n\n| Copy | Run | Size |\n|---|---|---|")
    for c in COPIES:
        for a, b in ff_runs(bd.b0, bd.base, c.start, c.end, minlen):
            print(f"| {c.name} | {a:#x}-{b:#x} | {b - a:,} |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
