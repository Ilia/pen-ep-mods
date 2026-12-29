"""Build E085 BODY 1.Z: menu-controlled zebra and MF peaking on 1.B."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, STATE, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

IMAGE = "4355a7b29532bea9fcd40b590f5c42e438eb744801825cea80e6b32d6f2b6a69"


def combine(main, code):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected screen aid image")
    ops = source("e-p3-v27-menu", "b92c9d94da37025eed13e06f079f8e1da20d81386121ad7d96a250b65fa72e47")
    ops[8].update(new="%X.Z\0".encode("utf-16le").hex(), note="BODY 1.Z in the extended reset copy")
    ops[517] = checked(main, TICK, b"\xff" * len(code), code, "MOV marks and widgets, DISPLAY palette and AF handoff")
    ops[518] = checked(main, STATE, b"\xff" * 40, bytes(40), "Widget state, mark settings, cadence and palette owner")
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, link(marks=True))
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-sa", stock=name, stock_sha256=digest,
                description="#141 and #140 BODY 1.Z: exposure zebra and MF peaking on 1.B. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
