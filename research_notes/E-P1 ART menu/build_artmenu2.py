"""E-P1 2.6 issue #123: the ART dial opens the full Custom Menu with PEAKING, PEAKING LVL and ZEBRA enabled (e-p1-v26-artmenu2), 2026-12-08.

    python3 -I build_artmenu2.py [out-spec]        (default: builds/e-p1-v26-artmenu2.json)

The spec is e-p1-v25's op list, with its 0x205E0 start-up op replaced by the 2.6 one (digit 6, taken from e-p1-v26-fl08), plus five ops:
  1 variant op   0x6F3E1FBB `bra 0x6F3E1FE0` -> `bra 0x6F3E1FDB` in the Custom Menu variant function 0x6F3E1F60: dial on ART
                 (setting 168 == 1 and 408 != 0) returns variant 0 (screen 5, ctx table 0x6F4BDF30 entry 26) instead of 2 (screen 7, entry 28)
  3 record ops   the grey-condition records of items 30 ZEBRA, 264 PEAKING and 399 PEAKING LVL (table 0x6F3E7DAC, 12 B each: u32 item,
                 u32 list pointer, u8 count): each loses predicate 8 (= ART) from its list of predicate ids
  1 list op      the new predicate list [3, 4, 9, 10, 11] (ZEBRA's; PEAKING's and PEAKING LVL's [4, 9, 10, 11] is its tail), 5 B at 0x6F3304C0 (0xFF in stock)
README.md has the evidence.
"""
import json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x6F191420                    # block 0 load address: offset = address - BASE
VARIANT_BRA = 0x6F3E1FBB             # `bra` that ends the ART branch of the variant function
BRA_STOCK, BRA_NEW = 0x6F3E1FE0, 0x6F3E1FDB   # mov 2,d0 (variant 2)  ->  clr d0 (variant 0)
LISTS = 0x6F3304C0                   # new predicate lists
ART = 8                              # predicate 0x6F35DB4E: setting 168 == 1 and 408 == 1
# item -> (record address in the table 0x6F3E7DAC, 12 B: {u32 item, u32 ptr, u8 n, 3 pad}; stock list pointer, stock list, new list); the longest list first, so the others can share its tail
ITEMS = {
    30:  (0x6F3E85D4, 0x6F3E7BFE, [3, 4, 8, 9, 10, 11], [3, 4, 9, 10, 11]),             # ZEBRA
    264: (0x6F3E8364, 0x6F3E7B00, [4, 8, 9, 10, 11], [4, 9, 10, 11]),                   # PEAKING
    399: (0x6F3E8580, 0x6F3E7BDC, [4, 8, 9, 10, 11], [4, 9, 10, 11]),                   # PEAKING LVL
}


def layout():
    """{item: address of its new list} and the bytes of all new lists, packed from LISTS in item order of ITEMS; a list that already occurs
    in the bytes so far (equal, or the tail of an earlier one) is shared."""
    where, blob = {}, b""
    for item, (_, _, _, new) in ITEMS.items():
        raw = bytes(new)
        i = blob.find(raw)
        if i < 0:
            i = len(blob)
            blob += raw
        where[item] = LISTS + i
    return where, blob


def op(addr, old, new, note):
    assert len(old) == len(new)
    return {"block": 0, "offset": f"0x{addr - BASE:X}", "expect": old.hex(), "new": new.hex(), "note": note}


def variant_op():
    old = bytes([0xCA, BRA_STOCK - VARIANT_BRA])
    new = bytes([0xCA, BRA_NEW - VARIANT_BRA])
    return op(VARIANT_BRA, old, new,
              "0x6F3E1FBB in the Custom Menu variant function 0x6F3E1F60 (mask 8, the only caller is the Custom tab handler 0x6F3BC9A7 at 0x6F3BC9FD, item 2107): "
              "the ART branch (168 == 1, 408 != 0) `bra 0x6F3E1FE0` (mov 2,d0 = variant 2 = ctx entry 28 = screen 7) -> `bra 0x6F3E1FDB` (clr d0, then "
              "`cmp 83,d1` with d1 = 408 = 1 falls to the return: variant 0 = ctx entry 26 = screen 5). SCN keeps variant 1 (screen 6), movie ART "
              "(168 != 1, setting 35 in 78..83) keeps variant 2 (screen 7), P/A/S/M and iAUTO keep 0")


def cond_ops():
    where, _ = layout()
    out = []
    for item, (rec, ptr, old, new) in ITEMS.items():
        out.append(op(rec + 4, struct.pack("<IB", ptr, len(old)), struct.pack("<IB", where[item], len(new)),
                      f"grey-condition record of item {item} (0x{rec:08X}): list 0x{ptr:08X} {old} -> 0x{where[item]:08X} {new}; "
                      f"predicate {ART} (ART) removed, the order is irrelevant (the first true predicate greys the row)"))
    return out


def list_op():
    _, blob = layout()
    return op(LISTS, b"\xff" * len(blob), blob,
              "predicate list [3, 4, 9, 10, 11] for ZEBRA (30); PEAKING (264) and PEAKING LVL (399) point at its tail [4, 9, 10, 11] (byte ids into the table 0x6F3E7780, read through the record pointers only)")


def ops(v25, fl08):
    digit = next(o for o in fl08 if o["offset"] == "0x205E0")
    out = [digit if o["offset"] == "0x205E0" else o for o in v25]
    assert out.count(digit) == 1 and len(out) == len(v25)
    return out + [variant_op(), list_op()] + cond_ops()


def spec(v25, fl08):
    return {"name": "e-p1-v26-artmenu2",
            "description": "E-P1 1.4, 2.6 issue #123 alone on 2.5: with the dial on ART the Custom Menu is the full screen 5 (the P/A/S/M menu; stock ART opens the reduced "
                           "screen 7) and its PEAKING row (v25; with sa-both2 also PEAKING LVL and ZEBRA) is enabled, not greyed by the ART predicate. One branch in 0x6F3E1F60, "
                           "three grey-condition records, 5 B of list at 0x6F3304C0. BULB FOCUSING and BRACKETING show in ART greyed (stock logic); SCN, movie ART and iAUTO menus are stock. "
                           "Replaces e-p1-v26-artmenu (its byte only changed the group enabled-state, not the screen). research_notes/E-P1 ART menu/. FIRMWARE shows BODY 2.6. Not camera-tested, not pinned.",
            "stock": v25["stock"], "stock_sha256": v25["stock_sha256"], "ops": ops(v25["ops"], fl08["ops"])}


def main(out=None):
    v25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    fl08 = json.loads((ROOT / "builds/e-p1-v26-fl08.json").read_text())
    s = spec(v25, fl08)
    p = Path(out) if out else ROOT / "builds/e-p1-v26-artmenu2.json"
    p.write_text(json.dumps(s, indent=1) + "\n")
    print(f"{p}: {len(s['ops'])} ops")


if __name__ == "__main__":
    main(*sys.argv[1:2])
