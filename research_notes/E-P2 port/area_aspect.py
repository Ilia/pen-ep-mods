"""Aspect ratios 5:4, 2:1, 21:9, XPN (E-P1 2.6 ar7b + #57), their live-view frames, JPEG sizes and playback (#134): E-P1
xpn21 ops 182-427. Every op is resolved by one of the rules below; each rule checks the E-P2 bytes it writes over.

Rules (in order):
  free     new bytes over 0xFF: placed by the placement map; code relocated (reloc), data translated (xwords + ids)
  element  a patch inside an E-P1 element record: the same field of the aligned E-P2 element's record, GUI ids mapped
  text     a block-1 English text record or text-table entry: the E-P2 text with the same string
  image    a block-1 image-table entry or bitmap: the E-P2 image with the same bitmaps
  same     a stock table / code patch whose E-P2 counterpart (the #127 table row, or the pair map) holds exactly the E-P1
           stock bytes: the new bytes are the E-P1 ones
  curated  hand-checked sites (CURATED below, each with its evidence)
Run `python3 -I area_aspect.py` for the survey (which rule takes each op, what is left)."""
from __future__ import annotations

import bisect, json, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from port_ep2 import (ALIAS, P1, P2, PAIRS, ROOT, Port, Refused, Unmapped, addr, code, code_site, data, drop,  # noqa
                      TEXT_C, TEXT_TABLE, IMG_BASE, IMG_TABLE, IMG_FIRST, region,
                      element, elem_ptr, gui_any, image, is_addr, located, op1, same, site, text, text_record, twin, xwords,
                      disasm, ETAB1, ETAB2, ELEM_TABLE, T, placed, _BRANCH)

V, I = "V", "I"
OPS = [i for i in range(182, 428)]

_ROWS: dict[int, dict] | None = None


def table_row(a1: int) -> dict | None:
    """The #127 table.json row of an E-P1 patch address (2026-12-08 run over e-p1-v26)."""
    global _ROWS
    if _ROWS is None:
        t = json.loads((ROOT / "research_notes" / "E-P2 address table" / "table.json").read_text())
        _ROWS = {r["e_p1"]: r for r in t["rows"] if r.get("e_p2") is not None}
    return _ROWS.get(a1)


# ---------------------------------------------------------------------------------------------------------------
# element records: E-P1 address -> (element id, offset in its records)

def _elem_spans(tab: list[int], body) -> tuple[list[int], list[tuple[int, int, int]]]:
    spans = []
    for e, a in enumerate(tab):
        if a >> 24 != 0x6F:
            continue
        n = 0
        while n < 64 and body.at(a + 24 * n, 24) != bytes(24):
            n += 1
        spans.append((a, a + 24 * (n + 1), e))
    spans.sort()
    return [s[0] for s in spans], spans


_SP1 = None


def elem_of(a1: int) -> tuple[int, int] | None:
    """(E-P1 element id, byte offset) of an address inside an element's records (the first element whose records hold
    it), else None."""
    global _SP1
    if _SP1 is None:
        _SP1 = _elem_spans(ETAB1, P1)
    keys, spans = _SP1
    k = bisect.bisect_right(keys, a1) - 1
    while k >= 0 and spans[k][0] <= a1:
        lo, hi, e = spans[k]
        if lo <= a1 < hi:
            return e, a1 - lo
        k -= 1
    return None


GUI_FIELDS = {3: (1,), 21: (1,)}           # record kind -> u16 fields that hold a GUI id ({3, GUI, x, y}, {21, GUI})


def element_port(i: int) -> Port:
    """A patch of u16 fields of an element record: the same record and field of the aligned E-P2 element (same kind and
    same first two fields), the new value mapped when it is a GUI field of the record, else equal on both bodies."""
    o = op1(i)
    e1, off = elem_of(o.a1)
    e2 = element(e1)
    r1, r2 = ETAB1[e1], ETAB2[e2]
    rec = off // 24
    x1, x2 = P1.at(r1 + 24 * rec, 24), P2.at(r2 + 24 * rec, 24)
    f1, f2 = struct.unpack("<12H", x1), struct.unpack("<12H", x2)
    if f1[0] != f2[0]:
        raise Refused(f"op {i}: element {e1} -> {e2} record {rec}: kinds {f1[0]} / {f2[0]}")
    if off % 24 == 20 and o.n == 4:                  # the record's list pointer (fields 10-11)
        v1 = struct.unpack("<I", o.new)[0]
        v2 = T(v1)
        return Port(i, 0, r2 + off, struct.pack("<I", v2), V, f"element {e1} -> E-P2 {e2}, record {rec} list pointer "
                                                             f"{v1:#x} -> {v2:#x}", [f"aligned element, kind {f1[0]}"])
    if (off % 24) % 2 or (off % 24) + o.n > 20:
        raise Refused(f"op {i}: not whole u16 fields of a record")
    new = bytearray()
    ev = []
    for k in range(o.n // 2):
        fld = (off % 24) // 2 + k
        v1 = struct.unpack_from("<H", o.new, 2 * k)[0]
        try:
            is_gui = gui_any(f1[fld]) == f2[fld] and f1[fld] != f2[fld]
        except Unmapped:
            is_gui = False
        if fld in GUI_FIELDS.get(f1[0], ()) or (f1[0] == 8 and f1[1] == 45 and fld == 4) or is_gui:
            v2 = gui_any(v1)
            ev.append(f"field {fld}: GUI {v1} -> {v2}")
        else:
            if f1[fld] != f2[fld]:
                raise Refused(f"op {i}: element {e1} field {fld} stock {f1[fld]} / E-P2 {f2[fld]}: not a GUI field")
            v2 = v1
        new += struct.pack("<H", v2)
    a2 = r2 + off
    return Port(i, 0, a2, bytes(new), V, f"element {e1} -> E-P2 {e2}, record {rec} field {(off % 24) // 2}: "
                                       + "; ".join(ev or ["same value"]), [f"aligned element, kind {f1[0]}"])


def same_port(i: int) -> Port | None:
    """The #127 row or the pair map gives an E-P2 address whose stock bytes equal the E-P1 stock bytes."""
    o = op1(i)
    cands = []
    r = table_row(o.a1)
    if r:
        cands.append((r["e_p2"], f"#127 row {r['conf']} ({'+'.join(r.get('methods', []))})", r["conf"]))
    pr = PAIRS.code(o.a1)
    if pr is not None:
        cands.append((pr, "pair map", "I"))
    for a2, how, conf in cands:
        if P2.at(a2, o.n) == o.stock:
            agree = sum(1 for c in cands if c[0] == a2)
            return equal_site(i, a2, V if conf == "V" or agree >= 2 else I, f"{how}; E-P2 stock bytes equal the E-P1 stock")
    return None


# E-P1 block-0 code (the rest is data: kernel tables, seg A data 0x6F3E0000-0x6F4BE850, seg B rodata from 0x6F595000)
CODE1 = [(0x6F191420, 0x6F340000), (0x6F34A000, 0x6F3E0000), (0x6F50C000, 0x6F595000)]


def is_code_patch(i: int) -> bool:
    """Do the E-P1 new bytes decode as whole instructions at their address with a pc-relative branch (a jmp to a stub,
    a moved branch)? Such bytes must be relocated, never copied."""
    o = op1(i)
    if not any(lo <= o.a1 < hi for lo, hi in CODE1):
        return False
    try:
        ins = disasm(o.new, o.a1, o.a1, o.a1 + o.n)
    except ValueError:
        return False
    if not ins or sum(len(b) for _, b, _ in ins) != o.n or not any(_BRANCH.match(t) for _, _, t in ins):
        return False
    # the site must be code: the stock decode from 25-32 bytes earlier reaches o.a1 (data rarely does), and every
    # new branch goes to a placed stub or to stock code within 4 KB
    sync = sum(any(x[0] == o.a1 for x in P1.dis(o.a1 - d, d + 1)) for d in range(25, 33))
    tg = [int(m.group(2), 16) for m in (_BRANCH.match(t) for _, _, t in ins) if m]
    return sync >= 6 and all(placed(t) is not None or abs(t - o.a1) < 0x1000 for t in tg)


def equal_site(i: int, a2: int, conf: str, how: str) -> Port:
    """A patch whose E-P2 site holds the E-P1 stock bytes: code with branches is relocated (code_site), data with
    address words is translated (xwords), anything else is written as the E-P1 new bytes."""
    o = op1(i)
    if is_code_patch(i):
        return code_site(i, a2, conf, how + "; relocated", counterpart="E-P2 stock bytes equal the E-P1 stock bytes")
    if o.n >= 4 and any(is_addr(struct.unpack_from("<I", o.new, k)[0]) for k in range(0, o.n - 3)):
        new2, ev = xwords(o.new, o.a1, a2)
        return Port(i, o.block, a2, new2, conf, how + "; address words translated", ev)
    return same(i, a2, conf, how)


def identical_run(a1: int, a2: int, n: int, reach: int = 64) -> int:
    """Bytes of the run around [a1, a1+n) equal on both bodies at E-P2 a2 (0 unless the site itself is equal)."""
    if P1.at(a1, n) != P2.at(a2, n):
        return 0
    lo = hi = 0
    while lo < reach and P1.at(a1 - lo - 1, 1) == P2.at(a2 - lo - 1, 1):
        lo += 1
    while hi < reach and P1.at(a1 + n + hi, 1) == P2.at(a2 + n + hi, 1):
        hi += 1
    return lo + n + hi


RESOLVED: dict[int, tuple[int, str]] = {}     # E-P1 address -> (E-P2 address, conf) of the ops taken so far


def run_port(i: int, near: int = 0x400) -> Port | None:
    """A stock table site with no row of its own: the E-P1 -> E-P2 delta of a resolved site within `near` bytes, accepted
    when the stock bytes around the site (>= 24 B including it) are equal on both bodies at that delta."""
    o = op1(i)
    ds = sorted({(abs(a - o.a1), a2 - a, a) for a, (a2, c) in RESOLVED.items() if abs(a - o.a1) <= near and c == V})
    for dist, d, a in ds:
        run = identical_run(o.a1, o.a1 + d, o.n)
        if run >= 24:
            return equal_site(i, o.a1 + d, V, f"the delta {d:+#x} of the resolved site {a:#x} ({dist} B away); the "
                                              f"{run} B around the site are equal on both bodies at that delta")
    return None


def local_map(a1: int, a2: int, n: int, how: str, conf: str = V) -> list[str]:
    """E-P1 code [a1, a1+n) and E-P2 code from a2 are the same instructions, non-address constants allowed to differ
    (listed in the result): every instruction start and every branch-target pair is registered with `how`."""
    ins1 = [x for x in P1.dis(a1, n + 8) if x[0] + len(x[1]) <= a1 + n]     # whole instructions inside the window
    ins2 = P2.dis(a2, n + 24)[:len(ins1)]
    if not ins1 or ins1[0][0] != a1 or len(ins2) != len(ins1) or ins2[0][0] != a2:
        raise Refused(f"{a1:#x}/{a2:#x}: not the same instruction count")
    diffs = []
    for (x1, b1, t1), (x2, b2, t2) in zip(ins1, ins2):
        m1, m2 = _BRANCH.match(t1), _BRANCH.match(t2)
        if t1.split()[0] != t2.split()[0] or len(b1) != len(b2) or bool(m1) != bool(m2):
            raise Refused(f"{x1:#x} {t1!r} / E-P2 {x2:#x} {t2!r}")
        addr(x1, x2, conf, f"{how}: instruction {x1:#x}")
        if m1:
            addr(int(m1.group(2), 16), int(m2.group(2), 16), conf, f"{how}: target of {x1:#x}")
        elif t1 != t2:
            diffs.append(f"{x1:#x} {t1} / {t2}")
    return diffs


def text_match(a1: int, lo2: int, hi2: int, k: int, how: str) -> int:
    """The one E-P2 instruction start in [lo2, hi2) whose next k instruction texts equal the E-P1 ones from a1 (no
    branches among them); registered V."""
    def norm(t: str) -> str:            # a branch compares by mnemonic only (its target differs between bodies)
        m_ = _BRANCH.match(t)
        return m_.group(1) if m_ else t
    want = [norm(t) for _, _, t in P1.dis(a1, 8 * k)][:k]
    if len(want) < k:
        raise Refused(f"{a1:#x}: too short")
    hits = []
    for a2 in range(lo2, hi2):
        got = P2.dis(a2, 8 * k)
        if got and got[0][0] == a2 and [norm(t) for _, _, t in got][:k] == want:
            hits.append(a2)
    if len(hits) != 1:
        raise Refused(f"{a1:#x}: {len(hits)} E-P2 matches of {want}")
    return addr(a1, hits[0], V, f"{how}: the only E-P2 start in {lo2:#x}-{hi2:#x} with the same {k} instructions")


def whole(a2: int, n: int) -> bool:
    ins = P2.dis(a2, n + 8)
    return bool(ins) and ins[0][0] == a2 and any(x[0] + len(x[1]) == a2 + n for x in ins)


# compare chains whose E-P2 counterpart was found by the skeleton search (ctx aspect byte +200 on the E-P2: 28474)
CHAINS = [  # (E-P1 chain, E-P2 chain, compare skeleton length, tails used by the stubs and patches)
    (0x6F56EC85, 0x6F59C005, 0x22, (0x6F56ECBB, 0x6F56ECFD)),
    (0x6F56EFEF, 0x6F59C34A, 0x22, (0x6F56F02F, 0x6F56F06B)),
    (0x6F56F967, 0x6F59CFFA, 0x22, (0x6F56F9A4,)),
]
# windows located by the unique loosened run + twin (located) or the pair map + local twin
WINDOWS = [  # (E-P1 start, length, E-P2 start, evidence)
    # compare skeletons (cmp k,reg / beq, the k sequence searched with any register): two hits per pattern on each body,
    # paired by the instructions around them (research_notes/E-P2 port/README.md, aspect)
    (0x6F532389, 0x22, 0x6F55C7FB, "LV chain compare skeleton [2,1,7,3,4,5,6,8] (cmp k,a3 on the E-P1, cmp k,d2 on the "
                                   "E-P2), the hit preceded by `mov d0,(184,sp); mov (n,sp),d0; cmp 3,d0` on both"),
    (0x6F532468, 0x22, 0x6F55C92D, "LV chain compare skeleton [2,1,7,3,4,5,6,8] (cmp k,d2), the hit preceded by "
                                   "`mov a2,a3; mov 15,d1; movbu d1,(163,sp)` on both"),
    (0x6F5767D3, 0x21, 0x6F5A4863, "class list skeleton [4,5,6,7,9,2,reg,8], the hit after `mov 138,aN; add a3,aN`"),
    (0x6F5567A4, 0x22, 0x6F5829AC, "still-crop chain skeleton [4,5,6,7,9,2,3,8], the hit after `add 26,a0; movhu (a0),d1; "
                                   "add 2,a2; movhu d1,(a2)` on both"),
    (0x6F533BCA, 0x13, 0x6F55E231, "LV jump-table dispatch 0x6F533BCA (run+twin of the 0x18-byte window at 0x6F533BC0)"),
    (0x6F572351, 0x17, 0x6F59FA7D, "AspectFrame dispatch (run+pair+twin of the window at 0x6F572340)"),
    (0x6F350E70, 0x13, 0x6F377EFF, "AF/face margin dispatch on setting 396 / 398 (run+pair+twin)"),
    (0x6F5331D6, 0x80, 0x6F55D888, "LV chain 0x6F5331E6 (pair map; struct offsets 34/36 are 38/40 on the E-P2)"),
    (0x6F533716, 0x80, 0x6F55DDC8, "LV chain 0x6F533726 (unique loosened run + pair map)"),
]
# tails the stubs jump back to, found by text inside a window around a site the #127 table maps
TAILS = [  # (E-P1 tail, E-P1 site with a #127 row, half width of the E-P2 search window)
    (0x6F55681E, 0x6F556819, 0x80),          # still crop: code 8 tail (ops 298 / 299 / 403)
    (0x6F54FF33, 0x6F54FF1F, 0x80),          # playback cap: rounding tail (ops 315 / 409)
    (0x6F54FF2F, 0x6F54FF1F, 0x80),          # playback cap: the store before it (ops 315 / 409)
]
JTABLES = [  # (E-P1 table, E-P2 table, entries, evidence)
    (0x6F595B28, 0x6F5CBE90, 9, "operand of the twinned dispatch 0x6F533BD3 / 0x6F55E23A"),
    (0x6F5ADB58, 0x6F5E56A4, 9, "operand of the twinned dispatch 0x6F57235E / 0x6F59FA8A"),
    (0x6F3E57E0, 0x6F40F778, 10, "operand of the twinned dispatch 0x6F350E79 / 0x6F377F08"),
    (0x6F595AD8, 0x6F5CBE40, 9, "operand of the dispatch 0x6F532C5B / 0x6F55D31E: `cmp 8,d2; bhi; asl2 d2; mov T,a1; "
                                "mov (d2,a1),a1; jmp (a1)`, the only E-P2 match of that skeleton (one on each body)"),
]
# data tables at a fixed delta: (E-P1 lo, hi, delta, evidence); a site inside is accepted when its E-P2 stock bytes equal
TABLE_DELTAS = [
    (0x6F5AD33C, 0x6F5AD3A0, 0x37C50, "AF area rows: the E-P1 reader 0x6F56B791 `mov 0x6F5AD33C` twins to the E-P2 operand "
                                      "0x6F5E4F8C (sdk_map.map_cell) and the 100 B of rows are equal at that delta"),
    (0x6F5AD8E8, 0x6F5AD908, 0x37AD0, "crop box T1/T2 bytes: readers of 0x6F5AD8EC twin 2/2 to 0x6F5E53BC, the 24 B are "
                                      "equal at that delta"),
]
FACE_WHY = ("face-frame area rows: the E-P1 table (two copies 0x6F5AD390 / 0x6F5AD43C, readers 0x6F569419, 0x6F56CD7E, "
            "0x6F56D706) has no counterpart on the E-P2: none of its 16-B rows occurs in E-P2 block 0, the bytes at the AF "
            "table's delta are a ramp table, and the three readers do not twin. Dropped on the E-P2 (face frames are not "
            "clipped to the new aspect windows: cosmetic, face detect is off in MF by #135); camera step C-A7")
BLANK_WHY = ("help picture of code {c}: on the E-P1 element {e} shows the help picture {g}; its E-P2 counterpart (aligned "
             "element {e2}) already shows the blank picture 749 (the E-P2 has no aspect help pictures): nothing to do")


def setup_maps() -> list[str]:
    ev = []
    for c1, c2, n, tails in CHAINS:
        if P1.u16(c1) & 0xF0FF != 0x40FA or P2.u16(c2) & 0xF0FF != 0x40FA:
            raise Refused(f"chain {c1:#x}/{c2:#x}: not movbu (ctx,aN),d0")
        if (P1.u16(c1 + 2), P2.u16(c2 + 2)) != (28274, 28474):
            raise Refused(f"chain {c1:#x}: ctx offsets {P1.u16(c1 + 2)} / {P2.u16(c2 + 2)}")
        local_map(c1 + 4, c2 + 4, n, f"compare chain {c1:#x} / {c2:#x} (the only E-P2 chain of this skeleton "
                                     "on the ctx aspect byte, 3 chains on each body)")
        for t in tails:
            text_match(t, c2, c2 + 0x120, 3, f"tail of chain {c1:#x}")
    for t, site_, w in []:
        r = table_row(site_)
        if r is None:
            raise Refused(f"tail {t:#x}: no #127 row at {site_:#x}")
        text_match(t, r["e_p2"] - w, r["e_p2"] + w, 3, f"tail near the #127 site {site_:#x} -> {r['e_p2']:#x}")
    for a1, n, a2, how in WINDOWS:
        if a2 is None:
            hits = __import__("port_ep2").find2(a1, n)
            if len(hits) != 1:
                raise Refused(f"window {a1:#x}: {len(hits)} masked-run hits")
            a2 = hits[0]
            how += f" (unique loosened masked run at {a2:#x})"
        ev += local_map(a1, a2, n, how)
    for t, site_, w in TAILS:
        r = table_row(site_)
        if r is None:
            raise Refused(f"tail {t:#x}: no #127 row at {site_:#x}")
        text_match(t, r["e_p2"] - w, r["e_p2"] + w, 3, f"tail near the #127 site {site_:#x} -> {r['e_p2']:#x}")
    for t1, t2, n, how in JTABLES:
        hmap = {}
        for k in range(n):
            x, y = P1.u32(t1 + 4 * k), P2.u32(t2 + 4 * k)
            if hmap.setdefault(x, y) != y:
                raise Refused(f"jump table {t1:#x}: entry {k} classes differ")
        for x, y in hmap.items():
            addr(x, y, V, f"handler of the jump tables {t1:#x} / {t2:#x} ({how}): same entries")
        addr(t1, t2, V, how)
    return ev


def jt_port(i: int) -> Port | None:
    o = op1(i)
    for t1, t2, n, how in JTABLES:
        if t1 <= o.a1 < t1 + 4 * n and o.n == 4 and (o.a1 - t1) % 4 == 0:
            k = (o.a1 - t1) // 4
            v2 = T(struct.unpack("<I", o.new)[0])
            return site(i, t2 + 4 * k, struct.pack("<I", v2), V, f"entry {k} of the jump table {t2:#x}: handler "
                        f"{v2:#x}", counterpart=f"entry {k} of the E-P2 table ({how}; handlers map entry by entry)")
    return None


def rel8_port(i: int) -> Port | None:
    """A one-byte edit of a conditional branch's displacement: the E-P2 branch (registered instruction start) gets the
    displacement to the E-P2 counterpart of the new E-P1 target."""
    o = op1(i)
    b = o.a1 - 1
    if o.n != 1 or not 0xC0 <= P1.at(b, 1)[0] <= 0xCA:
        return None
    from port_ep2 import ADDR
    if b not in ADDR:
        return None
    b2 = ADDR[b].a2
    if P2.at(b2, 1) != P1.at(b, 1):
        raise Refused(f"op {i}: E-P2 {b2:#x} opcode {P2.at(b2, 1).hex()}")
    t1 = b + struct.unpack("<b", o.new)[0]
    t2 = T(t1)
    d = t2 - b2
    if not -128 <= d < 128:
        raise Refused(f"op {i}: E-P2 displacement {d}")
    return site(i, b2 + 1, struct.pack("<b", d), ADDR[b].conf, f"branch {b2:#x} -> {t2:#x} (E-P1 {b:#x} -> {t1:#x})",
                counterpart=f"displacement byte of the twinned branch {b2:#x}")


def block_port(i: int) -> Port | None:
    """A code patch at a registered instruction start whose E-P2 bytes differ (registers allocated differently): the
    patch replaces whole E-P2 instructions at a branch target (a case block entry), so it is relocated there."""
    o = op1(i)
    from port_ep2 import ADDR
    if o.a1 not in ADDR or not is_code_patch(i):
        return None
    a2 = ADDR[o.a1].a2
    if not whole(a2, o.n):
        raise Refused(f"op {i}: E-P2 {a2:#x}+{o.n} is not whole instructions")
    return code_site(i, a2, ADDR[o.a1].conf, f"case block entry {a2:#x} ({ADDR[o.a1].how})",
                     counterpart=f"E-P2 case block entry {a2:#x}: {o.n} B of whole instructions, replaced as a unit")


def table_delta_port(i: int) -> Port | None:
    o = op1(i)
    for lo, hi, d, how in TABLE_DELTAS:
        if lo <= o.a1 < hi:
            if P2.at(o.a1 + d, o.n) != o.stock:
                raise Refused(f"op {i}: E-P2 stock at {o.a1 + d:#x} differs")
            return same(i, o.a1 + d, V, how)
    return None


def inblock_port(i: int) -> Port | None:
    """A site inside a case block whose entry is registered: walk both blocks from the entry; the instruction texts up to
    the site must be equal, then the E-P2 stock bytes at the site must equal the E-P1 ones."""
    o = op1(i)
    from port_ep2 import ADDR
    for back in range(1, 16):
        b = o.a1 - back
        if b in ADDR:
            b2 = ADDR[b].a2
            i1 = [x for x in P1.dis(b, back + 8) if x[0] < o.a1]
            i2 = P2.dis(b2, back + 16)[:len(i1) + 1]
            if [t for _, _, t in i1] != [t for _, _, t in i2[:len(i1)]] or i2[len(i1)][0] - b2 != back:
                return None
            a2 = b2 + back
            if P2.at(a2, o.n) != o.stock:
                return None
            return same(i, a2, ADDR[b].conf, f"inside the block from {b2:#x} (same instructions as from E-P1 {b:#x})")
    return None


# ---------------------------------------------------------------------------------------------------------------
# new data and stubs

def transplant(stock1: bytes, new1: bytes, stock2: bytes, words: dict[int, str] | None = None) -> bytes:
    """The E-P1 change applied to the E-P2 copy of the same table: u16 fields the E-P1 build left alone take the E-P2
    stock value, changed ones take the E-P1 new value, translated per `words` {byte offset: 'ptr' | 'gui'}."""
    if len(stock1) != len(new1) or len(stock2) != len(new1):
        raise Refused("transplant: lengths differ")
    out = bytearray(stock2)
    words = words or {}
    k = 0
    while k < len(new1):
        kind = words.get(k)
        if kind == "ptr":
            if new1[k:k + 4] != stock1[k:k + 4]:
                v1 = struct.unpack_from("<I", new1, k)[0]
                try:
                    v2 = T(v1)
                except Unmapped:
                    v2 = elem_ptr(v1)
                out[k:k + 4] = struct.pack("<I", v2)
            k += 4
            continue
        if new1[k:k + 2] != stock1[k:k + 2]:
            v = struct.unpack_from("<H", new1, k)[0]
            out[k:k + 2] = struct.pack("<H", gui_any(v) if kind == "gui" else v)
        k += 2
    return bytes(out)


def rect_port() -> Port:
    """op 329: the LCD rectangle table copy (E-P1 0x6F595288, 90 B, records {code, w, h, x, y}) with codes 5, 6, 8, 9
    set; rebuilt over the E-P2 table 0x6F5CB4C4 (readers 0x6F55D21E / 0x6F55D36F) with the same change."""
    o = op1(329)
    st1, st2 = P1.at(0x6F595288, 90), P2.at(0x6F5CB4C4, 90)
    if st1[:40] != st2[:40]:
        raise Refused("rect tables differ in records 1-4")
    new2 = transplant(st1, o.new, st2)
    return Port(329, 0, placed(o.a1), new2, I, "LCD rectangle table rebuilt over the E-P2 one: records 1-4 equal on "
                "both bodies, records 5/6/8/9 = the E-P1 values (same 320x240 LCD); the E-P2 stock differs from byte 50 "
                "(it holds an extra pair 1024x768 where the E-P1 has 640x436): the slot of LV index 7 keeps the E-P2 value "
                "(I; emulator check A-E4)")


def strip_port() -> Port:
    """op 182: element 2773 (Live Control aspect strip), 168 B = the E-P1 build's records; rebuilt over the E-P2 stock
    element 2773 (aligned, same id) with the E-P1 change transplanted (GUI fields mapped, the list pointer -> 0x6F33B00C
    placed)."""
    o = op1(182)
    e2 = element(2773)
    r1, r2 = ETAB1[2773], ETAB2[e2]
    st1 = P1.at(r1, o.n - 12) + bytes(12)
    words = {}
    for k in range(0, o.n, 24):
        kind = struct.unpack_from("<H", o.new, k)[0]
        words[k + 20] = "ptr"
        if kind in (3, 21):
            words[k + 2] = "gui"
    st2 = P2.at(r2, o.n)
    new2 = transplant(P1.at(r1, o.n), o.new, st2, words)
    return Port(182, 0, placed(o.a1), new2, V, f"element 2773 -> E-P2 {e2}: E-P2 records with the E-P1 change", [])


def list_port(i: int, header: int, kind: str) -> Port:
    """ops 333-336: {code, GUI} u16 pair lists (after `header` header bytes): codes kept, GUIs mapped."""
    o = op1(i)
    out = bytearray(o.new)
    ev = []
    for k in range(header, o.n - 3, 4):
        c, g = struct.unpack_from("<HH", o.new, k)
        g2 = gui_any(g)
        struct.pack_into("<H", out, k + 2, g2)
        ev.append(f"code {c}: {kind} {g} -> {g2}")
    return Port(i, 0, placed(o.a1), bytes(out), V, f"{kind} list, GUIs mapped", ev)


def text_port(i: int) -> Port:
    """A block-1 English text record rewritten in place: the record of the E-P2 text with the same string, if the new
    record fits in the E-P2 record's length."""
    o = op1(i)
    t1 = next(t for t in range(700) if text_record(P1, 0, t) == o.off)
    t2 = text(t1)
    r2 = text_record(P2, 1, t2)
    n2 = 4 + 2 * struct.unpack_from("<H", P2.blocks[1], r2)[0] + 2
    if o.n > n2 and o.n > 4 + 2 * struct.unpack_from("<H", P1.blocks[1], o.off)[0] + 2:
        raise Refused(f"op {i}: text {t1} -> {t2}: {o.n} B over a {n2} B record")
    return site(i, r2, o.new, V, f"English text {t1} -> E-P2 text {t2} (same string), record block 1 {r2:#x}",
                counterpart=f"record of E-P2 text {t2}")


def text_moved_ports() -> list[Port]:
    """ops 411-413: text 547 'A9' -> '2:1' over its record and 2 B of the next one (548 'B0', rewritten as 'B' 2 B
    later, its table entry moved). The same layout holds on the E-P2 when 548's record follows 547's directly."""
    t547, t548 = text(547), text(548)
    r1a, r1b = text_record(P1, 0, 547), text_record(P1, 0, 548)
    r2a, r2b = text_record(P2, 1, t547), text_record(P2, 1, t548)
    if r1b - r1a != r2b - r2a:
        raise Refused("texts 547 / 548: records not laid out alike on the E-P2")
    o411, o412, o413 = op1(411), op1(412), op1(413)
    entry2 = TEXT_TABLE[1] + 16 * t548
    ptr1 = struct.unpack("<I", o413.new)[0]
    ptr2 = ptr1 - TEXT_C[0] - r1b + r2b + TEXT_C[1]
    return [site(411, r2a + (o411.off - r1a), o411.new, V, f"text 547 -> E-P2 {t547} record", counterpart="same layout"),
            site(412, r2a + (o412.off - r1a), o412.new, V, f"text 548 -> E-P2 {t548} moved record", counterpart="same layout"),
            site(413, entry2, struct.pack("<I", ptr2), V, f"text-table entry of E-P2 text {t548} -> the moved record",
                 counterpart="entry word 0 of the E-P2 text")]


ICONS2 = 0x6F344000                  # E-P2 pocket B: the six new aspect bitmaps and their records (0xFF in stock)
ICON_OPS = {  # E-P1 bitmap op -> (E-P1 image id, size index 0 small / 1 large)
    419: (1176, 0), 425: (1176, 1), 422: (1178, 0), 427: (1179, 0 + 1), 424: (1179, 0), 426: (1178, 1)}


def icon_ports() -> list[Port]:
    """Block-1 bitmaps: the E-P1 build juggles the new XPN / 21:9 / 2:1 bitmaps (and their records) over the old ones
    and over help pictures 1242 / 1244 next to them; the E-P2 has no help pictures between its icons (1286, 1117-1121
    are packed back to back, 124 B slots, the new XPN small bitmap needs 128 B). E-P2 design: each new bitmap (E-P1 bytes,
    same format and size) and a new 12-B record in pocket B (block 0, uncached alias 0xAF.. as the stock table uses),
    the six image-table entries of E-P2 images 1118 / 1120 / 1121 repointed (block 1). I: the draw engine reading a
    picture from block-0 RAM is untried (emulator check A-E5, camera C-A5; fallback in the spec)."""
    out, at = [], ICONS2
    rec_of = {}
    for i, (g1, sz) in ICON_OPS.items():
        o = op1(i)
        data_ = o.new
        if i == 427:            # the large 50x35 slot op of 1179 holds the '21:9' picture (the E-P1 swap of slots)
            g1 = 1178
        if i == 426:
            g1 = 1179
        w, h = (29, 20) if sz == 0 else (50, 35)
        d_at = at
        if set(P2.at(at, len(data_) + 16)) != {0xFF}:
            raise Refused(f"icon block {at:#x} is not free")
        rec = struct.pack("<HHIB", w, h, d_at + ALIAS, 0) + bytes(3)
        blob_ = data_ + bytes((-len(data_)) % 4) + rec
        rec_of[(image(g1), sz)] = d_at + len(data_) + (-len(data_)) % 4 + ALIAS
        out.append(Port(i, 0, at, blob_, I, f"new bitmap of E-P1 image {g1} ({'SL'[sz]}, {w}x{h}, {len(data_)} B) + its "
                        f"record, in E-P2 pocket B", [], resolved=False))
        at += len(blob_)
    ents = []
    for j, i in enumerate((414, 415, 416, 417, 418)):
        pass
    # table entries: E-P2 images 1118 (XPN), 1120 (21:9), 1121 (2:1), small and large: 3 x 8 B
    tab = lambda g2: IMG_TABLE[1] - IMG_BASE + 8 * (g2 - IMG_FIRST[1])
    P = lambda v: struct.pack("<I", v)
    x, t2, t1 = image(1176), image(1178), image(1179)
    out.append(site(414, tab(x), P(rec_of[(x, 0)]) + P(rec_of[(x, 1)]), I, f"image table: E-P2 {x} (XPN) small + large",
                    counterpart=f"entry of E-P2 image {x}"))
    out.append(site(416, tab(t2), P(rec_of[(t2, 0)]) + P(rec_of[(t2, 1)]), I, f"image table: E-P2 {t2} (21:9)",
                    counterpart=f"entry of E-P2 image {t2}"))
    out.append(site(418, tab(t1), P(rec_of[(t1, 0)]) + P(rec_of[(t1, 1)]), I, f"image table: E-P2 {t1} (2:1)",
                    counterpart=f"entry of E-P2 image {t1}"))
    for i, why in ((415, "large entry of 1176: written with its small entry (op 414's 8 B)"),
                   (417, "large entry of 1178: written with its small entry (op 416's 8 B)"),
                   (420, "record of 1176 large: the new record sits after its bitmap in pocket B"),
                   (421, "record of 1176 small: new record in pocket B"), (423, "record of 1178 small: new record in pocket B")):
        out.append(drop(i, why))
    return out


def ports() -> list[Port]:
    """Every aspect op, by the rules of the module docstring."""
    setup_maps()
    out: list[Port] = []
    done: set[int] = set()
    special = {329: rect_port, 182: strip_port}
    lists = {333: (4, "strip icon"), 334: (4, "value text"), 335: (0, "icon"), 336: (0, "icon")}
    for i in OPS:
        o = op1(i)
        if i in special:
            out.append(special[i]())
        elif i in lists:
            out.append(list_port(i, *lists[i]))
        elif i in (219, 220, 324, 350):
            out.append(drop(i, FACE_WHY))
        elif i in (192, 193, 339):
            e1, c = {192: (2144, 8), 193: (2145, 9), 339: (2142, 6)}[i]
            g = struct.unpack("<12H", P1.at(ETAB1[e1], 24))[1]
            out.append(drop(i, BLANK_WHY.format(c=c, e=e1, g=g, e2=element(e1))))
        elif i in (211, 212, 213):
            out.append(text_port(i))
        elif i in (411, 412, 413) or 414 <= i <= 427:
            continue
        elif o.free:
            if o.a1 < 0x6F1B6200:          # pocket A: the stubs; pocket B: data
                out.append(code(i, V, "aspect stub (pocket A, identical address), jumps back through the twinned tails"))
            else:
                out.append(data(i, V, "aspect data"))
        elif elem_of(o.a1):
            out.append(element_port(i))
        else:
            pt = None
            for rule in (same_port, jt_port, rel8_port, block_port, inblock_port, table_delta_port):
                pt = rule(i)
                if pt:
                    break
            pt = pt or run_port(i, 0x1000) or curated(i)
            if pt is None:
                raise Unmapped(f"aspect op {i} {o.a1:#x}: no rule takes it")
            out.append(pt)
        RESOLVED[o.a1] = (out[-1].a2, out[-1].conf) if out[-1].a2 else (None, "-")
    out += text_moved_ports()
    out += icon_ports()
    from port_ep2 import not_ref
    not_ref(0x6F32DEBE, 0x6F33DED7, "data, not code: the u16 record table 0x6F32DEA0.. (2e01 0900 0000 0f00 ... dc19 "
                                    "0001 0001), the `dc` is the low byte of 0x19DC (as area_film's 0x6F32DFEE)")
    return out


def curated(i: int) -> Port | None:
    """Pointer sites the rules above do not take, each with its evidence."""
    o = op1(i)
    P = lambda v: struct.pack("<I", v)
    if i in (330, 331):        # imm32 of `mov 0x6F595288,aN` in the two LV set-ups -> the rebuilt rectangle table
        a2 = {330: 0x6F55D220, 331: 0x6F55D371}[i]
        if P2.at(a2, 4) != P(0x6F5CB4C4):
            raise Refused(f"op {i}: E-P2 {a2:#x} does not hold the rect table address")
        return site(i, a2, P(T(struct.unpack("<I", o.new)[0])), V, "imm32 of `mov 0x6F5CB4C4,aN` -> the rebuilt table",
                    counterpart="the two E-P2 references to the rectangle table 0x6F5CB4C4 (aligned search), in the "
                                "twinned LV set-ups 0x6F55D216 / 0x6F55D36D")
    if i == 183:               # value record of setting 396 (E-P2 398): values pointer
        a2 = 0x6F4D5B3C
        item = P2.u16(a2 - 4)
        if item != 398:
            raise Refused(f"op 183: E-P2 record at {a2 - 4:#x} is item {item}")
        return site(i, a2, P(T(struct.unpack("<I", o.new)[0])), V, "value record of IMAGE ASPECT (E-P2 setting 398): "
                    "values -> the 8-value list", counterpart=f"E-P2 value record {a2 - 4:#x} {{398, ...}}")
    if i == 317:               # the u16 icon list E-P1 0x6F4054A4 (icons 1173-1179, 1172, 1389): code 9's icon
        lo, n = 0x6F4054A4, 9
        want = b"".join(struct.pack("<H", image(v)) for v in struct.unpack(f"<{n}H", P1.at(lo, 2 * n)))
        hits = [P2.base + k for k in range(0, len(P2.b0) - len(want), 2) if P2.b0[k:k + len(want)] == want]
        if len(hits) != 1:
            raise Refused(f"op 317: {len(hits)} E-P2 hits of the translated icon list")
        a2 = hits[0] + (o.a1 - lo)
        return site(i, a2, struct.pack("<H", image(struct.unpack("<H", o.new)[0])), V,
                    f"icon list entry of code 9 -> E-P2 image {image(struct.unpack('<H', o.new)[0])}",
                    counterpart=f"the only E-P2 place of the 9 icons translated by bitmap ({hits[0]:#x})")
    if i == 194:               # element-table slot 2773
        e2 = element(2773)
        return site(i, ELEM_TABLE[1] + 4 * e2, P(T(struct.unpack("<I", o.new)[0])), V,
                    f"element-table slot {e2} -> the rebuilt strip", counterpart=f"slot {e2} of the E-P2 element table")
    return None


def survey() -> None:
    from collections import Counter
    c = Counter()
    for d in setup_maps():
        print("constant differs:", d)
    for i in OPS:
        o = op1(i)
        kind = "free" if o.free else ("block1" if o.block else None)
        if kind is None:
            if elem_of(o.a1):
                try:
                    element_port(i)
                    kind = "element"
                except (Refused, Unmapped) as ex:
                    kind = f"element?"
                    print(i, hex(o.a1), "element:", ex)
            else:
                try:
                    pt = same_port(i)
                    kind = "same" if pt else "left"
                    if pt:
                        RESOLVED[o.a1] = (pt.a2, pt.conf)
                except (Refused, Unmapped) as ex:
                    print(i, hex(o.a1), "same_port:", ex)
                    kind = "left"
        c[kind] += 1
    for i in OPS:
        o = op1(i)
        if not o.free and not o.block and not elem_of(o.a1) and o.a1 not in RESOLVED:
            pt = None
            for rule in (jt_port, rel8_port, block_port):
                try:
                    pt = rule(i)
                except (Refused, Unmapped) as ex:
                    print(i, rule.__name__, "refused:", ex)
                if pt:
                    break
            pt = pt or run_port(i, 0x1000)
            if pt:
                RESOLVED[o.a1] = (pt.a2, pt.conf)
                c["run"] += 1
                c["left"] -= 1
                continue
            r = table_row(o.a1)
            print(i, "left", hex(o.a1), o.n, r and (hex(r["e_p2"]), r["conf"]), o.note[:80])
    for i in OPS:
        o = op1(i)
        if o.free or o.block:
            kind = "free" if o.free else "block1"
            r = table_row(o.a1)
            print(i, kind, hex(o.a1), o.n, r and (hex(r["e_p2"]), r["conf"]), o.note[:80])
    print(c)


if __name__ == "__main__":
    import port_ep2
    from collections import Counter
    port_ep2.setup_placement()
    if "--survey" in sys.argv:
        survey()
    else:
        ps = ports()
        print(Counter(p.conf for p in ps), len(ps), "ports")
        for p in ps:
            print(p.i, hex(p.a2) if p.a2 else "dropped", p.conf, p.how[:110])
