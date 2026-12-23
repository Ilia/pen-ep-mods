"""E-P3 evidence for #144/#145 (one process, read-only): mcon records of the Fn (72) and Image Aspect (392) settings
with any variant key, the size tables near 0x6EEF99B4, and candidate Fn dispatcher hash tables (32 x {u32 key,
u32 handler}, keys = code - 21, as the E-PM2's 0x7EED5254).   python3 -I "research_notes/E-P3 site map/fn_scan.py"
"""
from __future__ import annotations

import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body  # noqa: E402

SEG3 = (0x6EFB8A00, 0x6F1E9288)
SEG2 = (0x6EB09A00, 0x6EF00964)


def mcon_any(b, sid: int) -> list[tuple]:
    out, pat = [], struct.pack("<H", sid)
    i = b.b0.find(pat)
    while i >= 0:
        if i % 2 == 0 and i + 18 <= len(b.b0):
            key, raw, gui, tot, w, cl, ty = struct.unpack_from("<HIIHHBB", b.b0, i + 2)
            if (0x6E600000 < raw < 0x6F400000 and 0x6E600000 < gui < 0x6F400000 and 0 < tot < 4096
                    and w in (1, 2, 4, 64) and ty in range(1, 7) and cl in (0, 1)):
                out.append((b.base + i, key, raw, gui, tot, w, cl, ty))
        i = b.b0.find(pat, i + 1)
    return out


def show_mcon(b, sid: int) -> None:
    for a, key, raw, gui, tot, w, cl, ty in mcon_any(b, sid):
        n = tot // w
        raws = [int.from_bytes(b.at(raw + w * k, min(w, 4)), "little") for k in range(min(n, 40))]
        guis = [b.u32(gui + 4 * k) for k in range(min(n, 40))]
        print(f"mcon id {sid} at {a:#x} key {key} raw {raw:#x} gui {gui:#x} n {n} w {w} clamp {cl} type {ty}")
        print("   raw:", raws)
        print("   gui:", guis)


def dispatch_tables(b, lo: int, hi: int) -> list[tuple[int, int, Counter]]:
    """Start of 32-entry {key, handler} tables in [lo, hi) whose handlers all lie in segment 2/3 code."""
    out = []
    for a in range(lo, hi - 256, 4):
        ents = [struct.unpack_from("<II", b.b0, a - b.base + 8 * k) for k in range(32)]
        hs = [h for _, h in ents]
        if not all(SEG3[0] <= h < SEG3[1] or SEG2[0] <= h < SEG2[1] for h in hs):
            continue
        keys = [k for k, _ in ents]
        if max(keys) > 0x3000:
            continue
        c = Counter(hs)
        if c.most_common(1)[0][1] >= 4 and len(c) >= 8:
            out.append((a, len(c), c))
    return out


def main() -> int:
    b = body("e085")
    for sid in (72, 392, 73, 74, 75):
        show_mcon(b, sid)
    for base in (0x6EEF99A8, 0x6EEF9E64):
        print(f"u32 pairs at {base:#x}:", [struct.unpack_from("<II", b.b0, base - b.base + 12 * k) for k in range(12)])
    for base in (0x6EE9FD80, 0x6EEA00A0):
        print(f"u16 pairs at {base:#x}:", [struct.unpack_from("<HH", b.b0, base - b.base + 4 * k) for k in range(16)])
    seen = 0
    for lo, hi in ((0x6F100000, 0x6F1E9288), (0x6EE00000, 0x6EF00964)):
        for a, nh, c in dispatch_tables(b, lo, hi):
            if seen < 12:
                print(f"dispatch? {a:#x} handlers {nh} top {c.most_common(1)[0][0]:#x} x{c.most_common(1)[0][1]}",
                      [(struct.unpack_from('<I', b.b0, a - b.base + 8 * k)[0]) for k in range(32)])
            seen += 1
    print("dispatch candidates:", seen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
