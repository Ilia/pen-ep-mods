"""E-P3 Fn evidence for #144, second pass (one process, read-only): the GUI super-state descriptors (ss_descs
0x6F1AAA84, layout of fovea's SS_MENU_MAIN check: u8 states, u16 rows, u16 actions, u16 map rows, ptr matrix, ptr
actions, ptr evmap) and every key event their event maps take; key -> setting records {u32 key, u16 setting, u16 0}
naming the button settings 72-75; the loads of the Fn function codes 15130-15132 (0x3B1A-0x3B1C).
    python3 -I "research_notes/E-P3 site map/fn_scan2.py"
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, dis  # noqa: E402

SS, NSS = 0x6F1AAA84, 16


def main() -> int:
    b = body("e085")
    for k in range(NSS):
        d = b.u32(SS + 4 * k)
        if not b.base <= d < b.base + len(b.b0):
            continue
        ns, rows, nact, nmap = b.at(d, 1)[0], b.u16(d + 2), b.u16(d + 4), b.u16(d + 6)
        mx, act, ev = b.u32(d + 8), b.u32(d + 12), b.u32(d + 16)
        if not (0 < ns < 64 and 0 < nmap < 400 and b.base <= ev < b.base + len(b.b0)):
            print(f"super {k + 1:#x} desc {d:#x}: not a matrix descriptor")
            continue
        evs = [(b.u32(ev + 8 * i), b.u32(ev + 8 * i + 4)) for i in range(nmap)]
        keys = [(hex(e), r) for e, r in evs if 0x9000 <= e < 0x9200 or 0x02000000 <= e < 0x02020000]
        print(f"super {k + 1:#x} desc {d:#x} states {ns} rows {rows} actions {nact} map {nmap} matrix {mx:#x} "
              f"actions {act:#x} evmap {ev:#x}; key events {keys}")
    for m in re.finditer(rb"(?s)(....)\x48\x00\x00\x00(....)\x49\x00\x00\x00", b.b0):
        print("key->setting? at", hex(b.base + m.start()), b.at(b.base + m.start() - 8, 48).hex())
    for code in (15130, 15131, 15132):
        pat = b"\x2c" + struct.pack("<h", code)  # mov imm16,d0
        hits = [b.base + m.start() for m in re.finditer(re.escape(pat), b.b0)]
        pat2 = b"\xfa\xc8" + struct.pack("<h", code)  # cmp imm16,d0
        hits2 = [b.base + m.start() for m in re.finditer(re.escape(pat2), b.b0)]
        print(f"code {code}: mov d0 {[hex(h) for h in hits[:20]]}; cmp d0 {[hex(h) for h in hits2[:20]]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
