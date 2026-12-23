"""E-P3 aspect evidence for #145 (one process, read-only): the Image Aspect setting's mcon value list, the JPEG size
tables, and the readers of the ratio-table copies.   python3 -I "research_notes/E-P3 site map/aspect_scan.py"
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, dis  # noqa: E402

ID_TAG = 0x6E9B2B60          # setting id -> prm tag (581 x u32), #138 s3.2


def mcon_records(b, sid: int) -> list[tuple]:
    """mcon value-list records {u16 id, u16 128, ptr raw, ptr gui, u16 total, u16 width, u8 clamp, u8 type}."""
    out = []
    for m in re.finditer(re.escape(struct.pack("<HH", sid, 128)), b.b0):
        a = b.base + m.start()
        raw, gui, tot, w, cl, ty = struct.unpack("<IIHHBB", b.at(a + 4, 14))
        if 0x6E600000 < raw < 0x6F400000 and 0x6E600000 < gui < 0x6F400000 and 0 < tot < 4096 and w in (1, 2, 4, 64):
            out.append((a, raw, gui, tot, w, cl, ty))
    return out


def values(b, raw: int, gui: int, tot: int, w: int) -> list[tuple[int, str]]:
    n = tot // w
    rv = [b.at(raw + w * k, w) for k in range(n)]
    return [(b.u32(gui + 4 * k), int.from_bytes(r[:4] if w == 64 else r, "little")) for k, r in enumerate(rv)]


def main() -> int:
    b = body("e085")
    for sid in (392, 396, 2073):
        print(f"setting {sid} tag {b.u32(ID_TAG + 4 * sid):#x}" if sid < 581 else f"setting {sid}")
        for a, raw, gui, tot, w, cl, ty in mcon_records(b, sid):
            print(f"  mcon {a:#x} raw {raw:#x} gui {gui:#x} total {tot} width {w} clamp {cl} type {ty}")
            print("   (gui, raw):", values(b, raw, gui, tot, w))
    sizes = [(4032, 3024), (4032, 2272), (4032, 2688), (3024, 3024), (3776, 3024)]
    for wdt, hgt in sizes:
        for fmt in ("<HH", "<II"):
            pat = struct.pack(fmt, wdt, hgt)
            hits = [b.base + m.start() for m in re.finditer(re.escape(pat), b.b0)]
            print(f"size {wdt}x{hgt} {fmt}: {[hex(h) for h in hits[:12]]}")
    for t in (0x6E9E1E5C, 0x6E9E2884, 0x6E9E29AC, 0x6E9E376C, 0x6E9E9030):
        print(f"ratio table {t:#x}:", [b.u32(t + 4 * k) for k in range(20)])
    for a in (0x6E89E3B4, 0x6E8A033A, 0x6E8A08A5, 0x6E8A2224, 0x6E8A339F, 0x6E8ACDC6):
        print(f"-- reader {a:#x}")
        for ad, bb, t in dis(b, a - 0x18, 0x40):
            print(f"   {ad:#x} {t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
