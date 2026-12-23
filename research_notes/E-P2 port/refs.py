"""List the stock addresses an E-P1 op refers to (branch targets and address operands leaving the blob; aligned address
words of a data blob), the E-P1 op that places a target when it is new code, and what the pair map says. A research aid
for writing area_*.py; prints only.

    python3 -I "research_notes/E-P2 port/refs.py" <op index> [...] [--spec v27]
"""
from __future__ import annotations

import json, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_ep2 as p  # noqa: E402


def owner(a: int, ops: list[dict]) -> int | None:
    for i, o in enumerate(ops):
        if o["block"] == 0:
            lo = p.BASE1 + int(o["offset"], 16)
            if lo <= a < lo + p.op_len(o):
                return i
    return None


def refs(code1: bytes, a1: int, is_code: bool) -> list[tuple[int, int, str]]:
    out = []
    if is_code:
        for ad, _b, t in p.disasm(code1, a1, a1, a1 + len(code1)):
            m = p._BRANCH.match(t)
            vals = [int(m.group(2), 16)] if m else [v for v in p.nums(t) if p.is_addr(v)]
            out += [(ad, v, t) for v in vals if not a1 <= v < a1 + len(code1)]
    else:
        for k in range(0, len(code1) - 3):
            if (a1 + k) % 4 == 0:
                v = struct.unpack_from("<I", code1, k)[0]
                if p.is_addr(v) and not a1 <= v < a1 + len(code1):
                    out.append((a1 + k, v, "word"))
    return out


def main(argv: list[str]) -> int:
    spec = p.SPEC
    if "--spec" in argv:
        spec = json.loads((p.ROOT / "builds" / {"v27": "e-p1-v27-overlays14.json"}[argv[argv.index("--spec") + 1]])
                          .read_text())
        argv = argv[:argv.index("--spec")]
    ops = spec["ops"]
    blocks = p._apply_blocks(p.P1.blocks, ops)
    for i in map(int, argv):
        o = ops[i]
        off, n = int(o["offset"], 16), p.op_len(o)
        a1 = p.BASE1 + off
        new = blocks[o["block"]][off:off + n]
        is_code = "data" not in sys.argv and not o.get("note", "").lower().startswith(("element", "value", "op-52"))
        print(f"op {i} {a1:#x} {n} B: {o.get('note', '')[:100]}")
        for ad, v, t in refs(new, a1, is_code):
            v0 = v - p.ALIAS if v >> 28 == 0xA else v
            own = owner(v0, ops)
            pr = p.PAIRS.code(v0)
            print(f"   {ad:#x} {t[:44]:44s} -> {v:#x} {'op ' + str(own) if own is not None else ''} "
                  f"pair {pr and hex(pr)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
