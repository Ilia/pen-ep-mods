"""Full-size E085 labels on the camera-tested positioned BODY 2.7."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked
from native_font import glyphs

PARENT = "d0f3d2e10a8cb98ef749ba0edd964d56fe8c9652a4b449b386c596486be724f1"
PIN = "9f615516c8f720e74eac2f66eb1eafc786cbac49ef155b4230b3763bcf289f0f"
COMMIT, OSD = 0x6E89068D, 0x6EA77020


def combine(main, resources):
    ops = source("e-p3-v27-ten-position", PARENT)
    code, display = link(marks=True, bank=True, live=True, bus=True, lcd=True, steady=True,
                         frame=True, smooth=True, count=True, positioned=True, native=True)
    index, tables = glyphs(resources)

    def gap(address, data, note):
        return checked(main, address, b"\xff" * len(data), data, note)

    ops[517] = gap(TICK, code, "Prepare full-size labels in sync with the private marks")
    ops[671] = gap(0x6EA6CD80, index, "Native glyph offsets and LCD widths")
    for address, data in tables.items():
        ops.append(gap(address, data, "E085 shaded glyph columns for the shooting OSD"))
    ops.append(gap(0x6EA75030, bytes(12), "Tile keys, OSD ownership and palette state"))
    ops.append(gap(OSD, display, "Follow the stock InfoOff timer and check only the displayed name rows"))
    ops.append(checked(main, COMMIT, bytes.fromhex("fca4e8cb3460"), pack("<BiB", 0xDC, OSD - COMMIT, 0xCB),
                       "Apply labels after the stock palette upload"))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    blocks = unpack(stock)[0]
    ops = combine(blocks[0].code, blocks[1].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("unexpected native label image")
    return dict(name="e-p3-v27-ten-native", stock=name, stock_sha256=digest,
                description="#211 E-P3 BODY 2.7: full-resolution Battery % and Film name follow shooting icons; narrower one-line redraw.",
                ops=ops, sha256=PIN)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
