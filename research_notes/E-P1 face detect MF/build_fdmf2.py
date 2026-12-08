"""E-P1 2.6 issue #122: FACE DETECT is OFF and greyed while the focus mode is MF (e-p1-v26-fdmf2), 2026-12-08.

    python3 -I build_fdmf2.py [out-spec]        (default: builds/e-p1-v26-fdmf2.json)

The spec is e-p1-v25's op list, with its 0x205E0 start-up op replaced by the 2.6 one (digit 6, taken from e-p1-v26-fl08), plus
  1 block of code (fdmf2.S, 69 B at 0x6F32E3B2, 0xFF in stock): `fdget2` and `cnd16`
  5 call sites of the settings getter 0x6F1C0401 -> `fdget2` (4-byte displacement of `dd <disp> c0 0c`): the four face-engine / exposure
    reads of fdmf and the info getter's own call 0x6F34CEEE (menu row, Live Control, info icon, face frame code)
  1 function-table slot: grey-rule condition 16 (only item 362 uses it) -> `cnd16`
See README.md, section fdmf2.
"""
import json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x6F191420                        # block 0 load address: offset = address - BASE
GETTER = 0x6F1C0401                      # settings getter (d0 = prm, a0 = 0, d1 = index)
INFO = 0x6F34CA1E                        # info getter (d0 = setting id)
COND16 = 0x6F35DB34                      # stock condition 16: setting 35 == 67
SLOT16 = 0x6F3E77C0                      # function table 0x6F3E7780, slot 16
CODE = 0x6F32E3B2                        # fdget2
FD_LEN = 42
CND = CODE + FD_LEN                     # cnd16 0x6F32E3DC
CODE_LEN = 69
FD_PRM = 0x9111                          # FACE DETECT, setting 362
AF_ID = 36                               # AF mode setting (prm 0xC021): 0 S-AF, 1 MF, 2 C-AF
SITES = {                                # call getter,[d2,d3],12
    0x6F2116DD: "face start / draw predicate 0x6F2116D3 (type 1 and type 6 messages to the face engine task; 5 callers)",
    0x6F219B3F: "exposure packet fill 0x6F219B36 (field +83 = face detect for AE)",
    0x6F235A55: "exposure packet fill 0x6F235A4C (field +83)",
    0x6F2530CB: "packet fill 0x6F2530C2 (byte 14)",
    0x6F34CEEE: "info getter 0x6F34CEEC (every read of a setting by id: menu row, Live Control, info icon, face frame code)",
}
CALL_TAIL = bytes.fromhex("c00c")        # regs [d2,d3], frame 12


def rel32(at, to):
    return struct.pack("<i", to - at)


def code():
    """fdmf2.S, byte for byte (the test assembles the .S and compares)."""
    a = CODE
    fd = (b"\xfc\xc8" + struct.pack("<I", FD_PRM)                # cmp 0x9111,d0
          + b"\xc9\x1b"                                          # bne stock
          + b"\x87" + b"\xf1\xd2"                                # mov d1,d3 ; mov a0,d2
          + b"\x80" + bytes([AF_ID])                              # mov 36,d0
          + b"\xdd" + rel32(a + 13, INFO) + CALL_TAIL            # call info,[d2,d3],12
          + b"\xa0\x01"                                          # cmp 1,d0
          + b"\xc8\x10"                                          # beq off
          + b"\xfc\xcc" + struct.pack("<I", FD_PRM)              # mov 0x9111,d0
          + b"\x8d" + b"\xf1\xe8"                                # mov d3,d1 ; mov d2,a0
          + b"\xdc" + rel32(a + 33, GETTER)                      # stock: jmp getter (tail call)
          + b"\x00" + b"\xdf\xc0\x0c")                           # off: clr d0 ; ret [d2,d3],12
    assert len(fd) == FD_LEN
    c = CND
    cnd = (b"\xf8\xfe\xfc"                                        # add -4,sp
           + b"\x80" + bytes([AF_ID])                              # mov 36,d0
           + b"\xdd" + rel32(c + 5, INFO) + CALL_TAIL            # call info,[d2,d3],12
           + b"\xa0\x01"                                          # cmp 1,d0
           + b"\xc8\x0a"                                          # beq out
           + b"\xfc\xdc" + struct.pack("<I", COND16)              # mov cond16,a0
           + b"\xf0\xf0"                                          # calls (a0)
           + b"\xdf\x00\x04")                                     # out: ret [],4
    return fd + cnd


def site_op(at, why):
    old, new = b"\xdd" + rel32(at, GETTER) + CALL_TAIL, b"\xdd" + rel32(at, CODE) + CALL_TAIL
    return {"block": 0, "offset": f"0x{at - BASE:X}", "expect": old.hex(), "new": new.hex(),
            "note": f"fdmf2: 0x{at:08X} call 0x6F1C0401 (FACE DETECT prm 0x9111 and every other setting) -> call fdget2 0x6F32E3B2, same frame [d2,d3],12: {why}"}


def ops(v25, fl08):
    digit = next(o for o in fl08 if o["offset"] == "0x205E0")
    out = [digit if o["offset"] == "0x205E0" else o for o in v25]
    assert out.count(digit) == 1 and len(out) == len(v25)
    blob = code()
    assert len(blob) == CODE_LEN
    out.append({"block": 0, "offset": f"0x{CODE - BASE:X}", "expect": "ff" * CODE_LEN, "new": blob.hex(),
                "note": "fdmf2 code: fdget2 (prm 0x9111 reads 0 while info(36) == 1, else the stock getter) and cnd16 (grey condition: setting 36 == 1, else stock condition 16) "
                        "(research_notes/E-P1 face detect MF/fdmf2.S)"})
    out += [site_op(a, w) for a, w in SITES.items()]
    out.append({"block": 0, "offset": f"0x{SLOT16 - BASE:X}", "expect": struct.pack("<I", COND16).hex(), "new": struct.pack("<I", CND).hex(),
                "note": "fdmf2: grey-rule function table slot 16 (stock 0x6F35DB34, setting 35 == 67; used by item 362 only) -> cnd16 0x6F32E3DC"})
    return out


def spec(v25, fl08):
    return {"name": "e-p1-v26-fdmf2",
            "description": "E-P1 1.4, 2.6 issue #122 alone on 2.5 (replaces fdmf): while the AF mode is MF, FACE DETECT reads OFF everywhere (face engine, face task, exposure packets, menu row, "
                           "Live Control, info icon) and its item is greyed by the stock rule engine, so the menu, Live Control and Fn cannot change it; the stored value is never written; "
                           "S-AF, C-AF and S-AF+MF stay stock. 69 B at 0x6F32E3B2, five call displacements, one table slot. research_notes/E-P1 face detect MF/. "
                           "FIRMWARE shows BODY 2.6. Not camera-tested, not pinned.",
            "stock": v25["stock"], "stock_sha256": v25["stock_sha256"], "ops": ops(v25["ops"], fl08["ops"])}


def main(out=None):
    v25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    fl08 = json.loads((ROOT / "builds/e-p1-v26-fl08.json").read_text())
    s = spec(v25, fl08)
    p = Path(out) if out else ROOT / "builds/e-p1-v26-fdmf2.json"
    p.write_text(json.dumps(s, indent=1) + "\n")
    print(f"{p}: {len(s['ops'])} ops")


if __name__ == "__main__":
    main(*sys.argv[1:2])
