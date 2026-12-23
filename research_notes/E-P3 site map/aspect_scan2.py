"""#145 census, second pass (one process, read-only): E-P1 aspect tables searched in the E-P3 by value (same sensor,
same nine codes): the AF/face-frame area table (E-P1 0x6F5AD33C, 9 x {x0,x1,y0,y1} u16), the JPEG size tables of every
size (E-P1: rows of W/H per code), the preview/playback caps (E-P1 0x6F54FEB5-FF4F immediates), and the E-P3 readers of
the size-table copies.   python3 -I "research_notes/E-P3 site map/aspect_scan2.py"
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import ROOT, Body, body, imm32_refs  # noqa: E402

E1 = Body("e068", (ROOT / "build" / "OLY_E_068_1402_0000_0000" / "b0.bin").read_bytes(), 0x6F191420)


def find_all(b, pat):
    return [b.base + m.start() for m in re.finditer(re.escape(pat), b.b0)]


def main() -> int:
    b = body("e085")
    af = E1.at(0x6F5AD33C, 9 * 8)
    print("E-P1 AF table rows:", [struct.unpack_from("<4H", af, 8 * k) for k in range(9)])
    for k in range(3):
        row = af[8 * k:8 * k + 8]
        print(f"  E-P1 AF row {k} in the E-P3:", [hex(a) for a in find_all(b, row)][:8])
    # JPEG sizes of 16:9 and 3:2 at the smaller sizes (E-P1 values), u16 and u32 pairs
    for w, h in ((3200, 1800), (2560, 1440), (3200, 2128), (2560, 1704), (1280, 720), (1024, 576), (640, 360),
                 (3200, 2400), (2560, 1920), (3008, 2400), (2400, 1920)):
        for fmt in ("<HH", "<II"):
            hits = find_all(b, struct.pack(fmt, w, h))
            if hits:
                print(f"size {w}x{h} {fmt}: {[hex(a) for a in hits[:10]]}")
    for t in (0x6EEF99B4, 0x6EEF9E70, 0x6EE9FD80, 0x6EEA00A0):
        for base in (t, t - 12, t - 4):
            r = imm32_refs(b, base)
            if r["imm"] or r["data"]:
                print(f"refs to {base:#x}:", {k: [hex(x) for x in v][:10] for k, v in r.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
