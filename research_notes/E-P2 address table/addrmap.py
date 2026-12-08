"""Core of the E-P1 -> E-P2 address mapper (issue #127): disassembly, masked-run search, instruction pair map, data votes.

Everything is read-only on the two stock images (block 0 of E068 fw 1.4 and E070 fw 1.3). Methods follow
docs/specs/issue-85-body-adapters.md section 3.1 (M1 masked run, M2 callers, M4 pair map, M5 data cells), plus M6, exact
content search for ROM data.
"""
import array, atexit, bisect, collections, hashlib, os, re, struct, subprocess, tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OD = Path(os.environ.get("MN10300_OBJDUMP") or ROOT / "build/toolchain/bin/mn10300-elf-objdump")
P1_BASE, P2_BASE = 0x6F191420, 0x6F181420


@dataclass
class Img:
    code: bytes
    base: int

    def off(self, addr: int) -> int:
        return addr - self.base

    def has(self, addr: int) -> bool:
        return self.base <= addr < self.base + len(self.code)

    def at(self, addr: int, n: int) -> bytes:
        return self.code[addr - self.base:addr - self.base + n]


def _parse_dis(text: str) -> list[tuple[int, bytes, str]]:
    """objdump -D lines -> [(addr, bytes, 'mnem operands')]; a long instruction continues on a second line."""
    out: list[tuple[int, bytes, str]] = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0].strip().endswith(":") or not re.fullmatch(r"[0-9a-f]+:", parts[0].strip()):
            continue
        hexb = bytes.fromhex(parts[1].replace(" ", ""))
        if len(parts) >= 3 and parts[2].strip():
            out.append((int(parts[0].strip()[:-1], 16), hexb, " ".join(p.strip() for p in parts[2:] if p.strip())))
        elif out:
            a, b, t = out[-1]
            out[-1] = (a, b + hexb, t)
    return out


_FILES: dict[str, str] = {}


def _file(code: bytes) -> str:
    """objdump wants a real file: one temp copy per distinct image, removed at exit."""
    k = hashlib.sha1(code).hexdigest()
    if k not in _FILES:
        fd, p = tempfile.mkstemp(suffix=".bin", prefix="ep2map-")
        os.write(fd, code)
        os.close(fd)
        _FILES[k] = p
    return _FILES[k]


def _cleanup() -> None:
    for p in _FILES.values():
        try:
            os.unlink(p)
        except OSError:
            pass
    _FILES.clear()


atexit.register(_cleanup)


def disasm(code: bytes, base: int, start: int, stop: int) -> list[tuple[int, bytes, str]]:
    """Disassemble [start, stop) of an image with objdump (-m am33-2)."""
    r = subprocess.run([OD, "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}", f"--start-address={start}",
                        f"--stop-address={stop}", _file(code)], capture_output=True, text=True)
    return _parse_dis(r.stdout)


def masked(ins: bytes, i: int) -> bool:
    """Is byte i of this instruction an operand a rebuild moves (immediates, displacements, call targets)?
    The rule of emulator/findpat.py."""
    op, L = ins[0], len(ins)
    if i == 0:
        return False
    if 0xF0 <= op <= 0xFE and op != 0xF7:
        if i == 1 or op in (0xF8, 0xF9):
            return False
        if op == 0xFE:
            return i >= 3
        return L >= 4
    if op == 0xCD:
        return i <= 2
    if op == 0xDD:
        return i <= 4
    if op in (0xDE, 0xDF):
        return False
    return L >= 3


def pattern(run: list[bytes]) -> bytes:
    return b"".join(b"".join(b"." if masked(x, i) else re.escape(bytes([x[i]])) for i in range(len(x))) for x in run)


def find_run(p1: Img, p2: Img, addr: int, n: int = 24) -> list[int]:
    """M1: E-P2 addresses where the masked instruction run starting at the E-P1 address matches."""
    run = [b for _, b, _ in disasm(p1.code, p1.base, addr, addr + n)]
    if not run:
        return []
    rx = re.compile(pattern(run), re.S)
    return [p2.base + m.start() for m in rx.finditer(p2.code)]


_D0 = re.compile(r"^mov\s+(-?\d+),d0$")


def d0_imm(img: Img, a: int) -> int | None:
    """The constant loaded into d0 by the last `mov imm,d0` before the call at a, looking back over the argument set-up
    (clr, mov to d1/a0/a1). The decode starts at the earliest byte within 24 whose instruction chain lands on a."""
    for start in range(a - 16, a - 1):
        ins = disasm(img.code, img.base, start, a + 1)
        addrs = [x[0] for x in ins]
        if a not in addrs or addrs[0] != start:
            continue
        last = None
        for ad, _b, t in ins:
            if ad >= a:
                break
            m = _D0.match(t)
            if m:
                last = int(m.group(1)) & 0xFFFFFFFF
            elif t == "clr d0":
                last = 0
            elif t.endswith(",d0"):                                 # d0 changed some other way
                last = None
        return last
    return None


class Pairs:
    """M4: om-emu instruction pair map E-P1 block offset -> E-P2 block offset (-1 unpaired)."""

    def __init__(self, path: Path):
        a = array.array("i")
        a.frombytes(Path(path).read_bytes())
        self.a = a

    def code(self, addr: int) -> int | None:
        o = addr - P1_BASE
        if 0 <= o < len(self.a) and self.a[o] >= 0:
            return P2_BASE + self.a[o]
        return None


def call_target(img: Img, addr: int) -> int | None:
    """Absolute target of a `cd`/`dd` call or `cc`/`dc` jmp at addr, else None."""
    c = img.code
    o = addr - img.base
    op = c[o]
    if op in (0xCD, 0xCC):
        return addr + struct.unpack_from("<h", c, o + 1)[0]
    if op in (0xDD, 0xDC):
        return addr + struct.unpack_from("<i", c, o + 1)[0]
    return None


def callers(img: Img, target: int) -> list[int]:
    """Addresses of every call/jmp with a 16/32-bit relative operand that lands on target (cd/dd = calls)."""
    c, out = img.code, []
    for o in range(len(c) - 5):
        if c[o] == 0xCD and img.base + o + struct.unpack_from("<h", c, o + 1)[0] == target:
            out.append(img.base + o)
        elif c[o] == 0xDD and img.base + o + struct.unpack_from("<i", c, o + 1)[0] == target:
            out.append(img.base + o)
    return out


def vote_data(p1: Img, p2: Img, pairs: Pairs, value: int) -> tuple[int | None, int, int]:
    """M5: every E-P1 instruction holding the 32-bit value as an immediate (preceded by a 1-3 byte opcode prefix) and
    paired gives the E-P2 immediate at the same place. Returns (best value, votes, E-P1 references)."""
    pat = struct.pack("<I", value)
    votes: Counter = Counter()
    refs, i = 0, p1.code.find(pat)
    while i >= 0:
        refs += 1
        for back in (2, 1, 3):
            s = i - back
            if s >= 0:
                t = pairs.code(p1.base + s)
                if t is not None:
                    o2 = t - p2.base + back
                    if 0 <= o2 <= len(p2.code) - 4:
                        votes[struct.unpack_from("<I", p2.code, o2)[0]] += 1
                        break
        i = p1.code.find(pat, i + 1)
    if not votes:
        return None, 0, refs
    (v, n), = votes.most_common(1)
    return v, n, refs


class Anchors:
    """M7, delta anchors: 24-byte windows of E-P1 block 0 (stride 12) that occur exactly once in E-P1 and exactly once in
    E-P2 give (E-P1 offset, E-P2 - E-P1 offset). Near a site the delta is piecewise constant, so the anchors on both
    sides of a site bracket where it went."""

    W = 24

    def __init__(self, p1: Img, p2: Img):
        w, c1, c2 = self.W, p1.code, p2.code
        d: dict[bytes, list[int]] = {}
        for o in range(0, len(c1) - w, w // 2):
            x = c1[o:o + w]
            if len(set(x)) >= 4:
                d.setdefault(x, []).append(o)
        hits: dict[bytes, list[int]] = {}
        for o in range(len(c2) - w):
            x = c2[o:o + w]
            if x in d:
                hits.setdefault(x, []).append(o)
        self.pts = sorted((d[x][0], h[0] - d[x][0]) for x, h in hits.items() if len(h) == 1 and len(d[x]) == 1)
        self.keys = [o for o, _ in self.pts]

    def bracket(self, off: int) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
        """(nearest anchor at or below off, nearest anchor above off), each (E-P1 offset, delta) or None."""
        i = bisect.bisect_right(self.keys, off)
        return (self.pts[i - 1] if i else None), (self.pts[i] if i < len(self.pts) else None)

    def delta(self, off: int, max_gap: int = 0x2000) -> tuple[int | None, str]:
        """Delta for off and how sure: 'same' (both sides agree and are within max_gap), 'one' (only a near side),
        'split' (the sides disagree: an insertion or removal lies between), 'none'."""
        lo, hi = self.bracket(off)
        near = [a for a in (lo, hi) if a and abs(a[0] - off) <= max_gap]
        if lo and hi and lo[1] == hi[1] and hi[0] - lo[0] <= max_gap * 2:
            return lo[1], "same"
        if len(near) == 2:
            return None, "split"
        if len(near) == 1:
            return near[0][1], "one"
        return None, "none"


# ---------------------------------------------------------------------------------------------------------------
# Site mapping: where does an E-P1 stock byte range (or a pointer, or a cell) sit on the E-P2?

PTR_TOPS = (0x6F, 0x60, 0xAF)


def ptr_mask(code: bytes) -> bytearray:
    """1 at every byte of a 4-byte little-endian word that looks like an address (0x6Fxxxxxx ROM/RAM image, 0x60xxxxxx
    RAM, 0xAFxxxxxx uncached alias). Such words move with the code, so a fuzzy compare skips them."""
    m = bytearray(len(code))
    for i in range(len(code) - 3):
        if code[i + 3] in PTR_TOPS and (0x10 <= code[i + 2] < 0x70 or code[i + 3] == 0x60):
            m[i:i + 4] = b"\1\1\1\1"
    return m


def fuzzy(c1: bytes, c2: bytes, off: int, n: int, d: int, before: int = 16, after: int = 32) -> float:
    """Share of equal bytes between E-P1 [off-before, off+n+after) and E-P2 at offset +d, address words skipped.
    Ids differ between the bodies, so a renumbered record scores about 0.8, a different one below 0.4."""
    lo, hi = max(0, off - before), min(len(c1), off + n + after)
    if lo + d < 0 or hi + d > len(c2):
        return 0.0
    a, b = c1[lo:hi], c2[lo + d:hi + d]
    m = ptr_mask(a)
    tot = len(m) - sum(m)
    if tot == 0:
        return 0.0
    return sum(1 for i in range(len(a)) if not m[i] and a[i] == b[i]) / tot


def lis(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Longest chain increasing in both members (input sorted by the first)."""
    tails: list[int] = []
    idx: list[int] = []
    prev = [-1] * len(pairs)
    for i, (_, b) in enumerate(pairs):
        j = bisect.bisect_left(tails, b)
        if j == len(tails):
            tails.append(b)
            idx.append(i)
        else:
            tails[j] = b
            idx[j] = i
        prev[i] = idx[j - 1] if j else -1
    out, k = [], idx[-1] if idx else -1
    while k >= 0:
        out.append(pairs[k])
        k = prev[k]
    return out[::-1]


class Mapper:
    """All E-P1 -> E-P2 lookups over one pair of images (block 0 each), with the evidence that supports a result."""

    def __init__(self, p1: Img, p2: Img, pairs: Pairs, anchors: Anchors):
        self.p1, self.p2, self.pairs, self.an = p1, p2, pairs, anchors
        self.shift = p2.base - p1.base          # address delta = offset delta + shift

    # -- deltas --------------------------------------------------------------------------------------------
    def deltas_near(self, off: int, reach: int = 0x3000) -> collections.Counter:
        k = self.an.keys
        lo, hi = bisect.bisect_left(k, off - reach), bisect.bisect_right(k, off + reach)
        return collections.Counter(self.an.pts[i][1] for i in range(lo, hi))

    def best_delta(self, off: int, n: int) -> tuple[float, float, int | None]:
        """(best fuzzy score, runner-up score, offset delta) over the deltas of the anchors around off."""
        sc = sorted(((fuzzy(self.p1.code, self.p2.code, off, n, d), d) for d in self.deltas_near(off)), reverse=True)
        if not sc:
            return 0.0, 0.0, None
        return sc[0][0], (sc[1][0] if len(sc) > 1 else 0.0), sc[0][1]

    # -- code sites ----------------------------------------------------------------------------------------
    def insn_start(self, a1: int) -> tuple[int, int] | None:
        """(start of the instruction that contains a1, its length) when that start is paired, else None."""
        for back in range(0, 8):
            x = a1 - back
            t = self.pairs.code(x)
            if t is None:
                continue
            ins = disasm(self.p1.code, self.p1.base, x, x + 16)
            if ins and ins[0][0] == x and back < len(ins[0][1]):
                return x, len(ins[0][1])
        return None

    def site_pair(self, a1: int, n: int) -> int | None:
        s = self.insn_start(a1)
        if s is None:
            return None
        t = self.pairs.code(s[0])
        return t + (a1 - s[0]) if t is not None else None

    # -- data sites ----------------------------------------------------------------------------------------
    def site_anchor(self, a1: int, n: int) -> tuple[int, str] | None:
        """The anchors on both sides agree on a delta: E-P2 address and 'same'; or only one near side: 'one'."""
        off = a1 - self.p1.base
        d, how = self.an.delta(off)
        if d is None:
            return None
        return self.p2.base + off + d, how

    def xlate_ptr(self, p: int, n: int = 8) -> list[tuple[float, int]]:
        """E-P2 addresses where the data an E-P1 address points at probably went, best first."""
        off = p - self.p1.base
        res = sorted(((fuzzy(self.p1.code, self.p2.code, off, n, d, 0, 32), self.p2.base + off + d)
                      for d in self.deltas_near(off)), reverse=True)
        return res[:3]

    def referrers(self, v: int, lo: int = 0, hi: int | None = None) -> list[int]:
        """E-P2 addresses holding the 32-bit value v (any alignment) inside [lo, hi)."""
        pat = struct.pack("<I", v)
        c, out = self.p2.code, []
        end = len(c) if hi is None else hi - self.p2.base
        i = c.find(pat, max(0, lo - self.p2.base), end)
        while i >= 0:
            out.append(self.p2.base + i)
            i = c.find(pat, i + 1, end)
        return out

    def site_by_pointer(self, a1: int, n: int, reach: int = 24) -> tuple[int, int] | None:
        """For a field inside a record: take the address words in the E-P1 record around a1, translate each into the
        E-P2, find who holds the translated word, and apply the same offset. Returns (E-P2 address, agreeing words)."""
        c1 = self.p1.code
        o = a1 - self.p1.base
        votes: collections.Counter = collections.Counter()
        for x in range(max(0, o - reach), min(len(c1) - 3, o + n + reach)):
            if c1[x + 3] != 0x6F or not (0x19 <= c1[x + 2] <= 0x5C) or x % 2:
                continue
            w = struct.unpack_from("<I", c1, x)[0]
            tr = [t for s, t in self.xlate_ptr(w) if s >= 0.7][:1]
            for t in tr:
                for r in self.referrers(t):
                    votes[r + (o - x)] += 1
        if not votes:
            return None
        # keep candidates near the delta-bracketed position
        (cand, k), = votes.most_common(1)
        if len(votes) > 1 and votes.most_common(2)[1][1] == k:
            return None
        return cand, k

    # -- functions and call sites -------------------------------------------------------------------------
    def insns(self, img: Img, a: int, n: int) -> list[tuple[int, bytes, str]]:
        return disasm(img.code, img.base, a, a + n)

    def masked_equal(self, a1: int, a2: int, n: int) -> bool:
        """Do the n bytes at a1 (E-P1) and a2 (E-P2) agree once operands a rebuild moves are masked? The mask follows
        the E-P1 instruction boundaries starting at a1."""
        ins = self.insns(self.p1, a1, n + 8)
        mask, pos = bytearray(n), 0
        for _, b, _t in ins:
            for i in range(len(b)):
                if pos + i < n and masked(b, i):
                    mask[pos + i] = 1
            pos += len(b)
            if pos >= n:
                break
        x, y = self.p1.at(a1, n), self.p2.at(a2, n)
        return len(y) == n and all(mask[i] or x[i] == y[i] for i in range(n))

    def map_func(self, f1: int) -> tuple[int, str, int, int] | None:
        """(E-P2 entry, method, E-P1 callers, E-P2 callers) of a function. Pair map first, then the callers' vote."""
        s1 = callers(self.p1, f1)
        cand: collections.Counter = collections.Counter()
        t = self.pairs.code(f1)
        if t is not None:
            cand[t] += 3
        for s in s1:
            ps = self.pairs.code(s)
            if ps is not None:
                tt = call_target(self.p2, ps)
                if tt is not None and self.p2.has(tt):
                    cand[tt] += 1
        if not cand:
            return None
        (f2, score), = cand.most_common(1)
        if len(cand) > 1 and cand.most_common(2)[1][1] * 2 > score:
            return None                      # two answers about as strong
        how = ("pair+" if t == f2 else "") + ("callers" if score - (3 if t == f2 else 0) > 0 else "")
        return f2, how.rstrip("+"), len(s1), len(callers(self.p2, f2))

    def site_call(self, a1: int) -> tuple[int, str] | None:
        """A call/jmp at a1: map its target, then take the E-P2 call to that target that sits between the paired
        neighbours (or inside the anchor bracket), preferring one that loads the same constant into d0 first. Needs
        exactly one such caller, or exactly one with the same constant, or the only caller there is."""
        t1 = call_target(self.p1, a1)
        if t1 is None or not self.p1.has(t1):
            return None
        f = self.map_func(t1)
        if f is None:
            return None
        cs = callers(self.p2, f[0])
        if len(cs) == 1:
            return cs[0], "sole caller of " + hex(f[0])
        iv = self.neighbours(a1)
        if iv is None:
            off = a1 - self.p1.base
            lo, hi = self.an.bracket(off)
            if not (lo and hi):
                return None
            iv = (self.p2.base + lo[0] + lo[1], self.p2.base + hi[0] + hi[1] + Anchors.W)
        a, b = min(iv) - 16, max(iv) + 16
        inside = [c for c in cs if a <= c < b]
        if len(inside) > 1:
            k1 = d0_imm(self.p1, a1)
            same = [c for c in inside if k1 is not None and d0_imm(self.p2, c) == k1]
            inside = same or inside
        if len(inside) == 1:
            return inside[0], "only caller of " + hex(f[0]) + " between the paired neighbours"
        return None

    def neighbours(self, a1: int, reach: int = 0x400) -> tuple[int, int] | None:
        """E-P2 interval from the nearest paired instruction starts before and after a1 (E-P1 addresses within reach)."""
        lo = hi = None
        for x in range(a1, max(self.p1.base, a1 - reach), -1):
            t = self.pairs.code(x)
            if t is not None:
                lo = t
                break
        for x in range(a1 + 1, min(self.p1.base + len(self.p1.code), a1 + reach)):
            t = self.pairs.code(x)
            if t is not None:
                hi = t
                break
        if lo is None or hi is None or hi < lo or hi - lo > 4 * reach:
            return None
        return lo, hi

    def site_run(self, a1: int, n: int, run_len: int = 24) -> int | None:
        """Masked instruction run starting at a1, searched only between the paired neighbours; the unique hit."""
        iv = self.neighbours(a1)
        if iv is None:
            return None
        run = [b for _, b, _t in self.insns(self.p1, a1, max(run_len, n))]
        if not run:
            return None
        rx = re.compile(pattern(run), re.S)
        lo, hi = iv[0] - self.p2.base, iv[1] - self.p2.base + len(pattern(run))
        hits = [self.p2.base + lo + mm.start() for mm in rx.finditer(self.p2.code[lo:hi + 8])]
        return hits[0] if len(hits) == 1 else None

    def operand_diffs(self, a1: int, n: int) -> list[tuple[int, str, int, str]]:
        """Paired instructions in E-P1 [a1, a1+n) whose text differs on the E-P2 once the mnemonic is the same:
        (E-P1 address, E-P1 text, E-P2 address, E-P2 text). Shows moved struct offsets and renumbered constants."""
        out = []
        for ad, _b, t in self.insns(self.p1, a1, n):
            t2a = self.pairs.code(ad)
            if t2a is None:
                continue
            ins2 = self.insns(self.p2, t2a, 8)
            if ins2 and ins2[0][2] != t and ins2[0][2].split()[:1] == t.split()[:1]:
                out.append((ad, t, t2a, ins2[0][2]))
        return out
