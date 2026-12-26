"""E-P1 2.7 -> E-P2 fw 1.3 porter (#127, for #128 #131-#136): translate the ops of builds/e-p1-v27-overlays14.json (E-P1 2.7)
into ops of the E-P2, one area (feature) at a time.

    python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_film --check
    python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base --out <file.json> --name e-p2-v27-is
        [--no-pin] [--desc "#128: ..."]      # leave the image sha256 out (the E070 gate runs); put the issue first in the description

Op numbering: an int is an op of the parked 2.6 port's source, builds/e-p1-v26-xpn21.json (the area files written in
2026-12 use those numbers); it resolves to the E-P1 2.7 op with the same block, offset and bytes. ("v27", j) is op j of
E-P1 2.7 itself (the 2.7 changes: Fn aspect, #89, #50, the SDK image). An xpn21 op that 2.7 replaced resolves to an extra
index after the 2.7 ops (allowed in a single-feature build, never in the whole-2.7 check).

A one-off builder. Read-only on both stock files (firmware/OLY_E_068_1402_0000_0000.BIN, OLY_E_070_1302_0000_0000.BIN),
the E-P1 spec, the #127 table and the pair map build/xmap-e068-e070.i32. The core here:
  - id maps (settings by prm tag, elements by table alignment, English texts by content),
  - the address registry ADDR (E-P1 -> E-P2, each entry with V/I and its evidence) and the placement of new blobs,
  - code relocation (objdump decodes the E-P1 blob; every address operand and every pc-relative target that leaves the
    blob is re-pointed; the result is decoded again at its E-P2 address and compared instruction by instruction),
  - data translation (pointer words through ADDR, ids through the maps),
  - op emission (expect bytes from the E-P2 stock) and the whole-build checks.
The per-feature rules live in area_*.py; each returns one Port per E-P1 op it owns (or a drop with the reason).
"""
from __future__ import annotations

import hashlib, json, pickle, re, struct, subprocess, sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "research_notes" / "E-P2 address table"))
import make                                   # noqa: E402
from oe import unpack                         # noqa: E402
import addrmap                                # noqa: E402
from addrmap import Img, Pairs, disasm        # noqa: E402

SPEC1 = ROOT / "builds" / "e-p1-v27-overlays14.json"
SPEC26 = ROOT / "builds" / "e-p1-v26-xpn21.json"
STOCK1, STOCK2 = "OLY_E_068_1402_0000_0000.BIN", "OLY_E_070_1302_0000_0000.BIN"
SHA2 = "c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7"
BASE1, BASE2 = 0x6F191420, 0x6F181420
CACHE = ROOT / "build" / "ep2-port"


class Unmapped(Exception):
    """An E-P1 address, id or site the port needs and the registry does not hold."""


class Refused(Exception):
    """A check failed: the port would write something that is not the counterpart of the E-P1 op."""


# ---------------------------------------------------------------------------------------------------------------
# The two bodies

@dataclass
class Body:
    name: str
    blocks: list[bytes]
    base: int

    @property
    def b0(self) -> bytes:
        return self.blocks[0]

    @property
    def img(self) -> Img:
        return Img(self.b0, self.base)

    def at(self, a: int, n: int) -> bytes:
        o = a - self.base
        if o < 0 or o + n > len(self.b0):
            raise Refused(f"{self.name}: {a:#x}+{n} outside block 0")
        return self.b0[o:o + n]

    def u32(self, a: int) -> int:
        return struct.unpack("<I", self.at(a, 4))[0]

    def u16(self, a: int) -> int:
        return struct.unpack("<H", self.at(a, 2))[0]

    def dis(self, a: int, n: int) -> list[tuple[int, bytes, str]]:
        return disasm(self.b0, self.base, a, a + n)


def load_blocks(name: str) -> list[bytes]:
    """Decoded blocks of a stock file: build/<stem>/b<N>.bin (tools/oe.py unpack) when all are there, else unpacked here."""
    d = ROOT / "build" / Path(name).stem
    files = sorted(d.glob("b[0-9].bin")) if d.is_dir() else []
    if len(files) == 4:
        return [f.read_bytes() for f in files]
    return [b.code for b in unpack((ROOT / "firmware" / name).read_bytes())[0]]


SPEC = json.loads(SPEC1.read_text())
OPS27 = SPEC["ops"]                         # E-P1 2.7 ops
OPS26 = json.loads(SPEC26.read_text())["ops"]


def _same_op(a: dict, b: dict) -> bool:
    return (a["block"], a["offset"], a.get("new"), a.get("parts")) == (b["block"], b["offset"], b.get("new"), b.get("parts"))


_K27 = {(o["block"], o["offset"]): j for j, o in enumerate(OPS27)}
IX26: dict[int, int] = {}                   # xpn21 op -> E-P1 2.7 op (same bytes) or an extra index (replaced in 2.7)
OPS1 = list(OPS27)
for _i, _o in enumerate(OPS26):
    _j = _K27.get((_o["block"], _o["offset"]))
    if _j is not None and _same_op(_o, OPS27[_j]):
        IX26[_i] = _j
    else:
        IX26[_i] = len(OPS1)
        OPS1.append(dict(_o, note="[xpn21 op %d, replaced in E-P1 2.7] " % _i + _o.get("note", "")))
N27 = len(OPS27)
EP2_ONLY: dict[str, int] = {}               # E-P2 patches with no op in the E-P1 source spec: name -> OPS1 index


def ep2_only(name: str, a1: int, note: str) -> tuple:
    """Name an E-P2 patch that no op of e-p1-v27-overlays14 makes (a1: the E-P1 address it corresponds to)."""
    if name not in EP2_ONLY:
        EP2_ONLY[name] = len(OPS1)
        OPS1.append({"block": 0, "offset": hex(a1 - BASE1), "expect": "", "new": "", "note": f"[no op in overlays14] {note}"})
    return ("ops1", EP2_ONLY[name])


def ix(i) -> int:
    """Index into OPS1 of an op name: int = xpn21 op, ("v27", j) = E-P1 2.7 op j, ("ops1", k) = OPS1 index k (internal)."""
    if isinstance(i, tuple):
        if i[0] == "ops1" and 0 <= i[1] < len(OPS1):
            return i[1]
        if i[0] != "v27" or not 0 <= i[1] < N27:
            raise ValueError(i)
        return i[1]
    return IX26[i]


def K(k: int) -> tuple:
    """The op name of OPS1 index k (Port.i, Op1.i are OPS1 indices)."""
    return ("ops1", k)
P1 = Body("E-P1", load_blocks(STOCK1), BASE1)
P2 = Body("E-P2", load_blocks(STOCK2), BASE2)


def _apply_blocks(blocks: list[bytes], ops: list[dict]) -> list[bytes]:
    """The blocks with the ops' new bytes written (make.apply without the container; make.apply checks the same ops)."""
    out = [bytearray(b) for b in blocks]
    for o in ops:
        k, off = o["block"], int(o["offset"], 16)
        new = bytes.fromhex(o["new"]) if "new" in o else b"".join(make.part(blocks[k], p) for p in o["parts"])
        out[k][off:off + len(new)] = new
    return [bytes(b) for b in out]


PB1 = Body("E-P1 build", _apply_blocks(P1.blocks, OPS27), BASE1)    # the E-P1 2.7 build: new code is read here
PB26 = Body("E-P1 2.6 build", _apply_blocks(P1.blocks, OPS26), BASE1)  # for the xpn21 ops 2.7 replaced
PAIRS = Pairs(ROOT / "build" / "xmap-e068-e070.i32")
TABLE = json.loads((ROOT / "research_notes" / "E-P2 address table" / "table.json").read_text())


def op_len(op: dict) -> int:
    return len(op["new"]) // 2 if "new" in op else sum(p["length"] if "copy" in p else len(p["hex"]) // 2 for p in op["parts"])


@dataclass
class Op1:
    """One E-P1 op, resolved: index, block, E-P1 address (block 0) or block offset, length, new bytes, note."""
    i: int
    block: int
    off: int
    n: int
    new: bytes
    note: str
    raw: dict

    @property
    def a1(self) -> int:
        return BASE1 + self.off if self.block == 0 else self.off

    @property
    def stock(self) -> bytes:
        return P1.blocks[self.block][self.off:self.off + self.n]

    @property
    def free(self) -> bool:
        """New bytes over 0xFF stock (a new blob), as opposed to a patch of stock bytes."""
        return self.block == 0 and set(self.stock) == {0xFF}


def op1(i) -> Op1:
    """The E-P1 op an area names (int = xpn21 op, ("v27", j) = 2.7 op); Op1.i is its OPS1 index."""
    k = ix(i)
    o = OPS1[k]
    off, n = int(o["offset"], 16), op_len(o)
    src = PB1 if k < N27 else PB26
    return Op1(k, o["block"], off, n, src.blocks[o["block"]][off:off + n], o.get("note", ""), o)


# ---------------------------------------------------------------------------------------------------------------
# Id maps

INFO_TAGS = (0x6F3E4850, 0x6F40E774)            # setting id -> prm tag (u32 per id)
ELEM_TABLE = (0x6F45AA0C, 0x6F487FF0)           # element id -> record pointer
ELEM_N = (4708, 4846)
TEXT_TABLE = (0x21F914, 0x2CAC3C)               # block 1, English text table, 16-B entries, word 0 = record pointer
TEXT_C = (0xAFC6F920, 0xAFBF4660)               # block-1 load address: record pointer - c = block-1 offset (README)
TEXT_RAM = (TEXT_TABLE[0] + TEXT_C[0], TEXT_TABLE[1] + TEXT_C[1])   # 0xAFE8F234 / 0xAFEBF29C, held at block 1 0x1EF7F0 / 0x29B7F0


def setting(s1: int) -> int:
    """E-P1 setting (info) id -> E-P2 id: the E-P2 id whose prm tag is the E-P1 id's tag (tags are body-independent,
    #85 s4.3, #127 s3.2). Refuses a tag that is not unique on the E-P2."""
    tag = P1.u32(INFO_TAGS[0] + 4 * s1)
    hits = [k for k in range(3500) if P2.u32(INFO_TAGS[1] + 4 * k) == tag]
    if len(hits) != 1:
        raise Unmapped(f"setting {s1} (tag {tag:#x}): {len(hits)} E-P2 ids carry the tag")
    return hits[0]


def _elem_table(body: Body, k: int) -> list[int]:
    return [body.u32(ELEM_TABLE[k] + 4 * e) for e in range(ELEM_N[k])]


ETAB1, ETAB2 = _elem_table(P1, 0), _elem_table(P2, 1)
ELEMENT_FIXED: dict[int, tuple[int, str]] = {}      # curated element ids: E-P1 -> (E-P2, evidence)


def _elem_align() -> dict[int, int]:
    """Element ids aligned by the shape of their records (size to the next record, first two bytes), difflib over the
    two id-ordered tables. A first answer only: element() takes it when the record bytes agree as well."""
    import difflib

    def sig(body: Body, tab: list[int]) -> list:
        srt = sorted({v for v in tab if v >> 24 == 0x6F})
        nxt = {a: (srt[k + 1] - a if k + 1 < len(srt) else 0) for k, a in enumerate(srt)}
        return [(nxt[v], body.at(v, 2)) if v >> 24 == 0x6F else ("raw", v) for v in tab]

    sm = difflib.SequenceMatcher(None, sig(P1, ETAB1), sig(P2, ETAB2), autojunk=False)
    return {b.a + k: b.b + k for b in sm.get_matching_blocks() for k in range(b.size)}


_ELEM_ALIGN: dict[int, int] | None = None


def element(e1: int) -> int:
    """E-P1 element id -> E-P2 id: a curated entry (ELEMENT_FIXED, with evidence), else the difflib alignment of the two
    id-ordered tables when both records have the same kind (first u16) and the same size, or both slots hold the same raw
    value. Records carry renumbered setting / GUI / element ids, so bytes are not compared here: every area checks the
    elements it writes (what the record shows, which setting it belongs to) and curates the ones the alignment misses."""
    global _ELEM_ALIGN
    if e1 in ELEMENT_FIXED:
        return ELEMENT_FIXED[e1][0]
    if _ELEM_ALIGN is None:
        _ELEM_ALIGN = _elem_align()
    e2 = _ELEM_ALIGN.get(e1)
    if e2 is None:
        raise Unmapped(f"element {e1}: not aligned")
    r1, r2 = ETAB1[e1], ETAB2[e2]
    if r1 >> 24 != 0x6F or r2 >> 24 != 0x6F:
        if r1 != r2:
            raise Unmapped(f"element {e1}: raw slot {r1:#x}, E-P2 {e2} holds {r2:#x}")
        return e2
    if P1.at(r1, 2) != P2.at(r2, 2):
        raise Unmapped(f"element {e1}: aligned to {e2} but the record kinds differ")
    return e2


def elem_ptr(v1: int) -> int:
    """An E-P1 list pointer that element records hold (fields 10-11 of 24-B records): the pointer the same record of the
    aligned E-P2 elements holds. Every E-P1 element using it must agree (registered V); refuses otherwise."""
    element(1)
    votes: dict[int, int] = {}
    for e1, e2 in _ELEM_ALIGN.items():
        a1, a2 = ETAB1[e1], ETAB2[e2]
        if a1 >> 24 != 0x6F or a2 >> 24 != 0x6F:
            continue
        for k in range(64):
            r1 = P1.at(a1 + 24 * k, 24)
            if r1 == bytes(24):
                break
            if struct.unpack_from("<I", r1, 20)[0] == v1:
                r2 = P2.at(a2 + 24 * k, 24)
                if r2[:2] == r1[:2]:
                    v2 = struct.unpack_from("<I", r2, 20)[0]
                    votes[v2] = votes.get(v2, 0) + 1
    if len(votes) != 1:
        raise Unmapped(f"list pointer {v1:#x}: E-P2 answers {votes}")
    (v2, n), = votes.items()
    return addr(v1, v2, "V" if n >= 2 else "I", f"list pointer held by {n} aligned element record(s)")


def element_fixed(e1: int, e2: int, how: str) -> int:
    old = ELEMENT_FIXED.get(e1)
    if old and old[0] != e2:
        raise Refused(f"element {e1}: two answers {old[0]} and {e2}")
    ELEMENT_FIXED[e1] = (e2, how)
    return e2


def gui(g1: int) -> int:
    """E-P1 GUI id of an English text (GUI = text + 56 on the E-P1, text + 58 on the E-P2: 303 of 310 aligned text
    elements agree) -> E-P2 GUI id. Image GUI ids are not covered here."""
    if 56 <= g1 < 56 + 676:
        return text(g1 - 56) + 58
    raise Unmapped(f"GUI {g1}: not a text GUI id")


IMG_BASE = 0xAFC84320                       # block-1 load address of the image records, both bodies (E-P2 found 2026-12-23)
IMG_TABLE = (0xAFC8A8EC, 0xAFCA7A94)        # image table, 8 B per id (small, large record pointer), first id IMG_FIRST
IMG_FIRST = (730, 749)                      # id classes: E-P1 0x6F52BEEA (730-1563), E-P2 0x6F555FB3 (749-1480)
IMG_END = (1564, 1481)


def _pixels(b: bytes, do: int) -> bytes:
    """The decoded pixels of a type-0 picture (header u32 (h-1) | (w-1) << 12 | 1 << 24, then nibbles colour << 2 |
    run - 1, low nibble first, research_notes/E-P1 aspect ratios/icons.py decode); other data: its first 64 bytes."""
    hw = struct.unpack_from("<I", b, do)[0]
    if hw >> 24 != 1:
        return b"raw" + b[do:do + 64]
    h, w = (hw & 0xFFF) + 1, (hw >> 12 & 0xFFF) + 1
    px = bytearray()
    for y in b[do + 4:do + 4 + 2 * w * h]:
        for n in (y & 15, y >> 4):
            if len(px) < w * h:
                px += bytes([n >> 2]) * ((n & 3) + 1)
        if len(px) >= w * h:
            break
    return struct.pack("<HH", w, h) + bytes(px)


def image_recs(body: Body, k: int) -> list[tuple | None]:
    """Per image id (from IMG_FIRST): ((w, h, type, sha1 of the decoded pixels) small, (...) large), None when a pointer
    is not a record."""
    import hashlib
    b, out = body.blocks[1], []
    for n in range(IMG_END[k] - IMG_FIRST[k]):
        ent = struct.unpack_from("<II", b, IMG_TABLE[k] - IMG_BASE + 8 * n)
        rr = []
        for e in ent:
            ro = e - IMG_BASE
            if not 0 <= ro < len(b) - 9:
                rr = None
                break
            w, h, d, t = struct.unpack_from("<HHIB", b, ro)
            do = d - IMG_BASE
            if not 0 <= do < len(b):
                rr = None
                break
            rr.append((w, h, t, hashlib.sha1(_pixels(b, do)).hexdigest()))
        out.append(tuple(rr) if rr else None)
    return out


_IMG: dict[int, list[int]] | None = None
IMAGE_FIXED = {730: (749, "the first image id of each body is the blank picture (no bitmap record): 414 of 414 aligned "
                          "element records that show 730 on the E-P1 show 749 on the E-P2")}


def image(g1: int) -> int:
    """E-P1 image GUI id -> the one E-P2 image id whose small and large pictures (size, type, decoded pixels) are the
    same. Refuses an id with no or several E-P2 twins (image ids are renumbered on the E-P2, not shifted)."""
    global _IMG
    if _IMG is None:
        r1, r2 = image_recs(P1, 0), image_recs(P2, 1)
        idx: dict = {}
        for n, x in enumerate(r2):
            if x:
                idx.setdefault(x, []).append(IMG_FIRST[1] + n)
        _IMG = {IMG_FIRST[0] + n: idx.get(x, []) for n, x in enumerate(r1) if x}
    if g1 in IMAGE_FIXED:
        return IMAGE_FIXED[g1][0]
    hits = _IMG.get(g1, [])
    if len(hits) != 1:
        raise Unmapped(f"image GUI {g1}: {len(hits)} E-P2 images with the same bitmaps ({hits[:4]})")
    return hits[0]


def gui_any(g1: int) -> int:
    """A GUI id of either class: text (87-729 on the E-P1) by text(), image (730-1563) by image()."""
    if 87 <= g1 < 730:
        return gui(g1)
    if IMG_FIRST[0] <= g1 < IMG_END[0]:
        return image(g1)
    raise Unmapped(f"GUI {g1}: class not handled")


def drawing(d1: int) -> int:
    """E-P1 drawing number (field 1 of a kind-21 element record, {21, drawing}: a composed frame, not a picture) -> E-P2 number: the one
    every aligned element pair with that drawing in the same record shows. Drawings have their own numbering, so gui_any() must never
    see one: it took E-P1 drawing 1090 for image 1090, whose bitmap twin is E-P2 image 1048 (camera finding 2026-12-26, #134)."""
    element(1)
    votes: dict[int, int] = {}
    for e1, e2 in _ELEM_ALIGN.items():
        a1, a2 = ETAB1[e1], ETAB2[e2]
        if a1 >> 24 != 0x6F or a2 >> 24 != 0x6F:
            continue
        for k in range(24):
            r1, r2 = P1.at(a1 + 24 * k, 24), P2.at(a2 + 24 * k, 24)
            if r1 == bytes(24) or r2 == bytes(24):
                break
            if r1[:4] == struct.pack("<HH", 21, d1) and r2[:2] == r1[:2]:
                v = struct.unpack_from("<H", r2, 2)[0]
                votes[v] = votes.get(v, 0) + 1
    if len(votes) != 1:
        raise Unmapped(f"drawing {d1}: E-P2 answers {votes}")
    return next(iter(votes))


def texts(body: Body, k: int, n: int) -> list[str | None]:
    """English text records of block 1 (text id -> string, None when the entry holds no record pointer)."""
    b1, out = body.blocks[1], []
    for t in range(n):
        ptr = struct.unpack_from("<I", b1, TEXT_TABLE[k] + 16 * t)[0]
        if ptr >> 24 != 0xAF or not 0 <= ptr - TEXT_C[k] < len(b1) - 4 or b1[ptr - TEXT_C[k] + 2] != 1:
            out.append(None)
            continue
        s, j = b1[ptr - TEXT_C[k] + 4:ptr - TEXT_C[k] + 204], 0
        while j + 1 < len(s) and s[j:j + 2] != b"\0\0":
            j += 2
        out.append(s[:j].decode("utf-16-le", "replace"))
    return out


TEXTS1, TEXTS2 = texts(P1, 0, 700), texts(P2, 1, 800)
TEXT_FIXED: dict[int, tuple[int, str]] = {}
_TEXT_ALIGN: dict[int, int] | None = None


def text(t1: int) -> int:
    """E-P1 English text id -> E-P2 id: difflib alignment of the two id-ordered string lists, accepted only when the strings
    are equal; else the one E-P2 text with that string. A record-less id (no string) is refused."""
    global _TEXT_ALIGN
    if t1 in TEXT_FIXED:
        return TEXT_FIXED[t1][0]
    if _TEXT_ALIGN is None:
        import difflib
        sm = difflib.SequenceMatcher(None, TEXTS1, TEXTS2, autojunk=False)
        _TEXT_ALIGN = {b.a + k: b.b + k for b in sm.get_matching_blocks() for k in range(b.size)}
    s = TEXTS1[t1]
    if s is None:
        raise Unmapped(f"text {t1}: no record")
    t2 = _TEXT_ALIGN.get(t1)
    if t2 is not None and TEXTS2[t2] == s:
        return t2
    hits = [k for k, v in enumerate(TEXTS2) if v == s]
    if len(hits) != 1:
        raise Unmapped(f"text {t1} {s!r}: not aligned, {len(hits)} E-P2 texts with that string")
    return hits[0]


def text_record(body: Body, k: int, t: int) -> int:
    """Block-1 offset of the record of English text t."""
    return struct.unpack_from("<I", body.blocks[1], TEXT_TABLE[k] + 16 * t)[0] - TEXT_C[k]


# ---------------------------------------------------------------------------------------------------------------
# Address registry and placement

@dataclass
class Addr:
    a2: int
    conf: str          # V / I
    how: str           # evidence


ADDR: dict[int, Addr] = {}


def addr(a1: int, a2: int, conf: str, how: str) -> int:
    """Register E-P1 a1 -> E-P2 a2. Refuses a second, different answer."""
    if conf not in ("V", "I"):
        raise ValueError(conf)
    old = ADDR.get(a1)
    if old and old.a2 != a2:
        raise Refused(f"{a1:#x}: two E-P2 answers {old.a2:#x} ({old.how}) and {a2:#x} ({how})")
    if not old or (old.conf == "I" and conf == "V"):
        ADDR[a1] = Addr(a2, conf, how)
    return a2


@dataclass
class Region:
    lo1: int
    hi1: int
    lo2: int
    owner: str


PLACE: list[Region] = []


def region(lo1: int, hi1: int, lo2: int, owner: str) -> None:
    """New bytes the E-P1 build placed at [lo1, hi1) go to lo2 on the E-P2 (the whole range moves as one)."""
    for r in PLACE:
        if r.lo1 < hi1 and lo1 < r.hi1:
            raise Refused(f"placement {lo1:#x}-{hi1:#x} overlaps {r.lo1:#x}-{r.hi1:#x} ({r.owner})")
        if r.lo2 < lo2 + hi1 - lo1 and lo2 < r.lo2 + r.hi1 - r.lo1:
            raise Refused(f"E-P2 placement {lo2:#x} overlaps {r.lo2:#x} ({r.owner})")
    PLACE.append(Region(lo1, hi1, lo2, owner))


def placed(a1: int, end_ok: bool = False) -> int | None:
    for r in PLACE:
        if r.lo1 <= a1 < r.hi1 or (end_ok and a1 == r.hi1):
            return r.lo2 + a1 - r.lo1
    return None


ALIAS = 0x40000000          # 0x6Fxxxxxx (cached) <-> 0xAFxxxxxx (uncached), 0x60xxxxxx <-> 0xA0xxxxxx, 0x6E <-> 0xAE


def T(a1: int) -> int:
    """E-P1 address -> E-P2 address: a placed new blob first, then the registry. The uncached alias of either maps to the
    alias of the answer."""
    if (a1 >> 28) == 0xA:
        return T(a1 - ALIAS) + ALIAS
    p = placed(a1)
    if p is not None:
        return p
    if a1 in ADDR:
        return ADDR[a1].a2
    raise Unmapped(f"address {a1:#x}")


def conf_of(a1: int) -> str:
    if (a1 >> 28) == 0xA:
        a1 -= ALIAS
    if placed(a1) is not None:
        return "V"
    return ADDR[a1].conf if a1 in ADDR else "U"


def is_addr(v: int) -> bool:
    """Does a 32-bit value look like an address the port must translate (ROM/RAM image, RAM, their uncached aliases)?"""
    top = v >> 24
    return top in (0x6F, 0x60, 0xAF, 0xA0, 0x6E, 0xAE) and not (top == 0x6F and v >= 0x6FF00000)


# ---------------------------------------------------------------------------------------------------------------
# Code relocation

_NUM = re.compile(r"(?<![\w])(-?(?:0x[0-9a-f]+|\d+))")
_BRANCH = re.compile(r"^(call|calls|jmp|b[a-z]+|bra|l[a-z]+)\s+0x([0-9a-f]+)")
_CALLFORM = re.compile(r"^call\s+0x([0-9a-f]+),(\[[^\]]*\]),(\d+)")


def nums(t: str) -> list[int]:
    return [int(x, 0) & 0xFFFFFFFF for x in _NUM.findall(t.split(None, 1)[1] if " " in t else "")]


def call_forms(body: Body, target: int) -> set[tuple[str, int]]:
    """(register list, frame) of every `call` in the body's block 0 that lands on target."""
    out = set()
    for c in addrmap.callers(body.img, target):
        ins = body.dis(c, 8)
        if ins and ins[0][0] == c:
            m = _CALLFORM.match(ins[0][2])
            if m:
                out.add((m.group(2), int(m.group(3))))
    return out


_FORMS: dict[int, set] = {}


def form2(target: int) -> set[tuple[str, int]]:
    if target not in _FORMS:
        _FORMS[target] = call_forms(P2, target)
    return _FORMS[target]


@dataclass
class Fix:
    """A deliberate change of one instruction of a relocated blob: E-P1 text it must have, the E-P2 bytes, the E-P2 text
    objdump must print for them, and why."""
    text1: str
    new: bytes
    text2: str
    why: str


def _patch_field(ins: bytes, old: int, new: int, size: int, signed: bool) -> bytes:
    fmt = {(4, True): "<i", (4, False): "<I", (2, True): "<h", (1, True): "<b"}[(size, signed)]
    ob, nb = struct.pack(fmt, old if signed else old & 0xFFFFFFFF), struct.pack(fmt, new)
    k = ins.find(ob, 1)
    if k < 0 or ins.find(ob, k + 1) >= 0:
        raise Refused(f"field {ob.hex()} not found once in {ins.hex()}")
    return ins[:k] + nb + ins[k + len(ob):]


def _rel_size(ins: bytes) -> tuple[int, bool]:
    op = ins[0]
    if op in (0xDD, 0xDC) or ins[:2] == b"\xfc\xff":
        return 4, True
    if op in (0xCD, 0xCC):
        return 2, True
    return 1, True


def _apply_fix(ad: int, b: bytes, t: str, f: Fix) -> bytes:
    """A deliberate instruction change: the E-P1 instruction must be f.text1 and the new bytes the same length."""
    if t != f.text1:
        raise Refused(f"fix at {ad:#x}: E-P1 text is {t!r}, not {f.text1!r}")
    if len(f.new) != len(b):
        raise Refused(f"fix at {ad:#x}: length {len(f.new)} != {len(b)}")
    return f.new


def _reloc_branch(ad: int, b: bytes, t: str, m, a1: int, a2: int, lo: int, hi: int,
                  ev: list[str]) -> tuple[bytes, dict[int, int]]:
    """A pc-relative branch / call: the target inside [lo, hi) moves with the blob, any other goes through T; a call
    must use a register list and frame the E-P2 callers of the target use."""
    tgt1 = int(m.group(2), 16)
    inside = lo <= tgt1 < hi
    tgt2 = a2 + (tgt1 - a1) if inside else T(tgt1)
    if not inside:
        ev.append(f"{ad:#x} {m.group(1)} {tgt1:#x} -> {tgt2:#x} ({conf_of(tgt1)})")
    nb = bytes(b)
    if tgt2 - (a2 + ad - a1) != tgt1 - ad:
        size, sg = _rel_size(b)
        nb = _patch_field(nb, tgt1 - ad, tgt2 - (a2 + ad - a1), size, sg)
    cm = _CALLFORM.match(t)
    if cm and not inside:
        fm = (cm.group(2), int(cm.group(3)))
        if form2(tgt2) and fm not in form2(tgt2):
            raise Refused(f"{ad:#x} {t}: E-P2 callers of {tgt2:#x} use {sorted(form2(tgt2))}, not {fm}")
    return nb, {tgt1: tgt2}


def _reloc_operands(ad: int, b: bytes, t: str, a1: int, a2: int, lo: int, hi: int,
                    ev: list[str]) -> tuple[bytes, dict[int, int]]:
    """Address operands: into the blob (or its uncached alias) move with it, others go through T."""
    nb, mapping = bytes(b), {}
    for v in nums(t):
        if not is_addr(v) or v in mapping:
            continue
        v2 = v + a2 - a1 if (lo <= v < hi or lo <= v - ALIAS < hi) else T(v)
        mapping[v] = v2
        if v2 != v:
            nb = _patch_field(nb, v, v2, 4, False)
            ev.append(f"{ad:#x} {t}: {v:#x} -> {v2:#x} ({conf_of(v)})")
    return nb, mapping


def _reloc_verify(out: bytes, a2: int, want: list) -> None:
    """Decode the relocated blob at its E-P2 address: same count, fixed instructions as stated, every other instruction
    the E-P1 one with exactly its mapped numbers changed."""
    ins2 = disasm(out, a2, a2, a2 + len(out))
    if len(ins2) != len(want) or sum(len(b) for _, b, _ in ins2) != len(out):
        raise Refused(f"{a2:#x}: relocated blob decodes to a different instruction count")
    for (ad2, _b, t2), w in zip(ins2, want):
        if w[0] == "text":
            if t2 != w[1]:
                raise Refused(f"{ad2:#x}: fixed instruction decodes as {t2!r}, not {w[1]!r}")
            continue
        _, t1, mp = w
        if t1.split()[0] != t2.split()[0] or [mp.get(v, v) for v in nums(t1)] != nums(t2):
            raise Refused(f"{ad2:#x}: {t1!r} relocated to {t2!r}")


def reloc(a1: int, code1: bytes, a2: int, fixes: dict[int, Fix] | None = None,
          inside: tuple[int, int] | None = None) -> tuple[bytes, list[str]]:
    """Relocate the code blob code1 (E-P1 address a1) to E-P2 address a2. Every pc-relative target outside `inside`
    (default the blob) and every address operand goes through T; `fixes` replace whole instructions. Calls to stock code
    must use a register list and frame that E-P2 callers of the target use. Returns (bytes, evidence lines); raises
    Unmapped / Refused."""
    fixes = dict(fixes or {})
    lo, hi = inside or (a1, a1 + len(code1))
    ins1 = disasm(code1, a1, a1, a1 + len(code1))
    if sum(len(b) for _, b, _ in ins1) != len(code1) or (ins1 and ins1[0][0] != a1):
        raise Refused(f"{a1:#x}: blob does not decode as whole instructions")
    out, want, ev = bytearray(), [], []
    for ad, b, t in ins1:
        if ad in fixes:
            f = fixes.pop(ad)
            out += _apply_fix(ad, b, t, f)
            want.append(("text", f.text2))
            ev.append(f"{ad:#x} {t} -> {f.text2}: {f.why}")
            continue
        m = _BRANCH.match(t)
        nb, mapping = (_reloc_branch(ad, b, t, m, a1, a2, lo, hi, ev) if m
                       else _reloc_operands(ad, b, t, a1, a2, lo, hi, ev))
        out += nb
        want.append(("map", t, mapping))
    if fixes:
        raise Refused(f"fixes not applied: {[hex(k) for k in fixes]}")
    _reloc_verify(bytes(out), a2, want)
    return bytes(out), ev


TB = ROOT / "build" / "toolchain" / "bin"


def asm1(text_: str, at: int = 0) -> bytes:
    """Assemble one instruction (no pc-relative operand) with mn10300-elf-as; for Fix.new."""
    CACHE.mkdir(parents=True, exist_ok=True)
    s, o, b = CACHE / "a.s", CACHE / "a.o", CACHE / "a.bin"
    s.write_text(f"\t.text\n\t{text_}\n")
    subprocess.run([TB / "mn10300-elf-as", "-o", o, s], check=True)
    subprocess.run([TB / "mn10300-elf-objcopy", "-O", "binary", "-j", ".text", o, b], check=True)
    return b.read_bytes()


def fix(text1: str, text2: str, why: str, new: bytes | None = None) -> Fix:
    return Fix(text1, new if new is not None else asm1(text2), text2, why)


# ---------------------------------------------------------------------------------------------------------------
# Data translation

def xwords(data: bytes, a1: int, a2: int, ids: dict[int, tuple[str, int]] | None = None,
           keep: set[int] | None = None) -> tuple[bytes, list[str]]:
    """Translate a data blob: every aligned u32 that looks like an address goes through T (a pointer into the blob itself
    moves with it), every entry of ids {byte offset: (kind, width)} goes through the id map of that kind ('setting',
    'element', 'text'), offsets in keep stay as they are. Refuses an address-looking word it cannot translate."""
    out, ev = bytearray(data), []
    ids, keep = ids or {}, keep or set()
    for k in range(0, len(data) - 3):
        if (a1 + k) % 4 or k in keep or any(k <= o < k + 4 for o in ids):
            continue
        v = struct.unpack_from("<I", data, k)[0]
        if is_addr(v):
            if a1 <= v <= a1 + len(data) or a1 <= v - ALIAS <= a1 + len(data):
                v2 = v + a2 - a1
            else:
                v2 = T(v)
            if v2 != v:
                struct.pack_into("<I", out, k, v2)
                ev.append(f"+{k:#x} {v:#x} -> {v2:#x} ({conf_of(v) if not a1 <= v <= a1 + len(data) else 'blob'})")
    for o, (kind, w) in sorted(ids.items()):
        fmt = "<H" if w == 2 else "<I"
        v = struct.unpack_from(fmt, data, o)[0]
        v2 = {"setting": setting, "element": element, "text": text}[kind](v)
        struct.pack_into(fmt, out, o, v2)
        if v2 != v:
            ev.append(f"+{o:#x} {kind} {v} -> {v2}")
    return bytes(out), ev


# ---------------------------------------------------------------------------------------------------------------
# Ports (one per E-P1 op) and E-P2 ops

@dataclass
class Port:
    i: int                      # OPS1 index (an area's op name is resolved by __post_init__)
    block: int
    a2: int | None              # E-P2 address (block 0) or block offset (block 1+); None = dropped
    new: bytes = b""
    conf: str = "V"
    how: str = ""
    evidence: list[str] = field(default_factory=list)
    parts: list[dict] | None = None     # E-P2 copy/hex pieces of `new`, when the E-P1 op used parts
    resolved: bool = False

    def __post_init__(self):
        if not self.resolved:
            self.i, self.resolved = ix(self.i), True

    @property
    def off(self) -> int:
        return self.a2 - BASE2 if self.block == 0 else self.a2


def same(i: int, a2: int, conf: str, how: str) -> Port:
    """A patch whose E-P2 site holds exactly the E-P1 stock bytes: the new bytes are the E-P1 ones."""
    o = op1(i)
    s2 = P2.blocks[o.block][(a2 - BASE2 if o.block == 0 else a2):][:o.n]
    if s2 != o.stock:
        raise Refused(f"op {i}: E-P2 {a2:#x} holds {s2.hex()[:40]}, not the E-P1 stock {o.stock.hex()[:40]}")
    return Port(i, o.block, a2, o.new, conf, how)


def code(i: int, conf: str, how: str, fixes: dict[int, Fix] | None = None, a2: int | None = None,
         length: int | None = None) -> Port:
    """A new code blob relocated to its placement. length cuts the blob (dead code after it is not ported)."""
    o = op1(i)
    a2 = a2 if a2 is not None else placed(o.a1)
    n = length or o.n
    new2, ev = reloc(o.a1, o.new[:n], a2, fixes)
    return Port(i, 0, a2, new2, conf, how, ev)


def data(i: int, conf: str, how: str, ids: dict | None = None, keep: set[int] | None = None,
         a2: int | None = None) -> Port:
    o = op1(i)
    a2 = a2 if a2 is not None else placed(o.a1)
    if a2 is None:
        raise Unmapped(f"op {i}: no placement for {o.a1:#x}")
    new2, ev = xwords(o.new, o.a1, a2, ids, keep)
    return Port(i, o.block, a2, new2, conf, how, ev)


def site(i: int, a2: int, new2: bytes, conf: str, how: str, counterpart: str = "") -> Port:
    """A patch of E-P2 stock bytes at a2 with new2. counterpart: why the E-P2 stock bytes are the counterpart of the E-P1
    stock bytes (required when they differ)."""
    o = op1(i)
    s2 = P2.blocks[o.block][(a2 - BASE2 if o.block == 0 else a2):][:len(new2)]
    if s2 != o.stock[:len(new2)] and not counterpart:
        raise Refused(f"op {i}: E-P2 stock {s2.hex()[:40]} differs from E-P1 {o.stock.hex()[:40]}; say why it is the counterpart")
    return Port(i, o.block, a2, new2, conf, how, [counterpart] if counterpart else [])


def drop(i: int, why: str) -> Port:
    return Port(i, op1(i).block, None, b"", "-", why)


def emit(p: Port) -> dict:
    """The E-P2 op of a Port: expect from the E-P2 stock (expect_sha256 where the E-P1 op used it), the note of the E-P1 op
    with the E-P2 address and how it was found."""
    o = OPS1[p.i]
    code_ = P2.blocks[p.block]
    stock2 = code_[p.off:p.off + len(p.new)]
    if len(stock2) != len(p.new):
        raise Refused(f"op {p.i}: E-P2 op runs past block {p.block}")
    note = o.get("note", "")
    where = f"E-P2 {p.a2:#x}" if p.block == 0 else f"E-P2 block {p.block} {p.a2:#x}"
    out = {"block": p.block, "offset": hex(p.off)}
    if "expect" in o:
        out["expect"] = stock2.hex()
    else:
        out["expect_sha256"] = hashlib.sha256(stock2).hexdigest()
    if p.parts is not None:
        out["parts"] = p.parts
    else:
        out["new"] = p.new.hex()
    src = "E-P2 only" if p.i in EP2_ONLY.values() else f"E-P1 op {p.i}"
    out["note"] = f"[{src}, {where}, {p.conf}: {p.how}] {note}"
    return out


def code_site(i: int, a2: int, conf: str, how: str, counterpart: str = "", fixes: dict[int, Fix] | None = None) -> Port:
    """A patch of stock code whose new bytes are instructions (a jmp / call to a stub, a changed branch): relocate the E-P1
    new bytes to a2. The E-P2 stock bytes must equal the E-P1 ones once moved operands are masked (addrmap.masked), or
    `counterpart` says why they are the counterpart."""
    o = op1(i)
    new2, ev = reloc(o.a1, o.new, a2, fixes, inside=(o.a1, o.a1))
    s1, s2 = o.stock, P2.at(a2, o.n)
    if not counterpart and not masked_same(o.a1, a2, o.n):
        raise Refused(f"op {i}: E-P2 {a2:#x} {s2.hex()} is not the E-P1 {s1.hex()} with operands masked; say why")
    return Port(i, 0, a2, new2, conf, how, ev + ([counterpart] if counterpart else []))


def masked_same(a1: int, a2: int, n: int) -> bool:
    """E-P1 stock [a1, a1+n) and E-P2 stock [a2, a2+n) are the same instructions with operands a rebuild moves masked."""
    return addrmap.Mapper(P1.img, P2.img, PAIRS, None).masked_equal(a1, a2, n)


def _shape(t: str) -> tuple[str, list[int], list[int]]:
    """Mnemonic, the numbers that must agree, the numbers that are addresses (branch targets, address operands)."""
    m = _BRANCH.match(t)
    if m:
        rest = [v for v in nums(t)[1:]]
        return m.group(1), rest, [int(m.group(2), 16)]
    ns = nums(t)
    return t.split()[0], [v for v in ns if not is_addr(v)], [v for v in ns if is_addr(v)]


def twin(a1: int, a2: int, n: int, body1: Body | None = None) -> tuple[int, list[tuple[int, int]]]:
    """E-P1 code [a1, a1+n) and E-P2 code from a2 are the same instructions: same count, mnemonics and non-address
    operands; branch targets and address operands may differ. Returns (E-P2 end, [(E-P1 address, E-P2 address)] of every
    differing target/operand pair, instruction starts included). Refuses anything else."""
    ins1 = (body1 or P1).dis(a1, n)
    if not ins1 or ins1[0][0] != a1 or sum(len(b) for _, b, _ in ins1) != n:
        raise Refused(f"{a1:#x}+{n}: not whole instructions")
    ins2 = P2.dis(a2, n + 16)[:len(ins1)]
    if len(ins2) != len(ins1) or ins2[0][0] != a2:
        raise Refused(f"E-P2 {a2:#x}: does not decode as {len(ins1)} instructions")
    pairs = []
    for (x1, _b1, t1), (x2, _b2, t2) in zip(ins1, ins2):
        m1, k1, ad1 = _shape(t1)
        m2, k2, ad2 = _shape(t2)
        if m1 != m2 or k1 != k2 or len(ad1) != len(ad2):
            raise Refused(f"{x1:#x} {t1!r} vs E-P2 {x2:#x} {t2!r}")
        pairs += [(x1, x2)] + list(zip(ad1, ad2))
    return ins2[-1][0] + len(ins2[-1][1]), pairs


def find2(a1: int, n: int, body1: Body | None = None) -> list[int]:
    """E-P2 addresses where the E-P1 instructions [a1, a1+n) occur with every operand of 3+ byte instructions and every
    8-bit branch displacement masked (addrmap.pattern plus rel8). Method M1 of #127 with branches loosened."""
    run = [b for _, b, _ in (body1 or P1).dis(a1, n)]
    pat = b""
    for x in run:
        for i in range(len(x)):
            rel8 = i == 1 and len(x) == 2 and (0xC0 <= x[0] <= 0xCA)
            pat += b"." if addrmap.masked(x, i) or rel8 else re.escape(bytes([x[i]]))
    return [BASE2 + m.start() for m in re.finditer(pat, P2.b0, re.S)]


def located(a1: int, n: int, a2: int, how: str, body1: Body | None = None) -> int:
    """a2 is the E-P2 counterpart of E-P1 code [a1, a1+n) by two methods: the loosened masked run occurs exactly once
    on the E-P2 (find2), at a2, and twin() matches the instructions. Registers a1 -> a2 and every differing target pair
    the match yields (each V by the same evidence). how names a2's other evidence (pair map, caller, ...)."""
    hits = find2(a1, n, body1)
    if hits != [a2]:
        raise Refused(f"{a1:#x}+{n}: masked run hits {[hex(h) for h in hits[:6]]}, not only {a2:#x}")
    _, pairs = twin(a1, a2, n, body1)
    for x1, x2 in pairs:
        if x1 >> 28 == 0xA and x2 >> 28 == 0xA:
            x1, x2 = x1 - ALIAS, x2 - ALIAS
        addr(x1, x2, "V", f"twin of {a1:#x}+{n} at {a2:#x} (unique masked run; {how})")
    return a2


_MAPPER = None


def mapper() -> addrmap.Mapper:
    """The #127 mapper over the two stock images (anchors cached in build/ep2-port/anchors.pkl; about 2 min to build)."""
    global _MAPPER
    if _MAPPER is None:
        f = CACHE / "anchors.pkl"
        if f.exists():
            an = pickle.loads(f.read_bytes())
        else:
            an = addrmap.Anchors(P1.img, P2.img)
            CACHE.mkdir(parents=True, exist_ok=True)
            f.write_bytes(pickle.dumps(an))
        _MAPPER = addrmap.Mapper(P1.img, P2.img, PAIRS, an)
    return _MAPPER


# ---------------------------------------------------------------------------------------------------------------
# Placement of the new blobs (#127 s6.3 sub-ranges; D2: the two blobs at 0x6F1B4000 / 0x6F1B4100 move out of #85's claim)

def setup_placement() -> None:
    PLACE.clear()
    # pocket A: identical addresses on the E-P2 (all 0xFF in the E-P2 stock, checked in check_free), except D2
    region(0x6F1B1A00, 0x6F1B4000, 0x6F1B1A00, "pocket A")
    region(0x6F1B4000, 0x6F1B4080, 0x6F33C300, "film: per-slot settings stub (D2)")
    region(0x6F1B4100, 0x6F1B4210, 0x6F33C380, "film: per-slot table (D2)")
    region(0x6F1B4210, 0x6F1B6200, 0x6F1B4210, "pocket A")
    # pocket B (the E-P1 pocket is stock on the E-P2): one block per feature, low 4 address bits kept
    region(0x6F32E3B0, 0x6F32FF70, 0x6F338500, "peaking/zebra: fdmf2 code + screen 5 state table")
    region(0x6F3300A0, 0x6F3304D0, 0x6F33A0C0, "peaking/zebra: stage-B menu row data, predicate list")
    region(0x6F33B800, 0x6F33BF90, 0x6F33A500, "peaking/zebra: screen-aids menu data")
    # route A menu data (E-P1 0x6F330600) and the burst block (0x6F333800) are rebuilt from E-P2 tables, larger than
    # the E-P1 blobs: area_film places them at 0x6F33B100 and 0x6F33E000 and registers their starts
    # Fn (#133): area_fn.py places its own blobs in 0x6F343000-0x6F343B3F and R / H / SK at 0x6F1B4900 (pocket A)
    region(0x6F33A000, 0x6F33A0A0, 0x6F33DD00, "film name EXIF")
    region(0x6F33A170, 0x6F33A290, 0x6F33DDA0, "aspect: LC strip element, LV rectangle record")
    region(0x6F33B000, 0x6F33B090, 0x6F33DEC0, "aspect: value / icon lists")


# E-P2 ranges new bytes may use (#127 s6.3 pocket A sub-ranges widened to the clean run; pocket B 0x6F338500 up to
# #85's claim 0x6F340400, i.e. with the s6.3 headroom 0x6F33E000-0x6F3403FF, which the rebuilt burst block uses)
ALLOWED2 = [(0x6F1B1A00, 0x6F1B6200), (0x6F338500, 0x6F340400), (0x6F343000, 0x6F346000)]
# 0x6F343000-0x6F345FFF: the 2.7 additions (Fn block 0x6F343000-0x6F343FFF, aspect icons 0x6F344000-0x6F344FFF), above
# #85's shared image 0x6F340400-0x6F3427FF and its RAM 0xAF342C00-0xAF342DFF (#127 s0.2)


# ---------------------------------------------------------------------------------------------------------------
# Whole build

AREAS = ["area_base", "area_is", "area_exif", "area_film", "area_fn", "area_aspect", "area_sa"]


def collect(areas: list[str] | None = None) -> list[Port]:
    """Every area's Ports. The whole build (no `areas`) must port each E-P1 2.7 op exactly once and no replaced xpn21 op;
    a single-feature build may use replaced xpn21 ops (its own version marker, for instance). Refuses an op ported twice."""
    setup_placement()
    import importlib
    sys.path.insert(0, str(HERE))
    ports: list[Port] = []
    for name in areas or AREAS:
        try:
            mod = importlib.import_module(name)
        except ModuleNotFoundError as e:
            raise Refused(f"area {name} is not written ({e})") from e
        ports += mod.ports()
    seen: dict[int, int] = {}
    for p in ports:
        seen[p.i] = seen.get(p.i, 0) + 1
    twice = [i for i, k in seen.items() if k > 1]
    if twice:
        raise Refused(f"E-P1 ops ported twice: {twice}")
    if not areas:
        missing = [i for i in range(N27) if i not in seen]
        extra = [i for i in seen if i >= N27 and i not in EP2_ONLY.values()]
        if missing or extra:
            raise Refused(f"E-P1 2.7 ops not ported: {missing[:20]} ({len(missing)}); replaced xpn21 ops used: {extra}")
    return sorted(ports, key=lambda p: p.i)


def check_free(ports: list[Port]) -> list[str]:
    """New bytes over 0xFF E-P2 stock lie in ALLOWED2, and no E-P2 stock instruction or aligned word points into them."""
    bad, spans = [], []
    for p in ports:
        if p.a2 is None or p.block != 0:
            continue
        o = op1(K(p.i))
        if o.free:
            if set(P2.at(p.a2, len(p.new))) != {0xFF}:
                bad.append(f"op {p.i}: E-P2 {p.a2:#x} is not free (0xFF)")
            if not any(lo <= p.a2 and p.a2 + len(p.new) <= hi for lo, hi in ALLOWED2):
                bad.append(f"op {p.i}: E-P2 {p.a2:#x}+{len(p.new)} outside the allowed ranges")
            spans.append((p.a2, p.a2 + len(p.new)))
    refs = stock_refs_into(spans)
    bad += [f"E-P2 stock {src:#x} refers to {dst:#x} inside new bytes" for src, dst in refs
            if (src, dst) not in NOT_REFS]
    return bad


NOT_REFS: dict[tuple[int, int], str] = {}      # (source, target) hits of stock_refs_into read and found not to be references


def not_ref(src: int, dst: int, why: str) -> None:
    NOT_REFS[(src, dst)] = why


def stock_refs_into(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """(source, target) of every E-P2 stock cd/dd/cc/dc target or aligned u32 word (cached or 0xAF alias) inside spans.
    Data decoded as code can hit; each hit is reported, none is expected."""
    c, b, out = P2.b0, BASE2, []

    def inside(t: int) -> bool:
        return any(lo <= t < hi for lo, hi in spans)

    for m in re.finditer(rb"[\xcc\xcd\xdc\xdd]", c[:-5]):
        o = m.start()
        rel = struct.unpack_from("<h" if c[o] in (0xCC, 0xCD) else "<i", c, o + 1)[0]
        if inside(b + o + rel) and not inside(b + o):
            out.append((b + o, b + o + rel))
    for start in (0, 2):
        for k, (w,) in enumerate(struct.iter_unpack("<I", c[start:len(c) - (len(c) - start) % 4])):
            if (w >> 24) in (0x6F, 0xAF) and (inside(w) or inside(w - ALIAS)) and not inside(b + start + 4 * k):
                out.append((b + start + 4 * k, w))
    return out


def build_spec(ports: list[Port], name: str, areas: list[str] | None) -> dict:
    ops2 = [emit(p) for p in ports if p.a2 is not None]
    dropped = [p for p in ports if p.a2 is None]
    desc = (f"E-P2 1.3 port of E-P1 2.7 (e-p1-v27-overlays14), areas {', '.join(areas or AREAS)}: "
            f"{len(ops2)} ops from {len(ports)} E-P1 ops by research_notes/E-P2 port/port_ep2.py; {len(dropped)} E-P1 ops "
            "left out with their reason in the porter. Not camera-tested.")
    return {"name": name, "description": desc, "stock": STOCK2, "stock_sha256": SHA2, "ops": ops2}


def main(argv: list[str]) -> int:
    def arg(k, d=None):
        return argv[argv.index(k) + 1] if k in argv else d
    areas = arg("--areas").split(",") if "--areas" in argv else None
    ports = collect(areas)
    spec = build_spec(ports, arg("--name", "e-p2-v27-port"), areas)
    bad = check_free(ports)
    stock = (ROOT / "firmware" / STOCK2).read_bytes()
    patched, edits = make.apply(stock, spec["ops"])
    bad += make.verify(stock, patched, edits)
    for p in ports:
        print(f"op {p.i:3d} -> {('E-P2 ' + hex(p.a2)) if p.a2 is not None else 'dropped':18s} {p.conf} {p.how[:90]}")
    if bad:
        print("FAILED:", *bad, sep="\n  ")
        return 1
    sha = hashlib.sha256(patched).hexdigest()
    print(f"{len(spec['ops'])} ops, {len(edits)} bytes, sha256 {sha}")
    if arg("--out") and "--check" not in argv:
        if arg("--desc"):                 # a build spec names its issue first (CLAUDE.md), then the porter's account
            spec["description"] = arg("--desc") + " " + spec["description"]
        if "--no-pin" not in argv:        # unpinned: tools/make.py then runs the E070 emulator gate on it
            spec["sha256"] = sha
        Path(arg("--out")).write_text(json.dumps(spec, indent=1) + "\n")
        print("wrote", arg("--out"))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    import port_ep2                       # one module object, shared with the area modules
    raise SystemExit(port_ep2.main(sys.argv[1:]))
