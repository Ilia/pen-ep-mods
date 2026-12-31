"""Build the closing E-P3 focus frame from the camera-tested 1.U spec."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PARENT = "c15c7899e6546801d9b579e25d16facf8df345570e0aae5240f14c2e55a2b297"
OVERLAY = "37eeaba83c446a54c9593be0867dd662f0ba2526cb5c0064943847f63bdaaf24"
PIN = "ef36071ae02b659c412d2c0b4f549979115862f66bc8c761185251d3847045dd"


def build():
    ops = source("e-p3-v27-controls-preview", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    code = link(marks=True, live=True, bus=True, lcd=True, steady=True, frame=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected focus frame overlay")
    ops[515] = checked(unpack(stock)[0][0].code, TICK, b"\xff" * len(code), code,
                       "Close the MF frame and draw the bold film name above the mode, yielding to stock icons")
    ops[8].update(new="%X.X\0".encode("utf-16le").hex(), note="Display BODY 1.X in Setup > Firmware")
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.X differs from the focus frame trial")
    return dict(name="e-p3-v27-controls-frame", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.X. Closing MF frame, Menlo Bold Battery % and Film name above the mode with upper fallback. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
