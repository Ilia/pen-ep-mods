"""E-P1 2.6 issue #120: focus mode MF behaves as FACE DETECT OFF (e-p1-v26-fdmf), 2026-12-08.

    python3 -I build_fdmf.py [out-spec]        (default: builds/e-p1-v26-fdmf.json)

The spec is e-p1-v25's op list, with its 0x205E0 start-up op replaced by the 2.6 one (digit 6, taken from e-p1-v26-fl08), plus
  1 stub `fdget` (fdget.S, 25 B) at 0x6F32E3D0 (0xFF in stock)
  4 call sites that read FACE DETECT (prm 0x9111) through the settings getter 0x6F1C0401: the 4-byte displacement of
    `dd <disp> c0 0c` (call getter,[d2,d3],12) now points at `fdget`; fdget returns 0 when the focus mode copy 0x601F79A5 is 1 (MF)
    and otherwise tail-calls the getter. See README.md for what each site is and why the other readers stay stock.
"""
import json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x6F191420                        # block 0 load address: offset = address - BASE
GETTER = 0x6F1C0401                      # settings getter (d0 = prm, a0 = 0, d1 = index)
STUB = 0x6F32E3D0                        # fdget
STUB_LEN = 25
MODE = 0x601F79A5                        # TakeFcs +1: copy of prm 0xC021 (0 S-AF, 1 MF, 2 C-AF)
FD_PRM = 0x9111                          # FACE DETECT, setting 362
SITES = {                                # call getter after `mov 37137,d0 / mov 0,a0 / clr d1`
    0x6F2116DD: "face start / draw predicate 0x6F2116D3 (type 1 and type 6 messages to the face engine task; 5 callers)",
    0x6F219B3F: "exposure packet fill 0x6F219B36 (field +83 = face detect for AE)",
    0x6F235A55: "exposure packet fill 0x6F235A4C (field +83)",
    0x6F2530CB: "packet fill 0x6F2530C2 (byte 14)",
}
CALL_TAIL = bytes.fromhex("c00c")        # regs [d2,d3], frame 12


def rel32(at, to):
    return struct.pack("<i", to - at)


def stub():
    """fdget.S, byte for byte (the test assembles the .S and compares)."""
    return (b"\xfc\xa8" + struct.pack("<I", MODE)            # movbu (MODE),d0
            + b"\xa0\x01"                                    # cmp 1,d0
            + b"\xc8\x0d"                                    # beq +13 -> clr d0
            + b"\xfc\xcc" + struct.pack("<I", FD_PRM)        # mov 37137,d0
            + b"\xdc" + rel32(STUB + 16, GETTER)             # jmp getter (tail call: the site's frame is the getter's)
            + b"\x00"                                        # clr d0
            + b"\xdf\xc0\x0c")                               # ret [d2,d3],12


def site_op(at, why):
    old, new = b"\xdd" + rel32(at, GETTER) + CALL_TAIL, b"\xdd" + rel32(at, STUB) + CALL_TAIL
    return {"block": 0, "offset": f"0x{at - BASE:X}", "expect": old.hex(), "new": new.hex(),
            "note": f"fdmf: 0x{at:08X} call 0x6F1C0401 (FACE DETECT, prm 0x9111) -> call fdget 0x6F32E3D0, same frame [d2,d3],12: {why}"}


def ops(v25, fl08):
    digit = next(o for o in fl08 if o["offset"] == "0x205E0")
    out = [digit if o["offset"] == "0x205E0" else o for o in v25]
    assert out.count(digit) == 1 and len(out) == len(v25)
    code = stub()
    assert len(code) == STUB_LEN
    out.append({"block": 0, "offset": f"0x{STUB - BASE:X}", "expect": "ff" * STUB_LEN, "new": code.hex(),
                "note": "fdget: d0 = 0 and no getter call when 0x601F79A5 == 1 (MF); else d0 = 0x9111 and jmp 0x6F1C0401 (research_notes/E-P1 face detect MF/fdget.S)"})
    out += [site_op(a, w) for a, w in SITES.items()]
    return out


def spec(v25, fl08):
    return {"name": "e-p1-v26-fdmf",
            "description": "E-P1 1.4, 2.6 issue #120 alone on 2.5: focus mode MF behaves as FACE DETECT OFF (no face engine, no face task, no face boxes, "
                           "the overlay plane is free for peaking and zebra); the stored FACE DETECT value is never written; S-AF, C-AF and S-AF+MF stay stock. "
                           "Stub 0x6F32E3D0 (25 B), four call sites retargeted. research_notes/E-P1 face detect MF/. FIRMWARE shows BODY 2.6. Not camera-tested, not pinned.",
            "stock": v25["stock"], "stock_sha256": v25["stock_sha256"], "ops": ops(v25["ops"], fl08["ops"])}


def main(out=None):
    v25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    fl08 = json.loads((ROOT / "builds/e-p1-v26-fl08.json").read_text())
    s = spec(v25, fl08)
    p = Path(out) if out else ROOT / "builds/e-p1-v26-fdmf.json"
    p.write_text(json.dumps(s, indent=1) + "\n")
    print(f"{p}: {len(s['ops'])} ops")


if __name__ == "__main__":
    main(*sys.argv[1:2])
