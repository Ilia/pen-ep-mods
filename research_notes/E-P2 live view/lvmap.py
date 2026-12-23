"""E-P1 -> E-P2 (E070 fw 1.3) mapping helpers for the live-view stack (#129 #130 #135 #136).

Read-only on the two stock files. Used by map_lv.py (the table of every live-view symbol with its evidence) and by hand:

    python3 -I "research_notes/E-P2 live view/lvmap.py" dis 2 0x6F559FF4 0x40      # disassemble E-P2 (1 = E-P1)
    python3 -I "research_notes/E-P2 live view/lvmap.py" callers 2 0x6F559FF4       # call / jmp sites (rel16 / rel32)
    python3 -I "research_notes/E-P2 live view/lvmap.py" refs 2 0x60470930          # 32-bit words equal to the value (any 0x?F alias)
    python3 -I "research_notes/E-P2 live view/lvmap.py" find2 0x6F52FB4E 24        # E-P2 hits of a masked E-P1 run
    python3 -I "research_notes/E-P2 live view/lvmap.py" twin 0x6F52F2C5 0x6F5594CB 40

Methods (the vocabulary of #127 / the parked E-P2 port, branch board/e-p2-v26):
  twin   E-P1 and E-P2 code are the same instructions, mnemonics and non-address operands equal; branch targets and address
         operands may differ, and every differing pair is returned (a twin maps its callees and cells too).
  find2  the E-P1 run with every operand a rebuild moves masked (addrmap.masked) and rel8 branch displacements masked,
         searched over E-P2 block 0. One hit plus a twin = V.
"""
from __future__ import annotations

import re, struct, sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools" / "oe.py").exists())
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "research_notes" / "E-P2 address table"))
import addrmap                                  # noqa: E402  (objdump wrapper, operand mask)

STOCK = {1: ("OLY_E_068_1402_0000_0000", 0x6F191420), 2: ("OLY_E_070_1302_0000_0000", 0x6F181420)}
ALIAS_TOPS = (0x0F, 0x2F, 0x4F, 0x6F, 0x8F, 0xAF, 0xCF, 0xEF)
_BRANCH = re.compile(r"^(b\w+|l\w+|jmp|call|calls)\s+0x([0-9a-f]+)")
_NUM = re.compile(r"-?0x[0-9a-f]+|-?\b\d+\b")


class Refused(Exception):
    """A match the evidence does not support."""


@dataclass
class Body:
    name: str
    b0: bytes
    base: int

    def has(self, a: int) -> bool:
        return self.base <= a < self.base + len(self.b0)

    def at(self, a: int, n: int) -> bytes:
        if not (self.has(a) and self.has(a + n - 1)):
            raise Refused(f"{self.name}: {a:#x}+{n} outside block 0")
        return self.b0[a - self.base:a - self.base + n]

    def u8(self, a: int) -> int:
        return self.at(a, 1)[0]

    def u16(self, a: int) -> int:
        return struct.unpack("<H", self.at(a, 2))[0]

    def u32(self, a: int) -> int:
        return struct.unpack("<I", self.at(a, 4))[0]

    def dis(self, a: int, n: int) -> list[tuple[int, bytes, str]]:
        return addrmap.disasm(self.b0, self.base, a, a + n)


def load(k: int, root: Path = ROOT) -> Body:
    """Block 0 of stock body k (1 = E-P1 1.4, 2 = E-P2 1.3): build/<stem>/b0.bin (tools/oe.py unpack), else unpacked here."""
    stem, base = STOCK[k]
    f = root / "build" / stem / "b0.bin"
    if f.exists():
        return Body(f"E-P{k}", f.read_bytes(), base)
    from oe import unpack
    return Body(f"E-P{k}", unpack((root / "firmware" / f"{stem}.BIN").read_bytes())[0][0].code, base)


def callers(body: Body, target: int, jumps: bool = False) -> list[tuple[int, str]]:
    """Every rel16 / rel32 call (cd / dd) to target, and with jumps=True every jmp (cc / dc) too: [(site, kind)]."""
    c, out = body.b0, []
    lead = rb"[\xcd\xdd\xcc\xdc]" if jumps else rb"[\xcd\xdd]"
    for m in re.finditer(lead, c):
        o = m.start()
        op = c[o]
        if op in (0xCD, 0xCC) and o + 3 <= len(c):
            t = body.base + o + struct.unpack_from("<h", c, o + 1)[0]
        elif op in (0xDD, 0xDC) and o + 5 <= len(c):
            t = body.base + o + struct.unpack_from("<i", c, o + 1)[0]
        else:
            continue
        if t & 0xFFFFFFFF == target:
            out.append((body.base + o, {0xCD: "call16", 0xDD: "call32", 0xCC: "jmp16", 0xDC: "jmp32"}[op]))
    return out


def refs(body: Body, value: int, aliases: bool = True) -> list[tuple[int, int]]:
    """Byte positions (as addresses) of every 32-bit little-endian word equal to value, or with aliases=True to value with
    any 0x?F top byte (cached / uncached names of one place): [(address of the word, the word)]."""
    lo = value & 0x00FFFFFF
    tops = ALIAS_TOPS if aliases and (value >> 24) in ALIAS_TOPS else (value >> 24,)
    out = []
    for t in tops:
        w = struct.pack("<I", t << 24 | lo)
        out += [(body.base + m.start(), t << 24 | lo) for m in re.finditer(re.escape(w), body.b0)]
    return sorted(out)


def refs_into(body: Body, lo: int, hi: int) -> list[int]:
    """Addresses holding a 32-bit word (any byte offset, top byte a 0x?F alias) that points into [lo, hi), or a rel16 /
    rel32 call or jmp (cd dd cc dc) whose target is in [lo, hi). The check of sdk/build.py `refs`, for any body."""
    c, out = body.b0, []
    l28, h28 = lo & 0x0FFFFFFF, hi & 0x0FFFFFFF
    tops = re.compile(rb"(?=(?s:.{3})[" + b"".join(b"\\x%02x" % t for t in ALIAS_TOPS) + rb"])")
    for m in tops.finditer(c, 0, len(c) - 3):
        w = struct.unpack_from("<I", c, m.start())[0] & 0x0FFFFFFF
        if l28 <= w < h28:
            out.append(body.base + m.start())
    for s, _k in jumps_to(body, lo, hi):
        out.append(s)
    return sorted(set(out))


def jumps_to(body: Body, lo: int, hi: int) -> list[tuple[int, int]]:
    """Every rel16 / rel32 call or jmp (cd dd cc dc, byte-level, so a superset) whose target lies in [lo, hi): [(site, target)]."""
    c, out = body.b0, []
    for m in re.finditer(rb"[\xcd\xdd\xcc\xdc]", c):
        o = m.start()
        if c[o] in (0xCD, 0xCC) and o + 3 <= len(c):
            t = body.base + o + struct.unpack_from("<h", c, o + 1)[0]
        elif c[o] in (0xDD, 0xDC) and o + 5 <= len(c):
            t = body.base + o + struct.unpack_from("<i", c, o + 1)[0]
        else:
            continue
        if lo <= t & 0xFFFFFFFF < hi:
            out.append((body.base + o, t & 0xFFFFFFFF))
    return out


def branches_into(body: Body, lo: int, hi: int, start: int | None = None) -> list[int]:
    """Sites of a branch whose target lies in [lo, hi): every rel16 / rel32 call or jmp image-wide, and every decoded
    branch of the 0x200 bytes before and after (decoded from `start`, a known instruction start, default lo - 0x200)."""
    out = [s for s, _ in jumps_to(body, lo, hi)]
    a = start if start is not None else lo - 0x200
    for x, _b, t in body.dis(a, hi + 0x200 - a):
        m = _BRANCH.match(t)
        if m and lo <= int(m.group(2), 16) < hi:
            out.append(x)
    return sorted(set(out))


def nums(t: str) -> list[int]:
    return [int(x, 0) for x in _NUM.findall(t)]


def is_addr(v: int) -> bool:
    """A number that a rebuild moves: an address in block 0, RAM or the uncached alias (0x6Fxxxxxx, 0x60xxxxxx, 0xAx...)."""
    v &= 0xFFFFFFFF
    return v >= 0x100000 and (v >> 28) in (0x6, 0xA, 0x4)


def shape(t: str) -> tuple[str, list[int]]:
    """The instruction text with every address number (branch target, address operand) replaced by A, and those
    addresses in order. Registers, register lists, frames and every other number must agree for a twin."""
    m = _BRANCH.match(t)
    if m:
        return t.replace("0x" + m.group(2), "A", 1), [int(m.group(2), 16)]
    ads = [v & 0xFFFFFFFF for v in nums(t) if is_addr(v)]
    return _NUM.sub(lambda x: "A" if is_addr(int(x.group(0), 0)) else x.group(0), t), ads


def twin(p1: Body, p2: Body, a1: int, a2: int, n: int, allow: frozenset[int] = frozenset()) -> tuple[int, list[tuple[int, int]]]:
    """E-P1 code [a1, a1+n) and E-P2 code from a2 are the same instructions (shape() equal one by one; at the E-P1
    addresses in `allow` only the mnemonic must agree, for a difference the caller has read and accounts for). Returns the
    E-P2 end and [(E-P1, E-P2)] of every instruction start and every address pair. Refuses anything else."""
    ins1 = [i for i in p1.dis(a1, n + 16) if i[0] < a1 + n]
    if not ins1 or ins1[0][0] != a1 or ins1[-1][0] + len(ins1[-1][1]) != a1 + n:
        raise Refused(f"{a1:#x}+{n}: not whole instructions")
    ins2 = p2.dis(a2, n + 16)[:len(ins1)]
    if len(ins2) != len(ins1) or ins2[0][0] != a2:
        raise Refused(f"E-P2 {a2:#x}: does not decode as {len(ins1)} instructions")
    pairs = []
    for (x1, _b1, t1), (x2, _b2, t2) in zip(ins1, ins2):
        s1, ad1 = shape(t1)
        s2, ad2 = shape(t2)
        same = s1 == s2 if x1 not in allow else s1.split()[0] == s2.split()[0]
        if not same or len(ad1) != len(ad2):
            raise Refused(f"{x1:#x} {t1!r} vs E-P2 {x2:#x} {t2!r}")
        pairs += [(x1, x2)] + list(zip(ad1, ad2))
    return ins2[-1][0] + len(ins2[-1][1]), pairs


def whole(body: Body, a: int, n: int) -> int:
    """The length of the longest run of whole instructions from a that is at most n bytes."""
    return max([x + len(b) - a for x, b, _ in body.dis(a, n + 16) if x + len(b) - a <= n] or [0])


def pattern(run: list[bytes]) -> bytes:
    """The find2 regex of an instruction run: addrmap.masked operands and rel8 branch displacements are wildcards."""
    pat = b""
    for x in run:
        for i in range(len(x)):
            rel8 = i == 1 and len(x) == 2 and 0xC0 <= x[0] <= 0xCA
            pat += b"." if addrmap.masked(x, i) or rel8 else re.escape(bytes([x[i]]))
    return pat


def find2(p1: Body, p2: Body, a1: int, n: int) -> list[int]:
    """E-P2 addresses where the E-P1 run [a1, a1+n) occurs with moved operands masked."""
    pat = pattern([b for _, b, _ in p1.dis(a1, n)])
    return [p2.base + m.start() for m in re.finditer(pat, p2.b0, re.S)]


def located(p1: Body, p2: Body, a1: int, n: int, a2: int, allow: frozenset[int] = frozenset()) -> list[tuple[int, int]]:
    """V evidence: the masked run occurs once on the E-P2, at a2, and twin() matches. Returns twin()'s pairs."""
    hits = find2(p1, p2, a1, n)
    if hits != [a2]:
        raise Refused(f"{a1:#x}+{n}: masked run hits {[hex(h) for h in hits[:6]]}, not only {a2:#x}")
    return twin(p1, p2, a1, a2, n, allow)[1]


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, a = argv[0], [int(x, 0) for x in argv[1:]]
    if cmd == "dis":
        for x, b, t in load(a[0]).dis(a[1], a[2]):
            print(f"{x:08x}  {b.hex():16} {t}")
    elif cmd == "callers":
        for s, k in callers(load(a[0]), a[1], jumps=True):
            print(f"{s:#x} {k}")
    elif cmd == "refs":
        for s, w in refs(load(a[0]), a[1]):
            print(f"{s:#x} {w:#x}")
    elif cmd == "find2":
        print([hex(h) for h in find2(load(1), load(2), a[0], a[1])])
    elif cmd == "twin":
        end, pairs = twin(load(1), load(2), a[0], a[1], a[2])
        print(f"end {end:#x}")
        for x1, x2 in pairs:
            print(f"  {x1:#x} -> {x2:#x}")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
