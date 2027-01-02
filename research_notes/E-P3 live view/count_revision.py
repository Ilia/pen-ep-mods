"""Build the fixed-position E-P3 labels from the camera-tested 1.D spec."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PARENT = "9a81ff6f2f4b2f0f343cb1cf79cbf3048dd683cd177d0a23926477d9d4aa7c5d"
OVERLAY = "6e9ffed95472ce3b4045cf974405a32413cd3da538f2c9127bb99422c752b0a9"
PIN = "650530d33ede5703eb5ea66a365c96527dd84ddac55506514e5ffe5983646fbc"


def build():
    ops = source("e-p3-v27-controls-smooth", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    code = link(marks=True, live=True, bus=True, lcd=True, steady=True, frame=True, smooth=True, count=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected count overlay")
    ops[515] = checked(unpack(stock)[0][0].code, TICK, b"\xff" * len(code), code,
                       "Match the remaining-shot digits and keep Film name beside the histogram")
    ops[8].update(new="%X.Q\0".encode("utf-16le").hex(), note="Display BODY 1.Q in Setup > Firmware")
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.Q differs from the count label trial")
    return dict(name="e-p3-v27-controls-count", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.Q. Count-style Battery % and fixed Film name above the mode. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
