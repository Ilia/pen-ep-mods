# UNFINISHED (parked 2026-12-11). Ops 29-111 passed `--areas area_base,area_film --check` (81 ops). The rebuilt
# route A menu data (ops 112-133) and burst block (134-139) were added last and have NOT been run yet. Ops 5 and 430
# (live-view hook) belong to area_sa. See README.md.
"""Film looks (ep1-film-mod tables and labels), SD loader (LOOKS/ARTn.LUT), per-slot settings, route A (Picture Mode 7-12
in P/A/S/M), Picture Mode lists, burst block, ART live-view jump table, vignette: E-P1 ops 29-139 except 5 (the live-view
hook, area_sa). Every E-P2 address is read from the E-P2 stock here or carries its evidence in the addr() call."""
import struct

from port_ep2 import (ALIAS, P1, P2, TEXT_C, TEXT_TABLE, Port, Refused, addr, code, code_site, data, drop, element,
                      element_fixed, fix, gui, located, not_ref, op1, same, setting, site, text, text_record, twin)

V, I = "V", "I"

# ---------------------------------------------------------------------------------------------------------------
# ep1-film-mod tables: each site lies inside a run of identical bytes of 1 KB or more whose E-P1 -> E-P2 delta is the
# #127 pair / anchor / fuzzy answer (0xD514 for the curve block 0x6F2F7B60-0x6F2FF574, 0xD554 for the wheel / matrix /
# WB block 0x6F302988-0x6F302D80).
TABLES = {29: 0x6F308488, 30: 0x6F307A88, 31: 0x6F30BE88, 32: 0x6F3102A4, 33: 0x6F3102B0, 34: 0x6F30FEDC,
          35: 0x6F308288, 36: 0x6F307888, 37: 0x6F30BC88, 38: 0x6F31028C, 39: 0x6F310298, 40: 0x6F31000A,
          41: 0x6F310274, 42: 0x6F310280, 43: 0x6F30BA88, 47: 0x6F30B888, 48: 0x6F31025C, 49: 0x6F310268,
          50: 0x6F30C288, 51: 0x6F30C888, 52: 0x6F30FEE0, 53: 0x6F30C088, 54: 0x6F3102BC, 55: 0x6F3102C8,
          63: 0x6F305074}


def identical_run(a1: int, a2: int, n: int) -> int:
    """Length of the run of equal bytes on both bodies that holds [a1, a1+n) / [a2, a2+n)."""
    lo = hi = 0
    while P1.at(a1 - lo - 1, 1) == P2.at(a2 - lo - 1, 1):
        lo += 1
    while P1.at(a1 + hi, 1) == P2.at(a2 + hi, 1):
        hi += 1
    return lo + hi if hi >= n else 0


def table_port(i: int, a2: int) -> Port:
    o = op1(i)
    run = identical_run(o.a1, a2, o.n)
    if run < 1024 or a2 - o.a1 not in (0xD514, 0xD554):
        raise Refused(f"op {i}: identical run {run} B, delta {a2 - o.a1:#x}")
    addr(o.a1, a2, V, f"inside a {run} B identical run, delta {a2 - o.a1:#x} (= #127 pair/anchor answer)")
    return same(i, a2, V, f"table inside a {run} B run identical on both bodies, delta {a2 - o.a1:#x}")


# ---------------------------------------------------------------------------------------------------------------
# English labels (block 1): the record of the E-P1 text is replaced; the E-P2 text with the same string (text())
LABELS = (44, 45, 46, 56, 57, 58)


def label_port(i: int) -> Port:
    o = op1(i)
    t1 = next(t for t in range(700) if text_record(P1, 0, t) == o.off)
    t2 = text(t1)
    r2 = text_record(P2, 1, t2)
    return site(i, r2, o.new, V, f"English text {t1} -> E-P2 text {t2} (same string, id alignment), record block 1 {r2:#x}")


def text_ram(v1: int) -> int:
    """Register a block-1 RAM address of the E-P1 (English text-table entry or text record, cached alias) and return the
    E-P2 one: entry t -> entry text(t), record of t -> record of text(t)."""
    off1 = v1 + ALIAS - TEXT_C[0]
    if TEXT_TABLE[0] <= off1 < TEXT_TABLE[0] + 16 * 700 and (off1 - TEXT_TABLE[0]) % 16 == 0:
        t1 = (off1 - TEXT_TABLE[0]) // 16
        v2 = TEXT_C[1] + TEXT_TABLE[1] + 16 * text(t1) - ALIAS
        return addr(v1, v2, V, f"English text-table entry of text {t1} -> entry of E-P2 text {text(t1)}")
    t1 = next((t for t in range(700) if text_record(P1, 0, t) == off1), None)
    if t1 is None:
        raise Refused(f"{v1:#x}: not a text-table entry or text record")
    v2 = TEXT_C[1] + text_record(P2, 1, text(t1)) - ALIAS
    return addr(v1, v2, V, f"English record of text {t1} -> record of E-P2 text {text(t1)}")


# ---------------------------------------------------------------------------------------------------------------
# Call sites of the stock settings getter that read a prm the stubs replace: (op, E-P2 site). The E-P2 site is the
# #127 answer (pair / call / fuzzy); here the call is checked to load the same prm into d0 and to have the same masked
# bytes (code_site).
GETTER_SITES = {72: 0x6F21EF04, 73: 0x6F57F49A, 74: 0x6F55B3BD, 75: 0x6F55B318, 76: 0x6F21F04C, 77: 0x6F57F54B,
                78: 0x6F55B3FC, 79: 0x6F55B357, 80: 0x6F21F020, 81: 0x6F57F51D, 82: 0x6F55B215,
                98: 0x6F21F006, 99: 0x6F57F4D6, 100: 0x6F55B200, 101: 0x6F55C114, 102: 0x6F569A10, 104: 0x6F20AD63,
                105: 0x6F20B0D1, 106: 0x6F20B386, 107: 0x6F21F128, 108: 0x6F57F573, 109: 0x6F55B2C3,
                110: 0x6F55B411, 111: 0x6F595616}


def prm_before(body, a: int) -> int | None:
    """The prm loaded by the nearest `mov imm32,d0` (fc cc) before the call at a, when the decode from it lands on a and
    nothing between writes d0."""
    for k in range(6, 20):
        if body.at(a - k, 2) != b"\xfc\xcc":
            continue
        ins = body.dis(a - k, k)
        if sum(len(b) for _, b, _ in ins) == k and not any(t.endswith(",d0") or t == "clr d0" for _, _, t in ins[1:]):
            return struct.unpack("<I", body.at(a - k + 2, 4))[0]
    return None


def getter_site(i: int, a2: int, what: str) -> Port:
    o = op1(i)
    prm1, prm2 = prm_before(P1, o.a1), prm_before(P2, a2)
    if prm1 is None or prm1 != prm2:
        raise Refused(f"op {i}: prm {prm1} at E-P1 {o.a1:#x}, {prm2} at E-P2 {a2:#x}")
    return code_site(i, a2, V, f"getter call reading prm {prm1:#x} (same prm in d0 on both bodies, masked bytes "
                               f"equal, #127 site) -> {what}")


def ports() -> list[Port]:
    out = [table_port(i, a2) for i, a2 in TABLES.items()]
    out += [label_port(i) for i in LABELS]
    out += promist()
    out += lv_jump_table()
    out += loader()
    out += vignette()
    out += route_a()
    # stock_refs_into hits on the new film bytes, each read by disassembly: none is a reference
    not_ref(0x6F1ACB3D, 0x6F1B3A57, "inside the kernel pointer table 0x6F1ACB20.. (words 0x6006ABxx / 0x6F1Axxxx); the "
                                    "`cc` is byte 1 of the word 0x6F1ACCC8 (#127 s6.1: the 0x6F1B3A57 'reference')")
    not_ref(0x6F1BBB48, 0x6F1B3DAA, "byte 1 of `mov 33378,d0` (fccc62820000) at 0x6F1BBB47, not an instruction start")
    not_ref(0x6F23CA9C, 0xAF33C408, "the aligned word spans `cmp 8,d2; bcs; cmp 19,d3` (aa08 c433 af13) in code "
                                    "0x6F23CA9B, not a pointer")
    not_ref(0x6F32DFEE, 0x6F33E007, "data, not code: a table of u16 records (2e01 0900 0000 0f00 ... dc19 0001 0001) "
                                    "whose zero runs decode as `clr d0`; the `dc` is the low byte of the u16 0x19DC "
                                    "(checked 2026-12-23)")
    return out


def promist():
    """PRO-MIST (SOFT FOCUS slot) blend weights 150/106 -> 218/... in the live-view set-up and in the still post-pass."""
    located(0x6F534A53, 0x1B, 0x6F55F693, "#127 fuzzy candidate 0x6F55F694 - 1")
    located(0x6F56F86A, 0x27, 0x6F59CB7E, "#127 fuzzy candidate 0x6F59CB8D; inside the Soft Focus post-pass "
                                          "0x6F59CA41 that the E-P2 dispatcher calls for 69/78")
    out = []
    for i in (59, 60, 61, 62):
        out.append(same(i, addr_of_operand(op1(i).a1), V, "immediate of `mov 150,d0` / `mov 106,d0`; the instructions "
                                                    "around it match on both bodies (twin) and the masked run is unique"))
    return out


def addr_of_operand(a1: int) -> int:
    """E-P2 address of a byte inside an E-P1 instruction whose start is registered (twin pairs register starts)."""
    from port_ep2 import ADDR
    for k in range(0, 6):
        if a1 - k in ADDR:
            return ADDR[a1 - k].a2 + k
    raise Refused(f"{a1:#x}: no registered instruction start")


def lv_jump_table():
    """ART live-view jump table: E-P1 0x6F595A98 (codes 69-84, one reference 0x6F531DA3), E-P2 0x6F5CBDA0 (codes 69-88,
    reference 0x6F55C1AD in the only E-P2 match of `cmp 69 / blt / cmp N / bgt / add -69 / asl2 / mov T,a0 / mov (d1,a0),a0
    / jmp (a0)` whose handler classes agree with the E-P1 ones for all 16 shared codes)."""
    t1, t2 = 0x6F595A98, 0x6F5CBDA0
    e1 = [P1.u32(t1 + 4 * k) for k in range(16)]
    e2 = [P2.u32(t2 + 4 * k) for k in range(16)]
    m = {}
    for x, y in zip(e1, e2):
        if m.setdefault(x, y) != y:
            raise Refused("ART LV jump table classes differ")
    if len(set(m.values())) != len(m):
        raise Refused("ART LV jump table: two E-P1 handlers on one E-P2 handler")
    for x, y in m.items():
        addr(x, y, V, "ART LV handler: the same entries of both jump tables (16 shared codes)")
    out = []
    for i in (64, 65):
        o = op1(i)
        k = (o.a1 - t1) // 4
        new_tgt = m[(e1[k] & ~0xFF) | o.new[0]]
        if new_tgt >> 8 != e2[k] >> 8:
            raise Refused(f"op {i}: the new handler is not in the low byte")
        out.append(site(i, t2 + 4 * k, bytes([new_tgt & 0xFF]), V,
                        f"entry of code {69 + k}: Pin Hole handler {e2[k]:#x} -> POP ART handler {new_tgt:#x}",
                        counterpart="low byte of the same entry of the E-P2 table (handler addresses differ)"))
    return out


def loader():
    out = []
    # SD loader externals
    located(0x6F222BC8, 0x2F, 0x6F2299DC, "sector-layer mount: writes the card-ready flag")   # 0x602090CC -> E-P2
    located(0x6F1F74F7, 0x18, 0x6F1FC964, "pair map; one caller on each body")              # pipeline cache clear
    for s, n, a2 in ((0x6F2259BD, 0x21, 0x6F22C785), (0x6F225BA7, 0x49, 0x6F22C96F), (0x6F228F86, 0x20, 0x6F22FD65)):
        twin(s, a2, n)            # the whole-file read path is the same on the E-P2 (request layout)
    addr(0x6F1BC9E7, 0x6F1BCBCE, V, "file-service RPC client: #127 callers method (342 / 298 callers, same `call "
                                    "...,[d2,d3,a2,a3],76` form) and the E-P2 file-task init 0x6F22FAB6 (twin of "
                                    "0x6F228CE0 from 0x6F228D05) creates its queue from the id cell 0x6F1AC86C, which "
                                    "36 of the client's callers load (E-P1: queue 0x22660EA5, 37 callers)")
    o = op1(83)
    q = o.a1 + o.new.find(bytes.fromhex("fccca50e6622"))
    fixes = {q: fix("mov 577113765,d0", "movhu (0x6f1ac86c),d0",
                    "E-P2 queue ids are kernel cells: the file-service queue is the u16 at 0x6F1AC86C (file-task init "
                    "0x6F22FAB6); E-P2 callers of the RPC client load it the same way")}
    out.append(code(83, V, "SD loader (loader6.s): card-ready 0x60415CF8, RPC 0x6F1BCBCE with the E-P2 file queue cell, "
                           "cache clear 0x6F1FC964; trampoline jmp 0x6F1B1F20 (area_sa)", fixes))
    for i in (66, 67, 68, 69, 70):
        out.append(data(i, V, "loader constants (pocket A, identical address)"))
    o84 = op1(84)
    for k in range(6):
        for f in (9, 10):
            text_ram(struct.unpack_from("<I", o84.new, 44 * k + 4 * f)[0] - ALIAS)
    out.append(data(84, V, "per-slot descriptor: curves / wheels / matrix / WB at the E-P2 table addresses, English "
                           "text-table entries and stock record pointers of the E-P2 texts"))
    out.append(data(85, V, "vignette slot records (the loader still writes them; nothing reads them on the E-P2)"))
    out.append(code(71, V, "per-slot settings stub (D2: 0x6F33C300)"))
    for i in range(72, 83):
        out.append(getter_site(i, GETTER_SITES[i], "per-slot settings stub 0x6F33C300"))
    return out


VIG_WHY = ("vignette from the LUT file dropped on the E-P2: the stub (vig.s) enters the Pin Hole post-pass 0x6F56F8A3 at "
           "six inner points and needs its frame ([d2,d3,a2,a3],48, ctx in d2, struct in d3). The E-P2 post-pass 0x6F59CF33 "
           "is a different build of it: frame 52, ctx in d3, struct pointer at (8,sp), extra cache calls 0x6F2A3E97 / "
           "0x6F2A3E45 around the apply, and the E-P2 dispatcher 0x6F59BEEF has two more art codes (86, 88) in the "
           "chain the site-A patch rewrites. A port is a rewrite of vig.s against the E-P2 frame, not a relocation "
           "(follow-up). Stock Pin Hole (CINE 800) keeps its vignette with the op-63 table.")


def vignette():
    return [drop(i, VIG_WHY) for i in (86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96)]


def route_a():
    out = [code(97, V, "route A getter stub (pocket A, identical address); film looks are raw 8-13 on the E-P2",
                route_a_stub_fixes())]
    out += route_a_menu()
    out += burst()
    for i in range(98, 112):
        if i == 103:
            out.append(drop(103, "no E-P2 counterpart: the E-P1 code 0x6F1FE500-0x6F1FFC00 holding this call (with the "
                                 "WB-gain caller 0x6F1FEE49 and three more prm-0xC011 reads) is absent on the E-P2 (pair "
                                 "map 0x6F1FE500 -> 0x6F20406E, 0x6F1FFC00 -> 0x6F20417F); the WB-gain function "
                                 "0x6F2027DA / 0x6F206CC6 has 9 callers on the E-P1 and 8 on the E-P2, 21 vs 18 prm-0xC011 "
                                 "getter reads"))
            continue
        out.append(getter_site(i, GETTER_SITES[i], "route A stub 0x6F1B2200"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Route A menu data and the burst block: rebuilt from the E-P2 tables with the E-P1 recipe (research_notes/E-P1 art
# filters in PASM/a2_spec.py and burst/burst_block.py), because the E-P2 PICTURE MODE list has a 7th stock entry
# (raw value 7, code 7, listed first) and the E-P2 drive rules have Diorama (code 86) rules. The film looks are raw
# values / codes 8-13 on the E-P2 (7-12 on the E-P1): the route A stub compares against 8 (fixes below), the burst
# rules and the op-52 list use 8-13.
PM_FIRST2 = 8                                  # first film-look raw value / code on the E-P2
ART = (70, 69, 71, 72, 74, 73)                 # film look k -> art code (route A stub table, unchanged)
NAMES1 = (117, 114, 116, 118, 119, 115)        # E-P1 text GUI ids of the six names (LEICA M .. CINE 800)
FREE1 = (1241, 1242, 1243, 1244, 536, 537)     # E-P1 free element ids for the six value elements
EL2, EMPTY1, EMPTY2 = 0x6F487FF0, 0x6F45A2F0, 0x6F4878D4
VREC2, OP52_2 = 0x6F4D4954, 0x6F48E858         # E-P2 value-list record and op-52 entry of PICTURE MODE (setting 175)
MENU2 = 0x6F33B100                             # E-P2 home of the rebuilt route A menu data
BURST2 = 0x6F33E000                            # E-P2 home of the rebuilt burst block


def u16s(body, a: int, n: int) -> tuple:
    return struct.unpack(f"<{n}H", body.at(a, 2 * n))


def route_a_stub_fixes() -> dict:
    o = op1(97)
    return {o.a1 + 0x11: fix("cmp 7,d0", "cmp 8,d0", "E-P2 raw Picture Mode 7 is a stock mode; film looks are 8-13"),
            o.a1 + 0x39: fix("add -7,d0", "add -8,d0", "film look index = raw value - 8 on the E-P2")}


def pm_values() -> tuple[bytes, bytes, int]:
    """values (13 x 64 B), codes (13 x u32), E-P2 stock count."""
    s2 = setting(174)
    item, flags, vals, codes, n, width = struct.unpack("<HHIIHH", P2.at(VREC2, 16))
    if (item, flags, width) != (s2, 0x80, 0x40) or n % 64:
        raise Refused(f"E-P2 PICTURE MODE value record {VREC2:#x}: {item, flags, n, width}")
    k = n // 64
    v2 = [P2.u32(vals + 64 * j) for j in range(k)]
    c2 = [P2.u32(codes + 4 * j) for j in range(k)]
    if k != 7 or max(v2) != PM_FIRST2 - 1 or max(c2) != PM_FIRST2 - 1:
        raise Refused(f"E-P2 PICTURE MODE values {v2} codes {c2}: not the 7 stock modes the port expects")
    new_v = P2.at(vals, n) + b"".join(struct.pack("<I", PM_FIRST2 + j) + bytes(60) for j in range(6))
    new_c = P2.at(codes, 4 * k) + struct.pack("<6I", *range(PM_FIRST2, PM_FIRST2 + 6))
    return new_v, new_c, k


def route_a_menu() -> list[Port]:
    s2 = setting(174)
    new_v, new_c, k = pm_values()
    # op-52 list: stock kind-1 records, 6 new kind-1 records (codes 8-13 -> new value elements), stock kind-22 records
    item, lst, cnt, keyfn = struct.unpack("<IIII", P2.at(OP52_2, 16))
    if item != s2 or cnt != 11:
        raise Refused(f"E-P2 op-52 entry {OP52_2:#x}: {item} {cnt}")
    recs = [P2.at(lst + 12 * j, 12) for j in range(cnt)]
    kinds = [struct.unpack_from("<H", r)[0] for r in recs]
    if kinds != [1] * k + [22] * 4:
        raise Refused(f"E-P2 op-52 list kinds {kinds}")
    free2 = []
    for e1 in FREE1:
        e2 = element(e1)
        if P1.u32(0x6F45AA0C + 4 * e1) != EMPTY1 or P2.u32(EL2 + 4 * e2) != EMPTY2:
            raise Refused(f"element {e1} -> {e2}: not a free (empty-list) slot on both bodies")
        free2.append(e2)
    op52 = b"".join(recs[:k]) + b"".join(struct.pack("<HHII", 1, 0, PM_FIRST2 + j, e)
                                         for j, e in enumerate(free2)) + b"".join(recs[k:])
    # value elements: copy of the code-0 value element with the name's text GUI
    code0 = next(struct.unpack_from("<HHII", r)[3] for r in recs if struct.unpack_from("<HHI", r) == (1, 0, 0))
    tmpl = P2.at(P2.u32(EL2 + 4 * code0), 48)
    if u16s(P2, P2.u32(EL2 + 4 * code0), 8)[:3] != (8, 45, 220) or tmpl[24:] != bytes(24) or \
            struct.unpack_from("<H", tmpl, 12)[0] != s2:
        raise Refused(f"E-P2 code-0 value element {code0}: unexpected shape")
    names2 = [gui(g) for g in NAMES1]
    velems = []
    for g in names2:
        x = bytearray(tmpl)
        struct.pack_into("<H", x, 8, g)
        velems.append(bytes(x))
    popup = pm_popup(names2, k)
    # layout at MENU2
    blobs, at = [], MENU2
    for i, b in zip((112, 113, 114, 115), (new_v, new_c, op52, popup)):
        blobs.append((i, at, b))
        at += (len(b) + 15) // 16 * 16
    for j, b in enumerate(velems):
        blobs.append((116 + j, at, b))
        at += 48
    if at > 0x6F33C300:
        raise Refused(f"route A menu data ends {at:#x}, into the D2 stubs")
    out = []
    for i, a2, b in blobs:
        addr(op1(i).a1, a2, V, "start of the rebuilt route A blob")
        out.append(Port(i, 0, a2, b, V, f"route A menu data rebuilt from E-P2 tables ({len(b)} B; E-P1 {op1(i).n} B)"))
    P = lambda v: struct.pack("<I", v)
    va, ca = blobs[0][1], blobs[1][1]
    out.append(site(122, VREC2 + 4, P(va), V, "PICTURE MODE value list -> 13 values (stock 7 + 8..13)",
                    counterpart=f"values pointer of the E-P2 record {VREC2:#x} (setting {s2}, flags 0x80, width 64)"))
    out.append(site(123, VREC2 + 8, P(ca), V, "PICTURE MODE display codes -> 13",
                    counterpart="codes pointer of the same record"))
    out.append(site(124, VREC2 + 12, struct.pack("<H", len(new_v)), V, f"value list size {64 * k} -> {len(new_v)} B",
                    counterpart="size field of the same record"))
    out.append(site(125, OP52_2 + 4, P(blobs[2][1]), V, "op-52 current-value list of PICTURE MODE -> 17 records",
                    counterpart=f"list pointer of the E-P2 op-52 entry {OP52_2:#x} (setting {s2}, 11 records)"))
    out.append(site(126, OP52_2 + 8, P(len(op52) // 12), V, "op-52 count 11 -> 17", counterpart="count of the same entry"))
    pop2 = element_fixed(363, 363, "E-P2 row 362 {8,49, 365, 363} names 363 as its pop-up; header {21,62}, title GUI 438")
    out.append(site(127, EL2 + 4 * pop2, P(blobs[3][1]), V, "element 363 (PICTURE MODE pop-up) -> 13 entries, 5 per page",
                    counterpart="element-table slot 363 of the E-P2"))
    for i, e1, e2, (_, a2, _) in zip(range(128, 134), FREE1, free2, blobs[4:]):
        out.append(site(i, EL2 + 4 * e2, P(a2), V, f"free element {e1} -> E-P2 {e2}: the row's value text of a film look",
                        counterpart=f"E-P2 slot {e2} (aligned to {e1}) points at the empty list {EMPTY2:#x} like the E-P1"))
    return out


def pm_popup(names2: list[int], k: int) -> bytes:
    """Copy of the E-P2 pop-up 363 with 6 more slots / rows (idx 7-12) and names, as a2_spec.py built the E-P1 one."""
    a = P2.u32(EL2 + 4 * 363)
    r = []
    while True:
        rec = P2.at(a + 24 * len(r), 24)
        r.append(rec)
        if rec == bytes(24):
            break
    H = [struct.unpack("<12H", x) for x in r]
    nslot = 2 + k
    if H[0][:2] != (21, 62) or H[1][0] != 3 or any(h[:3] != (8, 43, 150) for h in H[2:nslot]) or \
            H[-2][:2] != (21, 52) or len(r) != 2 + k + 2 * k + k + 2:
        raise Refused("E-P2 pop-up 363: unexpected layout")
    first_pair, first_name = nslot, nslot + 2 * k
    if H[first_name][:3] != (8, 45, 216) or H[first_pair][:3] != (8, 43, 150) or H[first_pair][4] != 0:
        raise Refused("E-P2 pop-up 363: pair / name templates")

    def put(rec, **f):
        x = bytearray(rec)
        for fld, v in f.items():
            struct.pack_into("<H", x, 2 * int(fld[1:]), v)
        return bytes(x)

    idx = range(k, k + 6)
    slots = r[2:nslot] + [put(r[2], f3=38 + 32 * (i % 5), f4=i) for i in idx]
    extra = [put(r[first_pair], f3=38 + 32 * (i % 5), f4=i) for i in idx]      # no arrow: no sub-settings
    names = r[first_name:first_name + k] + [put(r[first_name], f3=54 + 32 * (i % 5), f4=g, f6=i)
                                            for i, g in zip(idx, names2)]
    return b"".join([r[0], r[1]] + slots + r[first_pair:first_name] + extra + names + [r[-2], r[-1]])


def burst() -> list[Port]:
    """Drive rules: block sequential in P/A/S/M with a film look (PICTURE MODE 8-13 on the E-P2) and in ART 70/71/72,
    plus the dependency {PICTURE MODE -> 2053}. Rebuilt from the E-P2 rule list (50 rules, Diorama 86 included)."""
    S = {s: setting(s) for s in (168, 65, 261, 174, 35, 5)}
    entry = 0x6F4BE9F8
    item, alt, rules, nr = struct.unpack("<HHIH", P2.at(entry, 10))
    if (item, alt, nr) != (2053, 2000, 50):
        raise Refused(f"E-P2 rule entry {entry:#x}: {item, alt, nr}")

    def rule(j):
        cp, nc, _, mp, nm, _ = struct.unpack("<IHHIHH", P2.at(rules + 16 * j, 16))
        return [u16s(P2, cp + 8 * q, 2) for q in range(nc)], mp

    def find(conds):
        hits = [j for j in range(nr) if rule(j)[0] == conds]
        if len(hits) != 1:
            raise Refused(f"E-P2 rule {conds}: {hits}")
        return hits[0]

    r_off = find([(S[168], 1), (S[35], 69), (S[261], 0), (S[65], 0)])
    r_on = find([(S[168], 1), (S[35], 69), (S[261], 1), (S[65], 0)])
    bulb1 = find([(S[261], 1), (S[5], 32768), (S[65], 0)])
    if find([(S[261], 0), (S[65], 0)]) != bulb1 + 1:
        raise Refused("E-P2 rules: the generic anti-shock-off rule does not follow the bulb rules")
    map_off, map_on = rule(r_off)[1], rule(r_on)[1]
    stock = [P2.at(rules + 16 * j, 16) for j in range(nr)]
    conds_at = BURST2 + 16 * (nr + 18)
    conds, mine = bytearray(), []
    for pm in range(PM_FIRST2, PM_FIRST2 + 6):
        for a in (0, 1):
            p = conds_at + len(conds)
            for it, v in ((S[168], 0), (S[65], 0), (S[261], a), (S[174], pm)):
                conds += struct.pack("<HHI", it, v, 0)
            mine.append(struct.pack("<IHHIHH", p, 4, 0, map_on if a else map_off, 8, 0))
    for code_ in (70, 71, 72):
        for j in (r_off, r_on):
            cp, nc = struct.unpack("<IH", stock[j][:6])
            cs = bytearray(P2.at(cp, 8 * nc))
            struct.pack_into("<H", cs, 8 * 1 + 2, code_)          # cond 1 is (35, 69)
            mine.append(struct.pack("<I", conds_at + len(conds)) + stock[j][4:])
            conds += cs
    new_rules = stock[:bulb1 + 1] + mine + stock[bulb1 + 1:]
    dep_tab, nd = 0x6F4A953C, 47
    dep_at = conds_at + len(conds)
    list_at = dep_at + 12 * (nd + 1)
    blob_ = b"".join(new_rules) + bytes(conds) + P2.at(dep_tab, 12 * nd) + \
        struct.pack("<HHIHH", S[174], 0, list_at, 1, 0) + struct.pack("<HH", 2053, 0)
    burst_model(blob_, len(new_rules), conds_at, dep_at, nd + 1, S)
    # the dependency lookup: E-P1 0x6F3957A8.. twin E-P2 0x6F3BE1B6 up to the two `cmp 46/47,d2`
    located(0x6F3957A8, 0x1E, 0x6F3BE1B6, "#127 pair 0x6F3BE1BF for 0x6F3957B1")
    if P2.at(0x6F3BE1BF, 6) != bytes.fromhex("fcdd") + struct.pack("<I", dep_tab) or \
            P2.at(0x6F3BE1D4, 2) != bytes([0xAA, nd]) or P2.at(0x6F3BE1D7, 2) != bytes([0xAA, nd]):
        raise Refused("E-P2 dependency lookup: table / count operands not where expected")
    addr(op1(134).a1, BURST2, V, "start of the rebuilt burst block")
    P = lambda v: struct.pack("<I", v)
    return [Port(134, 0, BURST2, blob_, V, f"burst block rebuilt from the E-P2 rules ({len(new_rules)} rules, "
                                          f"{len(blob_)} B; E-P1 2200 B)"),
            site(135, entry + 4, P(BURST2), V, "rule entry 2053: rules pointer",
                 counterpart=f"E-P2 rule entry {entry:#x} {{2053, 2000, {rules:#x}, 50}}"),
            site(136, entry + 8, struct.pack("<H", len(new_rules)), V, f"rule count 50 -> {len(new_rules)}",
                 counterpart="count of the same entry (E-P2 50 stock rules, E-P1 48)"),
            site(137, 0x6F3BE1C1, P(dep_at), V, "imm32 of mov 0x6F4A953C,a1 (dependency table)",
                 counterpart="twin of E-P1 0x6F3957B1 (located)"),
            site(138, 0x6F3BE1D5, bytes([nd + 1]), V, "cmp 47,d2 (loop bound) -> 48", counterpart="E-P2 count is 47"),
            site(139, 0x6F3BE1D8, bytes([nd + 1]), V, "cmp 47,d2 (not-found test) -> 48", counterpart="E-P2 count 47")]


def burst_model(blob_: bytes, nr: int, conds_at: int, dep_at: int, nd: int, S: dict) -> None:
    """The checks of burst_block.py on the new E-P2 data: first matching rule wins, the map gives the new drive."""
    def at(a, n):
        return blob_[a - BURST2:a - BURST2 + n] if BURST2 <= a < BURST2 + len(blob_) else P2.at(a, n)

    def match(st):
        for j in range(nr):
            cp, nc, _, mp, nm, _ = struct.unpack("<IHHIHH", at(BURST2 + 16 * j, 16))
            if all(st.get(struct.unpack("<H", at(cp + 8 * q, 2))[0]) == struct.unpack("<H", at(cp + 8 * q + 2, 2))[0]
                   for q in range(nc)):
                return dict(struct.unpack("<HH", at(mp + 4 * q, 4)) for q in range(nm))
        return None

    def st(mode, pm, a=0, bulb=False, dial=0, movie=0):
        return {S[168]: dial, S[65]: movie, S[35]: mode, S[261]: a, S[174]: pm, S[5]: 32768 if bulb else 0}
    SEQ, ASEQ, ASGL = 1, 13, 12
    for pm in range(PM_FIRST2, PM_FIRST2 + 6):
        assert match(st(4, pm))[SEQ] == 0 and SEQ not in match(st(4, pm)).values(), pm
        assert match(st(4, pm, 1))[ASEQ] == ASGL, pm
        assert match(st(4, pm))[4] == 4, pm
    for pm in range(1, PM_FIRST2):
        assert match(st(4, pm))[SEQ] == SEQ, pm                 # stock modes (E-P2 1-7) keep bursts
    assert match(st(4, 9, bulb=True))[4] == 0                   # bulb still wins
    for c in (69, 70, 71, 72, 73, 74, 86):
        assert match(st(c, 2, dial=1))[SEQ] == 0, c             # ART (and Diorama): no bursts
    assert match(st(79, 9, movie=1))[4] == 4                    # movie rule as before
    deps = {}
    for j in range(nd):
        key, _, lp, n, _ = struct.unpack("<HHIHH", at(dep_at + 12 * j, 12))
        deps[key] = [struct.unpack("<H", at(lp + 2 * q, 2))[0] for q in range(n)]
    assert deps[S[174]] == [2053] and deps[S[35]][:2] == [24, 2053], deps.get(S[174])
