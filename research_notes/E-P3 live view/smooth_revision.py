"""BODY 1.D: smooth the 1.X meter and omit the duplicate MF shooting target."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, STATE, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PARENT = "222989934342496a95b47a2be1acdb978171cc60895a111102d26f7885147e69"
OVERLAY = "efbeaa5243d11a11ed5cf99a88895d373212171a6fba05834ed45d2ef988b5f9"
PIN = "b854ef9a87cf29c0072e5c41b24f481d76df88e6d8f5ee2027bf655e059efd03"
DRAW = 0x6F013471
FRAME_INPUT = 0x6E8904BE


def build():
    ops = source("e-p3-v27-controls-frame", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    main = unpack(stock)[0][0].code
    code = link(marks=True, live=True, bus=True, lcd=True, steady=True, frame=True, smooth=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected smooth overlay")
    ops[8].update(new="%X.D\0".encode("utf-16le").hex(), note="Display BODY 1.D in Setup > Firmware")
    ops[515] = checked(main, TICK, b"\xff" * len(code), code, "Smooth the MF frame and retain peaking and Zebra colours during HALF")
    ops[516] = checked(main, STATE, b"\xff" * 44, bytes(44), "Widget state and two preceding contrast samples")
    call = pack("<BiBB", 0xDD, 0x6EA6DE00 - DRAW, 0xF0, 40)
    ops.append(checked(main, DRAW, bytes.fromhex("dd7ffdfcfff028"), call,
                       "Skip only the shooting bracket in MF with Focus meter enabled"))
    ops.append(checked(main, FRAME_INPUT, bytes.fromhex("70a000c819"),
                       pack("<Bi", 0xDC, 0x6EA6DE60 - FRAME_INPUT),
                       "Keep a published MF meter during HALF when the native frame pointer clears"))
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.D differs from the smooth meter trial")
    return dict(name="e-p3-v27-controls-smooth", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.D. Smooth MF frame without the duplicate shooting target. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
