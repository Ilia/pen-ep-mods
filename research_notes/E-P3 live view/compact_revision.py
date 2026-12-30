"""Build the compact E-P3 focus meter from the camera-tested 1.U spec."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PARENT = "c15c7899e6546801d9b579e25d16facf8df345570e0aae5240f14c2e55a2b297"
OVERLAY = "157d9a652769c60cc3bcece8fc62a8d9630ddac165fa7cb5917ec5e15a717605"
PIN = "055472920819854bea2c8134c1e466fff1390b7ad460ad644176d94b49b1b125"


def build():
    ops = source("e-p3-v27-controls-preview", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    code = link(marks=True, live=True, bus=True, lcd=True, steady=True, compact=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected compact meter overlay")
    ops[515] = checked(unpack(stock)[0][0].code, TICK, b"\xff" * len(code), code,
                       "Centre the slim REL meter under the microphone and stack the film name below it")
    ops[8].update(new="%X.Y\0".encode("utf-16le").hex(), note="Display BODY 1.Y in Setup > Firmware")
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.Y differs from the compact meter trial")
    return dict(name="e-p3-v27-controls-compact", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.Y. Smaller Olympus REL text and top-centre meter. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
