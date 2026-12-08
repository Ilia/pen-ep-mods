"""Build table.json: every stock address, cell, id and hook site the E-P1 2.6 release (builds/e-p1-v26.json) uses, mapped
to the E-P2 (E070 fw 1.3) with method and confidence. Issue #127.

    python3 -I "research_notes/E-P2 address table/gen_table.py" [--pairs PATH]

Reads firmware/OLY_E_068_1402_0000_0000.BIN, firmware/OLY_E_070_1302_0000_0000.BIN (stock, not in git), the pair map
build/xmap-e068-e070.i32 (node pairmap.mjs makes it) and builds/e-p1-v26.json. Writes only table.json next to itself.
"""
import difflib, hashlib, json, re, struct, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from addrmap import *  # noqa: E402,F401

AGREE_MIN = 0.8


def op_len(op: dict) -> int:
    if "new" in op:
        return len(op["new"]) // 2
    return sum(len(p["hex"]) // 2 if "hex" in p else p["length"] for p in op["parts"])


def split_ops(spec: dict, code: bytes, base: int) -> tuple[list[dict], list[dict]]:
    """Block-0 ops of a build spec as (patch sites over stock bytes, new bytes in free space (all 0xFF in stock))."""
    patch, new = [], []
    for i, op in enumerate(spec["ops"]):
        if op["block"] != 0:
            continue
        off, n = int(op["offset"], 16), op_len(op)
        rec = {"op": i, "a1": base + off, "n": n, "note": op.get("note", "")}
        (new if set(code[off:off + n]) == {0xFF} else patch).append(rec)
    return patch, new


def is_call_site(m: Mapper, a1: int, n: int) -> bool:
    return m.p1.at(a1, 1) in (b"\xdd", b"\xcd", b"\xdc", b"\xcc") and n in (5, 7, 9)


def site_candidates(m: Mapper, a1: int, n: int, codeish: bool) -> dict[str, int]:
    """Method name -> E-P2 address for every method of the cascade that finds the site."""
    cands: dict[str, int] = {}
    off = a1 - m.p1.base
    c = m.site_pair(a1, n)
    if c is not None:
        cands["pair"] = c
    if is_call_site(m, a1, n):
        r = m.site_call(a1)
        if r:
            cands["call"] = r[0]
    if codeish and "pair" not in cands:
        r = m.site_run(a1, n)
        if r is not None:
            cands["run"] = r
    an = m.site_anchor(a1, n)
    if an and an[1] == "same":
        cands["anchor"] = an[0]
    sc, sc2, d = m.best_delta(off, n)
    if d is not None and sc >= AGREE_MIN and sc - sc2 >= 0.1:
        cands["fuzzy"] = m.p2.base + off + d
    if not codeish:
        pt = m.site_by_pointer(a1, n)
        if pt:
            cands["pointer"] = pt[0]
    return cands


def site_conf(ms: list[str], others: bool, eq: bool, ctx: float, codeish: bool) -> str:
    """V / I / U grade of the winning address: ms its methods, others whether other addresses were proposed, eq whether the
    E-P2 bytes equal the stock ones, ctx the surrounding-bytes similarity."""
    if others and len(ms) < 2:
        return "U"
    if len(ms) >= 2 and eq:
        return "V"
    if eq and (ctx >= AGREE_MIN or codeish):
        return "V" if "pair" in ms or "call" in ms else "I"
    return "I" if ctx >= AGREE_MIN else "U"


def map_patch_site(m: Mapper, a1: int, n: int) -> dict:
    """The cascade for one stock site. Methods: pair (om-emu instruction pair), call (the call's target is mapped, then
    its E-P2 caller between the paired neighbours), run (masked instruction run between the paired neighbours), anchor
    (delta of unique 24-byte windows on both sides), fuzzy (best local delta by byte similarity, addresses masked),
    pointer (translated address words of the record)."""
    p1, p2 = m.p1, m.p2
    stock = p1.at(a1, n)
    off = a1 - p1.base
    codeish = is_call_site(m, a1, n) or m.insn_start(a1) is not None
    cands = site_candidates(m, a1, n, codeish)
    by_addr: dict[int, list[str]] = {}
    for k, v in cands.items():
        by_addr.setdefault(v, []).append(k)
    row = {"e_p1": a1, "len": n, "stock_p1": stock.hex(), "cands": {hex(a): ms for a, ms in by_addr.items()}}
    if not by_addr:
        return {**row, "e_p2": None, "conf": "U", "methods": []}
    best = max(by_addr, key=lambda a: (len(by_addr[a]), "pair" in by_addr[a], "call" in by_addr[a]))
    ms = by_addr[best]
    eq = m.masked_equal(a1, best, n) if codeish else p2.at(best, n) == stock
    ctx = fuzzy(p1.code, p2.code, off, n, best - p2.base - off)
    conf = site_conf(ms, len(by_addr) > 1, eq, ctx, codeish)
    return {**row, "e_p2": best, "stock_p2": p2.at(best, n).hex(), "same_stock": eq, "context": round(ctx, 2),
            "conf": conf, "methods": ms}


CODE_OPS = {3, 5, 6, 70, 82, 87, 96, 140, 155, 156, 158, 178, 181, 183, 184, 234, 360, 363, 366, 369, 376, 394}
ROM_LO, ROM_HI = 0x6F190000, 0x6F5CC82C
RAM_LO, RAM_HI = 0x60000000, 0x60800000
_HEX = re.compile(r"0x([0-9a-f]{6,8})\b")
_DEC = re.compile(r"(?<![\w.])(-?\d{6,10})(?![\w.])")


def classify_value(v: int) -> str | None:
    if ROM_LO <= v < ROM_HI:
        return "rom"
    if RAM_LO <= v < RAM_HI:
        return "ram"
    if 0xA0000000 <= v < 0xA0800000 or 0xAE000000 <= v < 0xB0000000:
        return "alias"
    return None


def code_refs(code: bytes, base: int, a: int, n: int) -> list[dict]:
    """Every address-looking constant in the instructions of code[a, a+n): {at, kind (call/jmp/imm), value, cls}."""
    out = []
    for ad, _b, t in disasm(code, base, a, a + n):
        op = t.split()[0] if t else ""
        for mm in _HEX.finditer(t):
            v = int(mm.group(1), 16)
            out.append({"at": ad, "op": op, "value": v, "cls": classify_value(v), "text": t})
        for mm in _DEC.finditer(t):
            v = int(mm.group(1)) & 0xFFFFFFFF
            if classify_value(v):
                out.append({"at": ad, "op": op, "value": v, "cls": classify_value(v), "text": t})
    return out


# ---------------------------------------------------------------------------------------------------------------
# Areas (the order is the 2.8 priority order of issue #127). The 406 ops of builds/e-p1-v26.json are the concatenation
# v25 (0-181) | fl08 (182-183) | v25 screen aids + sa-both2 (184-234) | ar6bx (235-393) | fdmf2 (394-400) | artmenu2 (401-405).

AREA_ORDER = ["stabiliser", "film-looks", "film-name-exif", "peaking-zebra", "aspect", "face-detect", "fn", "version-marker"]
OP_AREA = [(0, 1, "version-marker"), (2, 2, "version-marker"), (3, 27, "peaking-zebra"), (28, 138, "film-looks"),
           (139, 140, "stabiliser"), (141, 153, "fn"), (154, 155, "stabiliser"), (156, 180, "fn"),
           (181, 181, "version-marker"), (182, 183, "film-name-exif"), (184, 234, "peaking-zebra"),
           (235, 393, "aspect"), (394, 400, "face-detect"), (401, 405, "peaking-zebra")]


def area_of(op: int) -> str:
    for lo, hi, a in OP_AREA:
        if lo <= op <= hi:
            return a
    raise ValueError(f"op {op} has no area")


# ---------------------------------------------------------------------------------------------------------------
# References made by the new code (stubs) to stock addresses.

BRANCH = re.compile(r"^(b[a-z]+|bra)$")
CALLISH = ("call", "calls", "jmp")


def stock_refs(code: bytes, base: int, new_spans: list[tuple[int, int]], op: dict) -> list[dict]:
    """Stock-image addresses the code of one NEW op refers to (calls, jumps, immediates, absolute cells). Branches and
    anything inside the build's own new bytes are skipped."""
    out: dict[tuple[str, int], dict] = {}
    for r in code_refs(code, base, op["a1"], op["n"]):
        v, mn = r["value"], r["op"]
        if r["cls"] is None or BRANCH.match(mn):
            continue
        if any(lo <= v < hi or lo <= v - 0x40000000 < hi for lo, hi in new_spans):
            continue
        if r["cls"] == "alias" and ROM_LO <= v - 0x40000000 < ROM_HI:
            continue                                  # uncached alias of the ROM image itself: the own free space
        if r["cls"] == "rom" and set(code[v - base:v - base + 4]) == {0xFF}:
            continue                                  # a free-space address of the build itself
        kind = "call" if mn in CALLISH else {"rom": "rom", "ram": "ram", "alias": "alias"}[r["cls"]]
        out.setdefault((kind, v), {"kind": kind, "value": v, "ops": set(), "at": [], "text": r["text"]})
        out[(kind, v)]["ops"].add(op["op"])
        out[(kind, v)]["at"].append(r["at"])
    return list(out.values())


def merge_refs(groups: list[list[dict]]) -> list[dict]:
    merged: dict[tuple[str, int], dict] = {}
    for g in groups:
        for r in g:
            k = (r["kind"], r["value"])
            if k in merged:
                merged[k]["ops"] |= r["ops"]
                merged[k]["at"] += r["at"]
            else:
                merged[k] = r
    return sorted(merged.values(), key=lambda r: (r["kind"], r["value"]))


# ---------------------------------------------------------------------------------------------------------------
# Id spaces. Every alignment below pairs two arrays by content, never by arithmetic.

def align(a: list, b: list) -> dict[int, int]:
    """E-P1 index -> E-P2 index for the equal runs of two sequences (difflib, no junk heuristic)."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out: dict[int, int] = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            out[blk.a + k] = blk.b + k
    return out


def u32_at(img: Img, addr: int) -> int:
    return struct.unpack_from("<I", img.code, addr - img.base)[0]


def read_u32s(img: Img, addr: int, n: int) -> list[int]:
    return [u32_at(img, addr + 4 * i) for i in range(n)]


def info_id_map(p1: Img, p2: Img, base1: int, base2: int, n1: int, n2: int) -> dict[int, int]:
    """Setting (info) ids: id -> prm tag tables (E-P1 0x6F3E4850, E-P2 0x6F40E774). The tags are the same on both bodies,
    so the longest common runs of the two tag lists pair the ids."""
    return align(read_u32s(p1, base1, n1), read_u32s(p2, base2, n2))


def text_strings(b1: bytes, table: int, c: int, n: int) -> list[str | None]:
    """The English text table of block 1: 16-byte entries {len, ptr, ...}; ptr - c is the record's block-1 offset."""
    out: list[str | None] = []
    for i in range(n):
        e = struct.unpack_from("<4I", b1, table + 16 * i)
        if e[1] >> 24 != 0xAF:
            out.append(None)
            continue
        s, j = b1[e[1] - c:e[1] - c + 96], 0
        while j + 1 < len(s) and s[j:j + 2] != b"\0\0":
            j += 2
        out.append(s[:j].decode("utf-16-le", "replace"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Mapping of references (what the new code points at)

def map_ref(m: Mapper, r: dict, sites: dict[int, dict]) -> dict:
    """Map one stock address the new code uses. sites: E-P1 patch address -> its mapped row (for jump-back points)."""
    v, k = r["value"], r["kind"]
    row = {"e_p1": v, "kind_ref": k, "ops": sorted(r["ops"]), "e_p2": None, "methods": [], "conf": "U"}
    if k == "call":
        cont = next((s for a, s in sites.items() if a < v <= a + s["len"] + 8 and s["e_p2"] is not None), None)
        if cont is not None:
            return {**row, "e_p2": cont["e_p2"] + (v - cont["e_p1"]), "methods": ["site+offset"],
                    "conf": cont["conf"], "note": "jump-back point behind patch site " + hex(cont["e_p1"])}
        f = m.map_func(v)
        if f is not None:
            conf = "V" if f[1].startswith("pair") and f[2] and abs(f[2] - f[3]) <= max(1, f[2] // 20) else "I"
            return {**row, "e_p2": f[0], "methods": f[1].split("+"), "conf": conf,
                    "note": f"callers E-P1 {f[2]}, E-P2 {f[3]}"}
        pc = m.pairs.code(v)
        if pc is not None:
            return {**row, "e_p2": pc, "methods": ["pair"], "conf": "I", "note": "entry paired, caller counts n/a"}
        return row
    if k in ("ram", "rom", "alias"):
        val, votes, refs = vote_data(m.p1, m.p2, m.pairs, v)
        ms: list[str] = []
        if val is not None and votes >= 1:
            ms.append("data-vote")
        if k == "rom":
            sc = m.xlate_ptr(v)
            if sc and sc[0][0] >= AGREE_MIN and (val is None or sc[0][1] == val):
                ms.append("delta+content")
                val = val if val is not None else sc[0][1]
        if val is None:
            return row
        if val is not None and k == "rom" and "delta+content" in ms and m.masked_equal(v, val, 24):
            ms.append("masked-run")
        good = votes >= 2 or len(ms) >= 2
        return {**row, "e_p2": val, "methods": ms, "conf": "V" if good else "I",
                "note": f"{votes} of {refs} E-P1 references paired"}
    return row


# ---------------------------------------------------------------------------------------------------------------
# Id mapping

INFO_TAGS = (0x6F3E4850, 0x6F40E774)        # id -> prm tag, 4 bytes per id (E-P1, E-P2)
ELEM_TABLE = (0x6F45AA0C, 0x6F487FF0)       # element id -> record pointer
TEXT_TABLE = (0x21F910, 0x2CAC38)           # block 1: 16-byte entries {chars, ptr, 23, 46}; GUI id = text id + 56 on the E-P1
TEXT_C = (0xAFC6D2BC, 0xAFBF1DDA)           # entry pointer - c = block-1 offset (anchored on text 105 " FACE DETECT" on both bodies)
GUI_PLUS = 56
INFO_GET = (0x6F34CA1E, 0x6F373A3A)


def info_votes(p1: Img, p2: Img, pairs: Pairs) -> dict[int, tuple[int, int, int]]:
    """E-P1 setting id -> (E-P2 id, callers that agree, callers that read it): the id is the d0 immediate before each paired
    call of the info getter."""
    s2 = set(callers(p2, INFO_GET[1]))
    votes: dict[int, Counter] = {}
    for s in callers(p1, INFO_GET[0]):
        t = pairs.code(s)
        if t is None or t not in s2:
            continue
        a, b = d0_imm(p1, s), d0_imm(p2, t)
        if a is not None and b is not None:
            votes.setdefault(a, Counter())[b] += 1
    return {a: (c.most_common(1)[0][0], c.most_common(1)[0][1], sum(c.values())) for a, c in votes.items()}


def map_info(i: int, votes: dict, p1: Img, p2: Img) -> dict:
    row = {"e_p1": i, "e_p2": None, "methods": [], "conf": "U"}
    tag1 = u32_at(p1, INFO_TAGS[0] + 4 * i)
    row["tag"] = hex(tag1)
    v = votes.get(i)
    if v:
        e2, n, tot = v
        tag2 = u32_at(p2, INFO_TAGS[1] + 4 * e2)
        row["methods"].append("call-vote")
        row["note"] = f"{n} of {tot} paired getter calls"
        if tag2 == tag1:
            row["methods"].append("tag-table")
        row["e_p2"] = e2
        row["conf"] = "V" if tag2 == tag1 and n * 2 > tot else "I"
        return row
    t2 = [k for k in range(0, 3500) if u32_at(p2, INFO_TAGS[1] + 4 * k) == tag1]
    if len(t2) == 1:
        row.update(e_p2=t2[0], methods=["tag-table"], conf="I", note="tag unique in the E-P2 table, no getter call voted")
    return row


def record_scan(m: Mapper, a: int, e: int, reach: int = 300, n: int = 0x40) -> list[tuple[float, int, int]]:
    """The two E-P2 element slots within +-reach of id e whose record looks most like the E-P1 record at a (first n bytes,
    address words skipped): [(similarity, E-P2 id, E-P2 record)]."""
    c1 = m.p1.at(a, n)
    mk = ptr_mask(c1)
    tot = n - sum(mk)
    out = []
    for e2 in range(max(0, e - reach), e + reach + 1):
        if not m.p2.has(ELEM_TABLE[1] + 4 * e2 + 3):
            continue
        b = u32_at(m.p2, ELEM_TABLE[1] + 4 * e2)
        c2 = m.p2.at(b, n) if m.p2.has(b) else b""
        if len(c2) == n and tot:
            out.append((sum(1 for i in range(n) if not mk[i] and c1[i] == c2[i]) / tot, e2, b))
    return sorted(out, reverse=True)[:2]


def map_element(e: int, m: Mapper, holders: dict[int, list[int]]) -> dict:
    """Element id -> E-P2 id. Method 1: translate the record pointer by content, then find which E-P2 table slot holds it.
    Method 2: compare the record with the slots around the same id (ids drift by a few, and by 73 / 136 higher up)."""
    a = u32_at(m.p1, ELEM_TABLE[0] + 4 * e)
    row = {"e_p1": e, "e_p2": None, "methods": [], "conf": "U", "record": hex(a)}
    sc = m.xlate_ptr(a)
    if sc and sc[0][0] >= 0.7:
        slots = holders.get(sc[0][1], [])
        if len(slots) != 1:
            row["note"] = f"record paired ({sc[0][0]:.2f}) but held by {len(slots)} slots (shared record, no unique id)"
        else:
            row.update(e_p2=slots[0], methods=["pointer-xlate", "table-holder"], record_p2=hex(sc[0][1]),
                       conf="V" if sc[0][0] >= 0.9 else "I", note=f"record similarity {sc[0][0]:.2f}")
    top = record_scan(m, a, e)
    if top and top[0][0] >= 0.9 and (len(top) < 2 or top[0][0] - top[1][0] >= 0.1) and len(holders.get(top[0][2], [])) == 1:
        if row["e_p2"] == top[0][1]:
            row["methods"].append("record-scan")
            row["conf"] = "V"
        elif row["e_p2"] is None:
            row.update(e_p2=top[0][1], methods=["record-scan"], conf="I", record_p2=hex(top[0][2]),
                       note=f"record similarity {top[0][0]:.2f} among the slots around id {e}")
    return row


def map_texts(b1: bytes, b2: bytes, n1: int = 700, n2: int = 800) -> dict[int, int]:
    t1 = text_strings(b1, TEXT_TABLE[0], TEXT_C[0], n1)
    t2 = text_strings(b2, TEXT_TABLE[1], TEXT_C[1], n2)
    return align(t1, t2)


# ---------------------------------------------------------------------------------------------------------------
# Block 1 (text data) sites

def _find_all(b: bytes, pat: bytes) -> list[int]:
    out, i = [], b.find(pat)
    while i >= 0:
        out.append(i)
        i = b.find(pat, i + 1)
    return out


def map_b1_site(b1: bytes, b2: bytes, off: int, n: int, delta: int = 0xAB200, reach: int = 0x2000) -> dict:
    """E-P2 block-1 offset of an English text record: exact stock bytes (padded with neighbours until unique), then the
    candidate nearest to off + the text-area delta."""
    hits: list[int] = []
    for pad in (0, 8, 16, 32):
        hits = [h + pad for h in _find_all(b2, b1[off - pad:off + n + pad])]
        if len(hits) <= 1:
            break
    near = sorted((h for h in hits if abs(h - off - delta) <= reach), key=lambda h: abs(h - off - delta))
    row = {"e_p1": off, "len": n, "stock_p1": b1[off:off + n].hex(), "e_p2": None, "methods": [], "conf": "U", "hits": len(hits)}
    if len(hits) == 1 and near:
        return {**row, "e_p2": hits[0], "methods": ["content"], "conf": "I"}
    if len(near) >= 1 and len(hits) > 1:
        return {**row, "e_p2": near[0], "methods": ["content", "delta"], "conf": "I" if len(near) == 1 else "U"}
    return row


def map_b1_pointer(b1: bytes, b2: bytes, off: int) -> dict:
    """A text-table entry pointer cell: find the record it points at in the E-P2, then the E-P2 table slot holding that
    record's pointer."""
    val = struct.unpack_from("<I", b1, off)[0]
    rec = val - TEXT_C[0]
    r = map_b1_site(b1, b2, rec, 8)
    row = {"e_p1": off, "len": 4, "stock_p1": b1[off:off + 4].hex(), "e_p2": None, "methods": [], "conf": "U"}
    if r["e_p2"] is None:
        return row
    want = struct.pack("<I", r["e_p2"] + TEXT_C[1])
    lo = TEXT_TABLE[1]
    hits = [lo + h for h in _find_all(b2[lo:lo + 16 * 800], want) if h % 16 == 4]
    if len(hits) == 1:
        return {**row, "e_p2": hits[0], "methods": ["content", "table-holder"], "conf": "I",
                "note": "record " + hex(r["e_p2"])}
    return row


# ---------------------------------------------------------------------------------------------------------------
# Curated findings that the generic cascade gets wrong or cannot reach (each carries the evidence)

CURATED = {
    0x6F52FB4E: dict(
        e_p2=0x6F559FF4, conf="V", methods=["manual", "loop-match"],
        note="live-view wait hook (resolves #85): the E-P2 mov-task wait loop 0x6F559EAD matches the E-P1 loop 0x6F52F9A3 "
             "instruction for instruction and the wrapper is called at the same position; 0x6F55A037 is the dispatcher "
             "receive tail (= E-P1 0x6F52FBA6), the pair map's 0x6F52FB4E -> 0x6F55A037 is a false pairing from an identical "
             "3-instruction opening. Replayed instructions differ: clr d0; mov d0,(8,sp); mov (0x60470930),d0, resume 0x6F559FFD, "
             "call form [],12. The live-view gate value in the E-P2 handler 0x6F55A126 is 30000, not 60."),
}
CURATED[0x6F1BAF04] = dict(
    e_p2=0x6F1BB119, conf="V", methods=["pair", "unique-caller"],
    note="IBIS follows IS: rel32 of the single call to bc_init (E-P1 0x6F1E5948 -> E-P2 0x6F1E69D3, one caller each). Same call form "
         "dd rel32 00 04. In the E-P2 start-up it sits after the probable prm init 0x6F1BAF72 and before the update decision "
         "0x6F1BB235. The type cell moves 0x60191E2C -> 0x60391EC8 and IS (setting 429) becomes 431.")
CURATED[0x6F1BB0EA] = dict(
    e_p2=0x6F1BB2FB, conf="V", methods=["site-structure", "fovea-port-README"],
    note="SD loader start: E-P1 task uS2_2 copies two segments (call 0x6F1BE54D x2) then calls 0x6F52072E; the E-P2 task copies two "
         "segments (call 0x6F1BF219 x2, same immediates) then calls 0x6F54DB08 at 0x6F1BB2FB (listed V in the fovea-port README). "
         "The callee bodies differ after 'mov 255,d0; call', so the stub must replay call 0x6F54DB08.")
CURATED_REFS = {
    0x6F520F17: dict(e_p2=0x6F54E2EF, conf="V", methods=["fovea-port-README", "callers"],
                     note="overlay plane show/hide: same frame [d2,d3,a2],16 and 3 callers on both bodies (fovea-port README Q3)"),
    0x6F52F2C5: dict(e_p2=0x6F5594CB, conf="V", methods=["fovea-port-README", "body-match"],
                     note="overlay plane draw: the same body (clears 19,200 words) but the frame is 28 on the E-P2, not 68: the stub must call it "
                          "with the E-P2 frame (fovea-port README Q3, args I)"),
    0x6F52072E: dict(e_p2=0x6F54DB08, conf="I", methods=["site-structure"], note="callee of the start-up call, see site 0x6F1BB0EA"),
    0x60266768: dict(e_p2=0x6046D1C4, conf="V", methods=["init-code-match", "unique-masked-run"],
                     note="face task command byte: the init `clr d0; movbu d0,(cmd); mov 1,d0; movbu d0,(own); clr d0; clr d1; mov imm,a0` "
                          "is unique in each image (E-P1 0x6F56B6CF, E-P2 0x6F54C0BD)"),
    0x60266769: dict(e_p2=0x6046D1C5, conf="V", methods=["init-code-match", "unique-masked-run"],
                     note="face task plane-ownership byte (0 while the face task holds the plane), the next byte after the command byte, "
                          "same init as 0x60266768"),
    0x601F79A5: dict(e_p2=0x603F85E1, conf="I", methods=["init-code-match"],
                     note="TakeFcs focus-mode copy = struct base +1 (struct base E-P1 0x601F79A4 / E-P2 0x603F85E0; mode_start stores prm 0xC021 at "
                          "base+1: E-P1 0x6F20C84F, E-P2 0x6F210C6D)"),
    0x601F79AD: dict(e_p2=0x603F85EA, conf="I", methods=["init-store-sequence"],
                     note="TakeFcs live-view flag: the E-P2 struct fields from the 'started' flag on sit one byte further (+6 vs +5), so +9 becomes "
                          "+10; the init store sequences align field for field; not yet seen read"),
}
CURATED_CELLS = [
    dict(name="TakeFcs struct pointer cell", e_p1=0x601F79A0, e_p2=0x603F85DC, conf="V", methods=["data-vote", "init-code-match"],
         note="holds 0x601F79A4 (E-P1) / 0x603F85E0 (E-P2), the struct base"),
]


# ---------------------------------------------------------------------------------------------------------------
# Sites inside the element pointer table or inside an element record: mapped through the element id

_ELEM_NOTE = re.compile(r"element[s]? (\d+)")


def elem_site(m: Mapper, a1: int, n: int, note: str, holders: dict[int, list[int]]) -> dict | None:
    """A patched slot of the element pointer table (a1 = table + 4 * id) or a field inside an element record."""
    et1, et2 = ELEM_TABLE
    if et1 <= a1 < et1 + 4 * 6000 and a1 % 4 == 0 and n % 4 == 0:
        e = (a1 - et1) // 4
        r = map_element(e, m, holders)
        if r["e_p2"] is not None:
            return {"e_p2": et2 + 4 * r["e_p2"], "conf": r["conf"], "methods": ["element-id"] + r["methods"],
                    "note": f"table slot of element {e} -> {r['e_p2']}"}
        if "63 slots" in r.get("note", "") or "shared record" in r.get("note", ""):
            return {"e_p2": None, "conf": "U", "methods": [], "reason": "repick",
                    "note": f"E-P1 slot {e} holds the shared empty record: pick a dormant E-P2 slot (see free_slots) and check what else uses it"}
        return None
    mm = _ELEM_NOTE.search(note)
    if mm:
        e = int(mm.group(1))
        rec = u32_at(m.p1, et1 + 4 * e)
        if 0 <= a1 - rec < 0x80:
            r = map_element(e, m, holders)
            if r["e_p2"] is not None:
                a2 = int(r["record_p2"], 16) + (a1 - rec)
                same = m.p2.at(a2, n) == m.p1.at(a1, n)
                return {"e_p2": a2, "conf": "V" if (same and r["conf"] == "V" and any(m.p1.at(a1, n))) else "I",
                        "methods": ["element-id", "record-offset"], "same_stock": same,
                        "note": f"field +{a1 - rec:#x} of element {e} (E-P2 element {r['e_p2']})"}
    return None


# ---------------------------------------------------------------------------------------------------------------
# Value / item records keyed by a setting id word (0x008000nn)

def record_site(p1: Img, p2: Img, a1: int, n: int, id_map, reach: int = 16) -> dict | None:
    """A patched word inside a 20-byte value record whose first word is 0x00800000 | setting id (list pointer at +4, display
    list at +8, size word at +12): find the E-P2 record by the mapped id word and apply the same offset."""
    for k in range(0, reach + 1, 4):
        w = u32_at(p1, a1 - k) if p1.has(a1 - k) and (a1 - k) % 4 == 0 else 0
        if w >> 12 == 0x800:                       # 0x00800000 | id, id < 4096
            rec = a1 - k
            break
    else:
        return None
    i2 = id_map(w & 0xFFF)
    if i2 is None:
        return None
    pat = struct.pack("<I", 0x800000 | i2[0])
    hits, j = [], p2.code.find(pat)
    while j >= 0:
        if (p2.base + j) % 4 == 0:
            hits.append(p2.base + j)
        j = p2.code.find(pat, j + 1)
    if len(hits) != 1:
        return None
    a2 = hits[0] + k
    tail = u32_at(p1, rec + 12) == u32_at(p2, hits[0] + 12) and u32_at(p1, rec + 16) == u32_at(p2, hits[0] + 16)
    return {"e_p2": a2, "conf": "V" if (tail and i2[1] == "V") else "I", "methods": ["id-word", "record-offset"],
            "note": f"field +{k:#x} of the value record of setting {w & 0xFFF} (E-P2 setting {i2[0]}), id word at {hits[0]:#x}"}


# ---------------------------------------------------------------------------------------------------------------
# Whole table

def rank_area(ops: set[int]) -> str:
    return min((area_of(o) for o in ops), key=AREA_ORDER.index)


_IDS = {"setting": re.compile(r"(?:setting|info|item) (\d+)"), "element": re.compile(r"elements? (\d+)"),
        "gui": re.compile(r"GUI (\d+)"), "prm": re.compile(r"prm (0x[0-9A-Fa-f]+)")}


def note_ids(spec: dict) -> dict[str, dict[str, set[int]]]:
    """ids named in the notes of the ops: kind -> id -> op numbers."""
    out: dict[str, dict] = {k: {} for k in _IDS}
    for i, op in enumerate(spec["ops"]):
        for k, rx in _IDS.items():
            for mm in rx.finditer(op.get("note", "")):
                out[k].setdefault(int(mm.group(1), 0) if k == "prm" else int(mm.group(1)), set()).add(i)
    return out


def free_runs(img: Img, min_len: int = 0x100) -> list[dict]:
    return [{"start": img.base + mm.start(), "len": mm.end() - mm.start()}
            for mm in re.finditer(rb"\xff{%d,}" % min_len, img.code)]


def element_holders(p2: Img, n: int = 6000) -> tuple[list[int], dict[int, list[int]]]:
    """The E-P2 element pointer table and, for each record pointer, the slots that hold it."""
    tab = [u32_at(p2, ELEM_TABLE[1] + 4 * i) for i in range(n)]
    holders: dict[int, list[int]] = {}
    for i, v in enumerate(tab):
        holders.setdefault(v, []).append(i)
    return tab, holders


def site_rows(m: Mapper, patch: list[dict], holders: dict, idm) -> list[dict]:
    """One row per patched stock site: the cascade, then the element / record rules for what it left unknown, then the
    curated findings (the cascade answer is kept as cascade_e_p2)."""
    rows = []
    for r in patch:
        row = map_patch_site(m, r["a1"], r["n"])
        if row["conf"] == "U":
            es = elem_site(m, r["a1"], r["n"], r["note"], holders) or record_site(m.p1, m.p2, r["a1"], r["n"], idm)
            if es:
                row.update(es)
        row.update(op=r["op"], area=area_of(r["op"]), kind="patch", note=r["note"][:160])
        if r["a1"] in CURATED:
            row["cascade_e_p2"] = row.get("e_p2")
            row.update(CURATED[r["a1"]])
        rows.append(row)
    return rows


def ref_rows(m: Mapper, refs: list[dict], by_a1: dict) -> list[dict]:
    """One row per stock address the new code uses, then the curated cells."""
    rows = []
    for r in refs:
        row = map_ref(m, r, by_a1)
        if r["value"] in CURATED_REFS:
            row.update(CURATED_REFS[r["value"]])
        row.update(area=rank_area(set(r["ops"])), kind="ref")
        rows.append(row)
    for c in CURATED_CELLS:
        rows.append({**c, "kind": "ref", "kind_ref": "ram", "ops": [], "area": "peaking-zebra" if "TakeFcs" in c["name"] else "stabiliser"})
    return rows


def id_rows(ids: dict, m: Mapper, votes: dict, holders: dict) -> list[dict]:
    """Setting, element and prm ids named in the notes of the build."""
    rows = [{**map_info(i, votes, m.p1, m.p2), "kind": "setting", "ops": sorted(ids["setting"][i])} for i in sorted(ids["setting"])]
    rows += [{**map_element(e, m, holders), "kind": "element", "ops": sorted(ids["element"][e])} for e in sorted(ids["element"])]
    rows += [{"kind": "prm", "e_p1": t, "e_p2": t, "methods": ["tag-stable"], "conf": "V", "ops": sorted(ids["prm"][t]),
              "note": "prm tags are body-independent (same id in both info->tag tables)"} for t in sorted(ids["prm"])]
    for row in rows:
        row["area"] = rank_area(set(row["ops"])) if row["ops"] else "fn"
    return rows


def text_rows(spec: dict, b1a: bytes, b1b: bytes) -> list[dict]:
    """The block-1 (text) ops of the build."""
    rows = []
    for i, op in enumerate(spec["ops"]):
        if op["block"] != 1:
            continue
        off, n = int(op["offset"], 16), op_len(op)
        row = map_b1_pointer(b1a, b1b, off) if n == 4 else map_b1_site(b1a, b1b, off, n)
        rows.append({**row, "op": i, "area": area_of(i), "kind": "text", "note": op.get("note", "")[:120]})
    return rows


def assemble(rows: list[dict], new: list[dict], p1: Img, p2: Img, tab2: list[int], build_sha: str) -> dict:
    return {
        "meta": {"issue": 127, "e_p1": "E068 fw 1.4, block 0 base 0x6F191420", "e_p2": "E070 fw 1.3, block 0 base 0x6F181420",
                 "build": "builds/e-p1-v26.json (406 ops)", "source_sha256": build_sha,
                 "conf": "V verified (2+ methods or exact masked match), I inferred (one method), U unknown", "date": "2026-12-08"},
        "rows": rows,
        "new_code": [{"op": r["op"], "area": area_of(r["op"]), "e_p1": r["a1"], "len": r["n"], "note": r["note"][:100]} for r in new],
        "free_space": {"e_p1": free_runs(p1), "e_p2": free_runs(p2)},
        "coverage": coverage(rows),
        "free_slots": [i for i in range(len(tab2)) if tab2[i] == shared_record(tab2)],
        "unmapped": [{k: row.get(k) for k in ("kind", "area", "e_p1", "reason", "note")} for row in rows if row["conf"] == "U"],
    }


def build_table(root: Path, pairs_path: Path) -> dict:
    sys.path.insert(0, str(root / "tools"))
    spec_file = root / "builds/e-p1-v26.json"
    spec = json.loads(spec_file.read_text())
    d1, d2 = root / "build/OLY_E_068_1402_0000_0000", root / "build/OLY_E_070_1302_0000_0000"
    p1, p2 = Img((d1 / "b0.bin").read_bytes(), P1_BASE), Img((d2 / "b0.bin").read_bytes(), P2_BASE)
    m = Mapper(p1, p2, Pairs(pairs_path), Anchors(p1, p2))
    patch, new = split_ops(spec, p1.code, P1_BASE)
    votes = info_votes(p1, p2, m.pairs)

    def idm(i: int):
        r = map_info(i, votes, p1, p2)
        return (r["e_p2"], r["conf"]) if r["e_p2"] is not None else None

    tab2, holders = element_holders(p2)
    sites = site_rows(m, patch, holders, idm)
    spans = [(r["a1"], r["a1"] + r["n"]) for r in new]
    patched = apply_block0(root, spec, p1.code)           # the new code is read from the built image
    refs = ref_rows(m, merge_refs([stock_refs(patched, P1_BASE, spans, r) for r in new if r["op"] in CODE_OPS]),
                    {s["e_p1"]: s for s in sites})
    rows = sites + refs + id_rows(note_ids(spec), m, votes, holders) + text_rows(spec, (d1 / "b1.bin").read_bytes(), (d2 / "b1.bin").read_bytes())
    return assemble(rows, new, p1, p2, tab2, hashlib.sha256(spec_file.read_bytes()).hexdigest())


def shared_record(tab: list[int]) -> int:
    """The record pointer most element slots share (the empty record of dormant slots)."""
    return Counter(tab).most_common(1)[0][0]


def coverage(rows: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for a in AREA_ORDER:
        rs = [r for r in rows if r["area"] == a]
        out[a] = {"total": len(rs), **{c: sum(1 for r in rs if r["conf"] == c) for c in "VIU"}}
    return out


def apply_block0(root: Path, spec: dict, stock_b0: bytes) -> bytes:
    """Block 0 of the spec's build (tools/make.py apply on the stock file; nothing is written)."""
    sys.path.insert(0, str(root / "tools"))
    import make
    _, edits = make.apply((root / "firmware" / spec["stock"]).read_bytes(), spec["ops"])
    b = bytearray(stock_b0)
    for (blk, off), v in edits.items():
        if blk == 0:
            b[off] = v
    return bytes(b)


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parent.parent.parent
    pairs = Path(argv[argv.index("--pairs") + 1]) if "--pairs" in argv else root / "build/xmap-e068-e070.i32"
    t = build_table(root, pairs)
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else Path(__file__).resolve().parent / "table.json"
    out.write_text(json.dumps(t, indent=1, default=hex) + "\n")
    for a, c in t["coverage"].items():
        print(f"{a:16} total {c['total']:4}  V {c['V']:4}  I {c['I']:4}  U {c['U']:4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
