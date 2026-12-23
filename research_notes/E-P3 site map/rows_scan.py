"""E-P3 Custom Menu rows, job 1 of 2026-12-24 (one process, read-only):
  1. the language-array cell (fovea E-PL3 `osd_lang_cur` 0x605FC9C0) carried through the E086 pair map: every E-PL3
     instruction that holds the value, its E-P3 pair, the value there;
  2. the list-model builder: callers of gui_data_set 0x6EFD893C with slot 0xF / size 0x2D8 near the call;
  3. readers of the kid list 0x6F1DBB3C's page records and of the row-state array (the code around 0x6F0DF21A);
  4. node dispatch: immediates and tables that hold the node ids 100..172 of the kid list.
    python3 -I "research_notes/E-P3 site map/rows_scan.py"
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e3map import body, callers, dis, imm32_refs, pairs  # noqa: E402


def main() -> int:
    a, b = body("e086"), body("e085")
    p = pairs("e086", "e085")
    r = imm32_refs(a, 0x605FC9C0)
    print("E-PL3 refs to osd_lang_cur:", {k: [hex(x) for x in v] for k, v in r.items()})
    for x in r["imm"]:
        y = p.get(x)
        if y:
            ins = dis(b, y, 8)
            print(f"  {x:#x} -> E-P3 {y:#x}: {ins[0][2] if ins else '?'}")
    # 2. gui_data_set callers with 0x2D8 within 24 bytes before the call
    for m, f, c in callers("e085", 0x6EFD893C):
        pre = b.at(c - 24, 24)
        if b"\xd8\x02" in pre:
            print(f"gui_data_set call {c:#x} [{m:#x},{f}] with 0x2D8 before it")
    # 3. the code around the row-state clear and the page code's tables
    for ad, bb, t in dis(b, 0x6F0DF1F0, 0x60):
        print(f"  {ad:#x} {t}")
    # 4. node ids: where a u16/u32 table holds 100..172 in order, or an immediate cmp with 100/172
    seq = struct.pack("<3I", 100, 101, 102)
    i = b.b0.find(seq)
    while i >= 0:
        print("u32 node run at", hex(b.base + i))
        i = b.b0.find(seq, i + 1)
    for v in (0x6F1DD1F8, 0x6F1DD200):
        print("refs", hex(v), {k: [hex(x) for x in vv] for k, vv in imm32_refs(b, v).items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
