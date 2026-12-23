"""#145 census, third pass (one process, read-only): for every reader of the Image Aspect setting (info 392 through
0x6E85E1D8, prm 0x3081 through 0x6E630D6B) and of the five ratio-table copies, the compares, table loads and calls in
the 40 instructions after the read; text-id lists of the aspect names (291-294); immediates 5..9 compared right after a
read (are codes 6, 8, 9 used?).   python3 -I "research_notes/E-P3 site map/aspect_scan3.py"
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, callers, dis, imm32_refs  # noqa: E402

RATIO = (0x6E9E1E5C, 0x6E9E2884, 0x6E9E29AC, 0x6E9E376C, 0x6E9E9030)
KEEP = re.compile(r"^(cmp|call|calls|mov\s+0x6e|mov\s+0x6f|mov\s+1855|mov\s+1856|mov\s+1857|mov\s+1858|mov\s+1859|mov\s+186|jmp\s+\(|ret|bra|blt|bgt|bge|ble|bcc|bcs|bhi|bls)")


def summary(b, a, n=40):
    out = []
    for ad, bb, t in dis(b, a, 0xA0)[:n]:
        t2 = re.sub(r"\b(18[5-6]\d{7})\b", lambda m: hex(int(m.group(1))), t)
        if KEEP.match(t2):
            out.append(f"{ad - a:+#x} {t2}")
        if t2.startswith("ret"):
            break
    return " | ".join(out)


def main() -> int:
    b = body("e085")
    sites = []
    for m, f, c in callers("e085", 0x6E85E1D8):
        if b"\x2c\x88\x01" in b.at(c - 12, 12):
            sites.append(("info392", c))
    for m, f, c in callers("e085", 0x6E630D6B):
        if b"\x2c\x81\x30" in b.at(c - 12, 12):
            sites.append(("prm3081", c))
    for t in RATIO:
        for x in imm32_refs(b, t)["imm"]:
            sites.append((f"ratio{t:#x}", x))
    for kind, c in sites:
        print(f"{kind} {c:#x}: {summary(b, c)}")
    for order in ((292, 293, 291, 294), (291, 292, 293, 294), (292, 291, 293, 294)):
        for fmt in ("<4H", "<4I"):
            for mm in re.finditer(re.escape(struct.pack(fmt, *order)), b.b0):
                a = b.base + mm.start()
                print("text list", order, fmt, hex(a), b.at(a - 16, 48).hex())
    return 0


if __name__ == "__main__":
    sys.exit(main())
