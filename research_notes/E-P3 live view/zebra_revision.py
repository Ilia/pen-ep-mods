"""Build the BODY 1.K LCD coverage trial from the pinned 1.J spec."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PIN = "af0923bc6cba8d647deb0b954477a9f3d091ea4b1b9eef1e3fb09d27bd6514a8"
PARENT = "043a5b2ea33902735c5deaaea68962c08ddc389a59d6ec2fd546ded44e642933"
OVERLAY = "3b51651a742a3e37964fc6b567d6a49d4f3a30afa53ae8e542aab7fbf74268e1"


def build():
    ops = source("e-p3-v27-controls-display", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    code = link(marks=True, live=True, bus=True, lcd=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected LCD marks overlay")
    ops[515] = checked(unpack(stock)[0][0].code, TICK, b"\xff" * len(code), code,
                       "Fit Zebra and coincident edges to the LCD picture, excluding row padding")
    ops[8].update(new="%X.K\0".encode("utf-16le").hex(), note="Display BODY 1.K in Setup > Firmware")
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.K differs from the Zebra trial")
    return dict(name="e-p3-v27-controls-zebra", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.K. Match Zebra to the LCD picture across "
                            "nine aspects and ignore video row padding. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
