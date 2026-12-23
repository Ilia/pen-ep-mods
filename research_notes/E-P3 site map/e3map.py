"""E-P3 (E085 1.6) site-map library: the evidence behind docs/specs/issue-138-e-p3-baseline-site-map.md.

Light, read-only helpers over the unpacked stock blocks (build/<stem>/b0.bin, tools/oe.py unpack) and om-emu pair maps
(build/xmap-<a>-<b>.i32, emulator/xlate.mjs or research_notes/E-P3 site map/xmap.mjs):
  - Body: a TruePic VI block 0 at its runtime base (E085 E-P3, E086 E-PL3, E101 E-PM2),
  - Pairs: the instruction pairs of a map (A address -> B address),
  - norm()/twin(): instruction-by-instruction compare with every number masked (call targets, immediates and
    displacements a rebuild moves), the check every V row of the spec rests on,
  - call_sites()/callers(): every `call d16/d32,[regs],n` to a function, i.e. the C call frame a thunk must use,
  - imm32_refs(): every `mov`/`cmp`/... with a 32-bit immediate equal to a value (FC/FD/FE-prefixed forms) and every
    aligned data word equal to it.
"""
from __future__ import annotations

import array
import re
import struct
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OBJDUMP = ROOT / "build" / "toolchain" / "bin" / "mn10300-elf-objdump"
BODIES = {
    "e085": ("OLY_E_085_1600_0000_0000", 0x6E601420),
    "e086": ("OLY_E_086_1600_0000_0000", 0x6E601420),
    "e101": ("OLY_E_101_1600_0000_0000", 0x7E421020),
}
REGS = {0x80: "d2", 0x40: "d3", 0x20: "a2", 0x10: "a3"}


@dataclass
class Body:
    name: str
    b0: bytes
    base: int

    def off(self, a: int) -> int:
        o = a - self.base
        if not 0 <= o < len(self.b0):
            raise ValueError(f"{self.name}: {a:#x} outside block 0")
        return o

    def at(self, a: int, n: int) -> bytes:
        o = self.off(a)
        return self.b0[o:o + n]

    def u32(self, a: int) -> int:
        return struct.unpack("<I", self.at(a, 4))[0]

    def u16(self, a: int) -> int:
        return struct.unpack("<H", self.at(a, 2))[0]


@lru_cache(maxsize=None)
def body(key: str) -> Body:
    stem, base = BODIES[key]
    return Body(key, (ROOT / "build" / stem / "b0.bin").read_bytes(), base)


class Pairs:
    """Instruction pairs A -> B of an om-emu map: i32 per block-0 offset of A, -1 = unpaired."""

    def __init__(self, raw: bytes, base_a: int, base_b: int):
        self.p = array.array("i")
        self.p.frombytes(raw)
        self.base_a, self.base_b = base_a, base_b

    def get(self, a: int) -> int | None:
        o = a - self.base_a
        if not 0 <= o < len(self.p) or self.p[o] < 0:
            return None
        return self.base_b + self.p[o]

    def near(self, a: int, span: int = 0x400) -> int | None:
        """B address of `a` by the closest paired instruction at or before it (same distance in B), or None."""
        for d in range(0, span):
            b = self.get(a - d)
            if b is not None:
                return b + d
        return None


@lru_cache(maxsize=None)
def pairs(a: str, b: str) -> Pairs:
    """build/e3map/xmap-<a>-<b>.i32 (xmap.mjs) when present, else build/xmap-<a>-<b>.i32 (emulator/xlate.mjs)."""
    f = ROOT / "build" / "e3map" / f"xmap-{a}-{b}.i32"
    if not f.exists():
        f = ROOT / "build" / f"xmap-{a}-{b}.i32"
    return Pairs(f.read_bytes(), BODIES[a][1], BODIES[b][1])


LINE = re.compile(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t(.*)$")
MORE = re.compile(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} ?)+)\s*$")


def parse_objdump(text: str) -> list[tuple[int, bytes, str]]:
    """(address, bytes, text) per instruction of an objdump -D listing. objdump prints at most 4 bytes per line; the
    rest of a long instruction comes on continuation lines (address and bytes, no text), merged here."""
    out: list[tuple[int, bytes, str]] = []
    for line in text.splitlines():
        m = LINE.match(line)
        if m:
            out.append((int(m.group(1), 16), bytes.fromhex(m.group(2).replace(" ", "")), m.group(3).strip()))
            continue
        m = MORE.match(line)
        if m and out:
            a, b, t = out[-1]
            out[-1] = (a, b + bytes.fromhex(m.group(2).replace(" ", "")), t)
    return out


def dis(bd: Body, a: int, n: int) -> list[tuple[int, bytes, str]]:
    r = subprocess.run([str(OBJDUMP), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={bd.base:#x}",
                        f"--start-address={a:#x}", f"--stop-address={a + n:#x}",
                        str(ROOT / "build" / BODIES[bd.name][0] / "b0.bin")], capture_output=True, text=True, check=True)
    return parse_objdump(r.stdout)


NUM = re.compile(r"-?0x[0-9a-f]+|-?\b\d+\b")
SYM = re.compile(r"\s*<[^>]*>")


def norm(text: str) -> str:
    """Instruction text with every number replaced by # (register names such as d2 keep their digit) and objdump's
    `<sym>` comments dropped."""
    return NUM.sub("#", SYM.sub("", text)).strip()


def twin(ia: list[tuple[int, bytes, str]], ib: list[tuple[int, bytes, str]], n: int = 12) -> int:
    """How many of the first n instructions of the two listings agree once numbers are masked (stops at the first
    difference)."""
    k = 0
    for (_, _, ta), (_, _, tb) in zip(ia[:n], ib[:n]):
        if norm(ta) != norm(tb):
            break
        k += 1
    return k


def call_sites(code: bytes, base: int):
    """(target, regs byte, frame, address) of every `call d16,[regs],n` (CD) and `call d32,[regs],n` (DD)."""
    n = len(code)
    for i in range(n - 4):
        c = code[i]
        if c == 0xCD:
            yield (base + i + struct.unpack_from("<h", code, i + 1)[0]) & 0xFFFFFFFF, code[i + 3], code[i + 4], base + i
        elif c == 0xDD and i + 7 <= n:
            yield (base + i + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF, code[i + 5], code[i + 6], base + i


def regs_of(m: int) -> list[str]:
    return [r for bit, r in REGS.items() if m & bit]


@lru_cache(maxsize=None)
def _callmap(key: str) -> dict[int, list[tuple[int, int, int]]]:
    bd = body(key)
    out: dict[int, list[tuple[int, int, int]]] = {}
    for t, m, f, a in call_sites(bd.b0, bd.base):
        out.setdefault(t, []).append((m, f, a))
    return out


def callers(key: str, a: int) -> list[tuple[int, int, int]]:
    """(regs byte, frame, call address) of every call to `a` (byte scan: chance hits inside other instructions are
    possible; a function's real callers agree on one (regs, frame))."""
    return _callmap(key).get(a, [])


def frame_of(sites: list[tuple[int, int, int]]) -> tuple[list[str], int, int, int] | None:
    """The (regs, frame) most callers use, its count and the total: (regs, frame, votes, total), None if no caller."""
    if not sites:
        return None
    from collections import Counter
    (m, f), v = Counter((m, f) for m, f, _ in sites).most_common(1)[0]
    return regs_of(m), f, v, len(sites)


def imm32_refs(bd: Body, value: int) -> dict[str, list[int]]:
    """Where a 32-bit value appears in block 0: 'data' = 4-aligned words, 'imm' = the 4 bytes follow an FC/FD/FE
    prefix byte pair (instruction immediates; I: a chance byte pattern is possible), 'other' = the rest."""
    pat = struct.pack("<I", value)
    out: dict[str, list[int]] = {"data": [], "imm": [], "other": []}
    i = bd.b0.find(pat)
    while i >= 0:
        a = bd.base + i
        if i % 4 == 0:
            out["data"].append(a)
        elif i >= 2 and bd.b0[i - 2] in (0xFC, 0xFD, 0xFE):
            out["imm"].append(a - 2)            # the instruction starts at its prefix byte
        else:
            out["other"].append(a)
        i = bd.b0.find(pat, i + 1)
    return out


TEXT_ARRAY, TEXT_N = 0x59CD54, 1341          # E085 block 1: English pointer array, one u32 per text id (spec s3.2)
TEXT_PTR0, TEXT_OFF0 = 0xAFF7D000, 0x58F3E0  # pointer value of block-1 offset TEXT_OFF0


@lru_cache(maxsize=None)
def block1(key: str = "e085") -> bytes:
    return (ROOT / "build" / BODIES[key][0] / "b1.bin").read_bytes()


def text_at(b1: bytes, off: int, limit: int = 400) -> str:
    """UTF-16LE string at a block-1 offset, up to its NUL."""
    j = off
    while j + 1 < len(b1) and j - off < limit and b1[j:j + 2] != b"\0\0":
        j += 2
    return b1[off:j].decode("utf-16-le", "replace")


def english(tid: int, b1: bytes | None = None) -> str | None:
    """E-P3 English text of a text id, None when its pointer is outside block 1."""
    b1 = b1 if b1 is not None else block1()
    p = struct.unpack_from("<I", b1, TEXT_ARRAY + 4 * tid)[0]
    off = p - TEXT_PTR0 + TEXT_OFF0
    return text_at(b1, off) if 0 <= off < len(b1) else None
