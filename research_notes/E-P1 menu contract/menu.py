"""E-P1 #89: the build-time menu contract (docs/specs/issue-89-menu-contract.md). No code in the camera: every call edits data tables of the
block-0 / block-1 image held in an `Image`; `merge_ops` turns the edits into spec ops on top of a base spec (never modifying it).

Addresses are the cached 0x6F alias; block-0 offset = address - B. A write outside the #89 claim must name its `site` (the in-place edit it is).
"""
import hashlib, struct, sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "tools/make.py").exists())      # the repo root (also from mutmut's copy)
sys.path.insert(0, str(ROOT / "research_notes/E-P1 screen aids"))
from build_sa import parts_from, piece_bytes                   # noqa: E402  (the screen-aids builder's copy-piece helpers)

B = 0x6F191420
P32 = lambda *v: struct.pack("<" + "I" * len(v), *v)
P16 = lambda *v: struct.pack("<" + "H" * len(v), *v)

# ---- the #89 claim (docs/specs/README.md "Claimed free space") and the fixed sites ----
CLAIM = (0x6F4C9000, 0x6F4D0000)
TABLE_NEW, TABLE_SLOTS = 0x6F4C9000, 5120
OP52_NEW, OP52_CAP = 0x6F4CE000, 160
ITEMS_NEW, ITEMS_CAP = 0x6F4CEA00, 255          # pairs, plus the {2000, 0} sentinel
ARENA = (0x6F4CEE00, 0x6F4D0000)                # new element records and small lists
ELEM_CELL, ELEM_COUNT = 0x6F3ECA80, 0x6F3ECA84
EMPTY = 0x6F45A2F0                              # the "no element" record every unused slot points to
OLD_END, NEW_END, END_IMM = 0x6F4BE850, 0x6F4D0000, 0x6F1BB0C3
OP52_REF, OP52_COUNT = 0x6F3633D8, 0x6F3633F3   # imm32 table address, imm8 entry count (cmp 122,d1)
ITEMS_REFS = (0x6F365C6B, 0x6F365C99)
DESC = 0x6F477924                               # screen 5 (Custom Menus): +0 n states, +8 state table, +12 / +16 row- and list-state item lists
STATE_MAP_CELL = 0x6F46EA34                     # pointer to the state map (u32 per state: tab+1 << 16 | row << 8 | 0 row / 1 list)
GROUPS = {"A": 0x6F46E898, "E": 0x6F46E960, "F": 0x6F46E984}   # 16 B {id, ptr items, n, ptr flags}; id - 2107 = tab (word 4 of a state)
TAB = {"A": 0, "E": 4, "F": 5}
TEXT_TABLE, TEXT_BASE = 0x21F914, 0xAFE5F120 - 0x1EF800        # block 1: 16 B entries, word 0 = record pointer

# ---- section 4.2: element-id allocation (ids >= 4708 are new; the table below is the only source) ----
ALLOC = [(4708, 4708, "#89", "stage 0 canary: clone of the PEAKING row"),
         (4709, 4739, "#28", "Fn picker, rows and names"),
         (4740, 4779, "#27", "Picture Mode rows"),
         (4780, 4807, "rows", "rows moved or added by #76, #77, screen aids")]
ID_LIMIT = 4808


class AllocError(Exception):
    pass


def check_id(owner: str, eid: int) -> None:
    """A2: an element id is handed out only to the owner of its range."""
    for lo, hi, who, _ in ALLOC:
        if lo <= eid <= hi:
            if who != owner:
                raise AllocError(f"element id {eid} belongs to {who}, not {owner}")
            return
    raise AllocError(f"element id {eid} is not allocated (new ids are {ALLOC[0][0]}-{ID_LIMIT - 1})")


def text_record(text: str) -> bytes:
    """{u16 n, u16 1, n x UTF-16, u16 0}: a block-1 text record (6 + 2 n bytes)."""
    return struct.pack("<2H", len(text), 1) + text.encode("utf-16-le") + b"\0\0"


class Image:
    """The post-base-ops code of block 0 and 1 plus a journal of every write (for `merge_ops`)."""

    def __init__(self, code0: bytes, code1: bytes, stock0: bytes, stock1: bytes):
        self.c = [bytearray(code0), bytearray(code1)]
        self.p = [bytes(code0), bytes(code1)]
        self.stock = [stock0, stock1]
        self.j = []                                   # (block, offset, length, note, stock source offset or None)
        self.sites = set()
        self.arena = ARENA[0]

    def rd(self, a: int, n: int, blk: int = 0) -> bytes:
        o = a - B if blk == 0 else a
        return bytes(self.c[blk][o:o + n])

    def u32(self, a: int) -> int:
        return struct.unpack("<I", self.rd(a, 4))[0]

    def u16(self, a: int) -> int:
        return struct.unpack("<H", self.rd(a, 2))[0]

    def wr(self, a: int, data: bytes, note: str, site: str | None = None, src: int | None = None, blk: int = 0) -> None:
        """Write `data`; outside the claim (block 0) the caller must say which in-place `site` it edits. `src` = stock block offset the
        bytes are copied from (the op then quotes copy pieces, not Olympus bytes)."""
        if blk == 0 and not (CLAIM[0] <= a and a + len(data) <= CLAIM[1]) and site is None:
            raise AllocError(f"write at 0x{a:08X} is outside the #89 claim and names no site")
        if site:
            self.sites.add(site)
        o = a - B if blk == 0 else a
        if self.c[blk][o:o + len(data)] == data:
            return
        self.c[blk][o:o + len(data)] = data
        self.j.append((blk, o, len(data), note, src))

    def free(self, a: int, n: int) -> bool:
        return self.rd(a, n) == b"\xff" * n and self.p[0][a - B:a - B + n] == b"\xff" * n

    def alloc(self, n: int, align: int = 2) -> int:
        """Next `n` bytes of the arena (0xFF in the base). Raises when the arena is full."""
        a = (self.arena + align - 1) // align * align
        if a + n > ARENA[1]:
            raise AllocError(f"the #89 arena (0x{ARENA[0]:08X}-0x{ARENA[1]:08X}) is full")
        if not self.free(a, n):
            raise AllocError(f"arena bytes at 0x{a:08X} are not free")
        self.arena = a + n
        return a


# ---- stage 0: the element pointer table ----

def relocate_elements(img: Image) -> int:
    """Copy the element pointer table (post-base-ops) to TABLE_NEW with 5120 slots, repoint the one reader's cell, set the count.
    Returns the number of old slots (4708)."""
    old, n = img.u32(ELEM_CELL), img.u16(ELEM_COUNT)
    body = img.rd(old, 4 * n) + P32(*[EMPTY] * (TABLE_SLOTS - n))
    img.wr(TABLE_NEW, body, "element pointer table: copy of the post-op table, new slots empty", src=old - B)
    img.wr(ELEM_CELL, P32(TABLE_NEW), "element table cell -> relocated table", site="element table cell")
    img.wr(ELEM_COUNT, P32(TABLE_SLOTS), "element count -> 5120", site="element count")
    return n


def raise_seg_a_end(img: Image) -> None:
    """The seg A copy end (M0): data up to NEW_END is loaded at run time (camera-proven by e-p1-v27-probe1)."""
    assert img.u32(END_IMM) == OLD_END, "the seg A copy end immediate is not where the memprobe found it"
    img.wr(END_IMM, P32(NEW_END), "seg A copy end 0x6F4BE850 -> 0x6F4D0000 (imm32 of mov, task uS2_2; the DMA length follows)", site="seg A copy end")


def elem_addr(img: Image, eid: int) -> int:
    return img.u32(img.u32(ELEM_CELL) + 4 * eid)


def read_element(img: Image, eid: int) -> list[bytes]:
    """The 24 B records of an element up to and including the all-zero end record."""
    a, recs = elem_addr(img, eid), []
    while len(recs) < 256:
        r = img.rd(a, 24)
        recs.append(r)
        if r == bytes(24):
            return recs
        a += 24
    raise AllocError(f"element {eid} has no end record")


def put_element(img: Image, owner: str, eid: int, recs: list[bytes], note: str = "") -> int:
    """A1/T1: write 24 B records + the zero end record in the arena, set the id's slot. Refuses an id the owner does not hold."""
    check_id(owner, eid)
    assert img.u32(ELEM_CELL) == TABLE_NEW, "relocate the element table first"
    assert all(len(r) == 24 for r in recs) and not any(r == bytes(24) for r in recs), "records are 24 B and non-zero (the end record is added)"
    body = b"".join(recs) + bytes(24)
    a = img.alloc(len(body), 4)
    img.wr(a, body, note or f"element {eid} ({owner})")
    img.wr(img.u32(ELEM_CELL) + 4 * eid, P32(a), f"element table slot {eid} -> 0x{a:08X}")
    return a


def clone_element(img: Image, owner: str, src: int, dst: int) -> int:
    """An exact copy of element `src` under the new id `dst` (records hold absolute pointers to shared data: valid as they are)."""
    return put_element(img, owner, dst, read_element(img, src)[:-1], f"element {dst}: exact clone of element {src}")


# ---- stage 1: the op-52 and item tables ----

def pairs(img: Image) -> list[tuple[int, int]]:
    """The item -> element pairs of the table the item reference points to (without the sentinel)."""
    a, out = img.u32(ITEMS_REFS[0]), []
    while True:
        item, el = img.u16(a), img.u16(a + 2)
        if item == 2000:
            return out
        out.append((item, el))
        a += 4


def relocate_tables(img: Image, extra_op52: list[bytes] = (), extra_pairs: list[tuple[int, int]] = ()) -> None:
    """Copy the op-52 table (16 B entries) and the item pair table to the claim, add entries, repoint the three readers (T4)."""
    old, n = img.u32(OP52_REF), img.rd(OP52_COUNT, 1)[0]
    assert all(len(e) == 16 for e in extra_op52)
    if n + len(extra_op52) > OP52_CAP:
        raise AllocError("op-52 copy is full")
    img.wr(OP52_NEW, img.rd(old, 16 * n) + b"".join(extra_op52), "op-52 table: copy + new entries", src=old - B)
    img.wr(OP52_REF, P32(OP52_NEW), "op-52 table reference -> copy", site="op-52 reference")
    img.wr(OP52_COUNT, bytes([n + len(extra_op52)]), f"op-52 entry count {n} -> {n + len(extra_op52)}", site="op-52 count")
    cur = pairs(img) + list(extra_pairs)
    if len(cur) > ITEMS_CAP:
        raise AllocError("item table copy is full")
    old_items = img.u32(ITEMS_REFS[0])
    img.wr(ITEMS_NEW, b"".join(P16(i, e) for i, e in cur) + P16(2000, 0), "item -> element table: copy + new pairs", src=old_items - B)
    for r in ITEMS_REFS:
        img.wr(r, P32(ITEMS_NEW), "item table reference -> copy", site="item table reference")


def set_pair(img: Image, item: int, eid: int) -> None:
    """Point the item's pair (the first match, as the camera's linear scan finds it) at element `eid`."""
    a = img.u32(ITEMS_REFS[0])
    for i, (it, _) in enumerate(pairs(img)):
        if it == item:
            img.wr(a + 4 * i + 2, P16(eid), f"item pair ({item}, .) -> element {eid}", site="item pair")
            return
    raise AllocError(f"item {item} has no pair")


# ---- groups and screen 5 states ----

def read_group(img: Image, rec: int) -> tuple[list[int], list[int]]:
    _, pi, n, pf = (img.u32(rec + 4 * k) for k in range(4))
    return [img.u16(pi + 2 * k) for k in range(n)], [img.u16(pf + 2 * k) for k in range(n)]


def set_group(img: Image, rec: int, items: list[int], flags: list[int]) -> None:
    """T5: new item and flag lists. Shorter or equal: in place; longer: new lists in the arena (the old ones sit packed against other data)."""
    assert len(items) == len(flags)
    _, pi, n, pf = (img.u32(rec + 4 * k) for k in range(4))
    if len(items) > n:
        pi, pf = img.alloc(2 * len(items)), img.alloc(2 * len(flags))
        img.wr(rec + 4, P32(pi), "group record: items pointer", site="group record")
        img.wr(rec + 12, P32(pf), "group record: flags pointer", site="group record")
    img.wr(pi, P16(*items), f"group 0x{rec:08X} items {items}", site="group list" if pi < CLAIM[0] else None)
    img.wr(pf, P16(*flags), f"group 0x{rec:08X} flags", site="group list" if pf < CLAIM[0] else None)
    img.wr(rec + 8, P32(len(items)), f"group 0x{rec:08X}: {len(items)} rows", site="group record")


class Screen:
    """Screen 5's state table, state map and item lists, read from the image. Writes go through `Image.wr` (one word at a time)."""

    def __init__(self, img: Image):
        self.img = img
        self.n = img.u32(DESC)
        self.tbl, self.smap = img.u32(DESC + 8), img.u32(STATE_MAP_CELL)
        self.p3, self.p4 = self._list(img.u32(DESC + 12)), self._list(img.u32(DESC + 16))

    def _list(self, a: int) -> dict[int, int]:
        out = {}
        while (v := self.img.u32(a)) != 2000:
            out.setdefault(v & 0xFFFF, v >> 16)         # item -> state (first entry wins, as a linear scan would)
            a += 4
        return out

    def w(self, s: int, k: int) -> int:
        return self.img.u32(self.tbl + 52 * s + 4 * k)

    def setw(self, s: int, k: int, v: int, note: str) -> None:
        self.img.wr(self.tbl + 52 * s + 4 * k, P32(v), note, site="screen 5 state table")

    def m(self, s: int) -> int:
        return self.img.u32(self.smap + 4 * s)

    def setm(self, s: int, v: int, note: str) -> None:
        self.img.wr(self.smap + 4 * s, P32(v), note, site="screen 5 state map")

    def tab_rows(self, tab: int) -> list[int]:
        """Row states of a tab (0-based), in row order."""
        rows = [s for s in range(self.n) if self.m(s) >> 16 == tab + 1 and self.m(s) & 0xFF == 0 and self.w(s, 4) == tab]   # not the tab's header state (word 4 = 0xFFFF)
        return sorted(rows, key=lambda s: self.m(s) >> 8 & 0xFF)

    def move(self, item: int, src: str, dst: str) -> None:
        """Move a row (its row state and its list state) from the end-of-chain position of tab `src` to the end of tab `dst`: relink the
        up / down words, renumber the rows of both tabs in the state map, set the state's tab word. States and item lists keep their numbers."""
        r, tsrc, tdst = self.p3[item], TAB[src], TAB[dst]
        lst = self.p4.get(item)
        if self.w(r, 4) != tsrc:
            raise AllocError(f"item {item} is in tab {self.w(r, 4)}, not {src}")
        prev, nxt = self.w(r, 0), self.w(r, 2)
        self.setw(prev, 2, nxt, f"state {prev}: next -> {nxt} (row {r} leaves tab {src})")
        self.setw(nxt, 0, prev, f"state {nxt}: prev -> {prev}")
        idx = self.m(r) >> 8 & 0xFF
        for s in range(self.n):                                    # close the gap in the source tab
            v = self.m(s)
            if v >> 16 == tsrc + 1 and v >> 8 & 0xFF > idx:
                self.setm(s, v - 0x100, f"state {s}: row number -1 (tab {src})")
        last = self.tab_rows(tdst)[-1]
        after = self.w(last, 2)
        self.setw(last, 2, r, f"state {last}: next -> {r} (row {r} joins tab {dst})")
        self.setw(r, 0, last, f"state {r}: prev -> {last}")
        self.setw(r, 2, after, f"state {r}: next -> {after}")
        self.setw(after, 0, r, f"state {after}: prev -> {r}")
        self.setw(r, 4, tdst, f"state {r}: tab {src} -> {dst}")
        new = (self.m(last) >> 8 & 0xFF) + 1
        self.setm(r, (tdst + 1) << 16 | new << 8, f"state {r}: tab {dst} row {new}")
        if lst is not None:
            self.setm(lst, (tdst + 1) << 16 | new << 8 | 1, f"list state {lst}: tab {dst} row {new}")


def move_item(img: Image, item: int, src: str, dst: str) -> None:
    """One call moves a menu row between Custom menus: group lists (T5) and screen states."""
    si, sf = read_group(img, GROUPS[src])
    di, df = read_group(img, GROUPS[dst])
    if item not in si or item in di:
        raise AllocError(f"item {item} is not (only) in group {src}")
    k = si.index(item)
    Screen(img).move(item, src, dst)
    set_group(img, GROUPS[src], si[:k] + si[k + 1:], sf[:k] + sf[k + 1:])
    set_group(img, GROUPS[dst], di + [item], df + [sf[k]])


def rename_text(img: Image, tid: int, text: str) -> None:
    """T6: replace a block-1 text in its own record. The record (6 B glyph part and text part, to the next record in the pointer table) must hold it."""
    e = TEXT_TABLE + 16 * tid
    at = struct.unpack("<I", img.rd(e, 4, 1))[0] - TEXT_BASE
    size = len(img.c[1])
    ends = {p for k in range(1500) if 0 < (p := struct.unpack("<I", img.rd(TEXT_TABLE + 16 * k, 4, 1))[0] - TEXT_BASE) < size}
    room = min(x for x in ends if x > at) - at
    rec = text_record(text)
    if len(rec) > room:
        raise AllocError(f"text {tid}: {len(rec)} B do not fit the {room} B record")
    img.wr(at, rec, f"text {tid} -> {text!r} in place ({len(rec)} of {room} B)", blk=1)


# ---- ops ----

def _hexop(blk: int, off: int, exp: bytes, new: bytes, note: str, stock: bytes, srcoff: int | None) -> dict:
    op = {"block": blk, "offset": hex(off)}
    if len(exp) <= 32:
        op["expect"] = exp.hex()
    else:
        op["expect_sha256"] = hashlib.sha256(exp).hexdigest()
    if srcoff is not None and len(new) > 32:
        parts = parts_from(new, stock[srcoff:srcoff + len(new)], srcoff)
        assert piece_bytes(parts, stock) == new
        op["parts"] = parts
    else:
        op["new"] = new.hex()
    op["note"] = note
    return op


def _repiece(op: dict, old: bytes, new: bytes, stock: bytes) -> dict:
    """The base op `op` (bytes `old` after it) with `new` bytes: pieces that stay equal keep their copy, the rest become hex."""
    if "parts" not in op:
        return dict(op, new=new.hex())
    out, at = [], 0
    for p in op["parts"]:
        n = len(bytes.fromhex(p["hex"])) if "hex" in p else p["length"]
        seg, was = new[at:at + n], old[at:at + n]
        if seg == was and "copy" in p:
            out.append(p)
        elif "hex" in p or seg == was:
            out.append({"hex": seg.hex()})
        else:
            base, i = int(p["copy"], 16), 0
            while i < n:
                j = i
                same = seg[i] == was[i]
                while j < n and (seg[j] == was[j]) == same:
                    j += 1
                out.append({"copy": hex(base + i), "length": j - i} if same and j - i >= 8 else {"hex": seg[i:j].hex()})
                i = j
        at += n
    merged = []
    for p in out:
        if merged and "hex" in p and "hex" in merged[-1]:
            merged[-1] = {"hex": merged[-1]["hex"] + p["hex"]}
        else:
            merged.append(p)
    res = dict(op, parts=merged)
    assert piece_bytes(merged, stock) == new
    return res


def merge_ops(base_ops: list[dict], img: Image) -> list[dict]:
    """The base ops (an op that my writes land in is rewritten in place, same position and `expect`) followed by new ops for the rest.
    Two ops never touch the same byte (tools/make.py refuses that), so a base op's bytes can only change by rewriting the op."""
    ops = [dict(o) for o in base_ops]
    spans = {0: [], 1: []}
    for i, o in enumerate(ops):
        n = len(bytes.fromhex(o["new"])) if "new" in o else sum(len(bytes.fromhex(p["hex"])) if "hex" in p else p["length"] for p in o["parts"])
        spans[o["block"]].append((int(o["offset"], 16), int(o["offset"], 16) + n, i))
    touched: dict[int, list[str]] = {}
    new_ops = []
    for blk in (0, 1):
        iv = []
        for b, o, n, note, src in sorted((x for x in img.j if x[0] == blk), key=lambda x: x[1]):
            if iv and o < iv[-1][1]:
                iv[-1][1] = max(iv[-1][1], o + n)
                iv[-1][2].append(note)
                if iv[-1][3] is None and src is not None:
                    iv[-1][3] = src - (o - iv[-1][0])         # the stock offset that lines up with the interval start
            else:
                iv.append([o, o + n, [note], src])
        for s, e, notes, src in iv:
            cuts = sorted({s, e} | {x for a, b, _ in spans[blk] for x in (a, b) if s < x < e})
            for a, b in zip(cuts, cuts[1:]):
                owner = next((i for lo, hi, i in spans[blk] if lo <= a and b <= hi), None)
                if owner is not None:
                    touched.setdefault(owner, []).extend(notes)
                else:
                    exp, new = img.p[blk][a:b], bytes(img.c[blk][a:b])
                    srcoff = src + (a - s) if src is not None else None
                    new_ops.append(_hexop(blk, a, exp, new, "#89: " + "; ".join(dict.fromkeys(notes)), img.stock[blk], srcoff))
    for i, notes in touched.items():
        o = ops[i]
        lo = int(o["offset"], 16)
        hi = next(h for a, h, k in spans[o["block"]] if k == i)
        ops[i] = _repiece(o, img.p[o["block"]][lo:hi], bytes(img.c[o["block"]][lo:hi]), img.stock[o["block"]])
        ops[i]["note"] = o["note"] + " | #89: " + "; ".join(dict.fromkeys(notes))
    return ops + new_ops
