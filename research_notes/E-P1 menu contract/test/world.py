"""A small synthetic image with the shapes of the real tables (element pointer table, op-52 and item tables, three groups, screen 5's states), so the
library's unit tests run in milliseconds. The real image is tested in test_menu_build.py."""
import struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import menu
from menu import B, P16, P32

SIZE0, SIZE1 = menu.CLAIM[1] - B, 0x230000
TBL, N_EL = 0x6F45AA0C, 40
EL_AT = 0x6F400000                               # element i at EL_AT + 0x100 i
OP52_OLD, ITEMS_OLD = 0x6F460E60, 0x6F4616D2
LIST_AT = 0x6F46F000
S_TBL, S_MAP, P3_AT, P4_AT = 0x6F32E400, 0x6F33B800, 0x6F33C000, 0x6F33C100
NSTATES = 16
# states: (state, tab word 4, item or group id, map value)
HEADERS = {0: ("A", 2107), 6: ("E", 2111), 10: ("F", 2112)}
ROWS = {"A": [(1, 36), (2, 264), (3, 399)], "E": [(7, 90), (8, 175)], "F": [(11, 24), (12, 273), (13, 176)]}
LISTS = {2: 4, 3: 5, 7: 9, 12: 14, 13: 15}       # row state -> list state


def put(buf, a, data):
    buf[a - B:a - B + len(data)] = data


def element(buf, eid, nrec=2):
    """Element eid: nrec non-zero records and the end record; slot of the old table points to it."""
    a = EL_AT + 0x100 * eid
    put(buf, a, b"".join(bytes([8, eid % 250 + 1, k + 1]) + bytes(21) for k in range(nrec)) + bytes(24))
    put(buf, TBL + 4 * eid, P32(a))


def world() -> menu.Image:
    c0, c1 = bytearray(b"\xff" * SIZE0), bytearray(SIZE1)
    put(c0, menu.ELEM_CELL, P32(TBL))
    put(c0, menu.ELEM_COUNT, P32(N_EL))
    for i in range(N_EL):
        element(c0, i, 1 + i % 3)
    put(c0, menu.END_IMM, P32(menu.OLD_END))
    put(c0, menu.OP52_REF, P32(OP52_OLD))
    put(c0, menu.OP52_COUNT, bytes([3]))
    put(c0, OP52_OLD, b"".join(P32(0x100 | k, 0x6F000000 + k, k + 1, 0) for k in range(3)))
    for r in menu.ITEMS_REFS:
        put(c0, r, P32(ITEMS_OLD))
    put(c0, ITEMS_OLD, P16(264, 5, 399, 7, 273, 9, 2000, 0))
    # groups: items lists at LIST_AT (packed: each followed by its flags and then the next list)
    at = LIST_AT
    for g, t in menu.GROUPS.items():
        items = [r[1] for r in ROWS[g]]
        put(c0, t, P32(2107 + menu.TAB[g], at, len(items), at + 2 * len(items)))
        put(c0, at, P16(*items) + P16(*[1] * len(items)))
        at += 4 * len(items)
    # screen 5
    put(c0, menu.DESC, P32(NSTATES, 0, S_TBL, P3_AT, P4_AT))
    put(c0, menu.STATE_MAP_CELL, P32(S_MAP))
    flat = [r[0] for g in ("A", "E", "F") for r in ROWS[g]]
    for k, s in enumerate(flat):
        w = [0] * 13
        w[0], w[2] = flat[k - 1], flat[(k + 1) % len(flat)]
        put(c0, S_TBL + 52 * s, P32(*w))
    for s, (g, gid) in HEADERS.items():
        put(c0, S_TBL + 52 * s, P32(*([0, 0, 0, 0, 0xFFFF] + [0] * 8)))
        put(c0, S_MAP + 4 * s, P32((menu.TAB[g] + 1) << 16))
    p3, p4 = [P32(s << 16 | gid) for s, (g, gid) in HEADERS.items()], []
    for g in ("A", "E", "F"):
        for k, (s, item) in enumerate(ROWS[g], 1):
            w = list(struct.unpack("<13I", bytes(c0[S_TBL + 52 * s - B:S_TBL + 52 * s - B + 52])))
            w[4] = menu.TAB[g]
            w[6] = w[8] = LISTS.get(s, 0xFFFF)
            put(c0, S_TBL + 52 * s, P32(*w))
            put(c0, S_MAP + 4 * s, P32((menu.TAB[g] + 1) << 16 | k << 8))
            p3.append(P32(s << 16 | item))
            if s in LISTS:
                ls = LISTS[s]
                put(c0, S_TBL + 52 * ls, P32(0x200000 | ls, 0, 0x200000 | ls, 0, s, 0, 0xFFFF, 0, s, 0, s, 0, 0x6C))
                put(c0, S_MAP + 4 * ls, P32((menu.TAB[g] + 1) << 16 | k << 8 | 1))
                p4.append(P32(ls << 16 | item))
    put(c0, P3_AT, b"".join(p3) + P32(2000))
    put(c0, P4_AT, b"".join(p4) + P32(2000))
    # text table (block 1): entries 0..4 at TEXT_TABLE, records back to back from 0x1000
    at = 0x1000
    for k, t in enumerate(["AB", "SLOW", "XY", "LONGER", "Z"]):
        rec = menu.text_record(t)
        c1[at:at + len(rec)] = rec
        c1[menu.TEXT_TABLE + 16 * k:menu.TEXT_TABLE + 16 * k + 4] = struct.pack("<I", at + menu.TEXT_BASE)
        at += len(rec)
    return menu.Image(bytes(c0), bytes(c1), bytes(c0), bytes(c1))


def apply_ops(code0: bytes, code1: bytes, stock0: bytes, stock1: bytes, ops: list[dict]) -> tuple[bytes, bytes]:
    """tools/make.py's op semantics on two plain blocks (expect checked against the evolving image, a byte touched twice refused)."""
    import hashlib
    cs, st, seen = [bytearray(code0), bytearray(code1)], [stock0, stock1], set()
    for o in ops:
        k, off = o["block"], int(o["offset"], 16)
        new = bytes.fromhex(o["new"]) if "new" in o else b"".join(
            bytes.fromhex(p["hex"]) if "hex" in p else st[k][int(p["copy"], 16):][:p["length"]] for p in o["parts"])
        exp = bytes(cs[k][off:off + len(new)])
        if "expect" in o:
            assert exp.hex() == o["expect"], f"expect mismatch at {off:#x}"
        else:
            assert hashlib.sha256(exp).hexdigest() == o["expect_sha256"], f"sha mismatch at {off:#x}"
        for i, v in enumerate(new):
            assert (k, off + i) not in seen, f"two ops touch {off + i:#x}"
            if v != exp[i]:
                seen.add((k, off + i))
        cs[k][off:off + len(new)] = new
    return bytes(cs[0]), bytes(cs[1])
