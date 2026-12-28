"""Build BODY 1.B: E085 menu-controlled shooting aids on BODY 1.M."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, E085, ROOT, STATE, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked
from row_popup import link_popup, link_text, menu_ops

IMAGE = "e69e6ed32ef0862e6bec3d3960495c62244dd3cc0cd3b3f3c4549b212bc34acf"


def combine(main, code, rows):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected switched overlay image")
    ops = source("e-p3-v27-meter", "6976852fe5e8f82f3605ec56fb333b7c59ffce90f2dc0d5e772e8332436b6a31")
    ops[8].update(new="%X.B\0".encode("utf-16le").hex(), note="BODY 1.B in the extended reset copy")
    for at, data, note in [(TICK, code, "Menu-controlled film name, MF meter and battery percentage"),
                           (STATE, bytes(32), "Overlay, meter, ADC sample, battery filter and icon state")]:
        index, = [i for i, edit in enumerate(ops) if not edit["block"] and int(edit["offset"], 16) == at - E085]
        ops[index] = checked(main, at, b"\xff" * len(data), data, note)
    for at, entry, original, note in [
        (0x6E733DDE, 0x80, "f8ba08f1e3", "Observe startup ADC result"),
        (0x6E734370, 0xB0, "83cd5a0c0000", "Observe periodic ADC result"),
        (0x6EBC88C3, 0xE0, "08dd5c2fcaff0004", "Keep native warnings and yield to a visible percentage"),
    ]:
        old = bytes.fromhex(original)
        jump = pack("<Bi", 0xDC, TICK + entry - at).ljust(len(old), b"\xcb")
        ops.append(checked(main, at, old, jump, note))
    ops.extend(rows)
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    main = unpack(stock)[0][0].code
    ops = combine(main, link(menu=True), menu_ops(main, link_popup(), link_text()))
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-menu", stock=name, stock_sha256=digest,
                description="#147 BODY 1.B: Custom Menu, film name, MF meter and battery %. "
                            "Peaking and zebra settings only. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
