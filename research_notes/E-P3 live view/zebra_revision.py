"""Build the BODY 1.K LCD coverage or 1.N refresh trial from its pinned parent."""
import argparse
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
STEADY_PARENT = "49f8ad1e2681ebf21de4c8f9578de7003f6da5de6e45a013399eaff013488889"
STEADY_OVERLAY = "27ce977e9b99841a6362eb2404996b6ea0e7dfa898d8acd1d328a858612210ae"
STEADY_PIN = "3bf5adf8480a843255f80d025d1306f60bac9cb3f6c0be559340150c91044e9a"


def build(*, steady=False):
    if steady:
        ops = source("e-p3-v27-controls-zebra", STEADY_PARENT)
        version, suffix, overlay, pin = "N", "steady", STEADY_OVERLAY, STEADY_PIN
        note = "Retain the complete overlay while drawing the next frame"
        description = "Keep Zebra visible during live refresh."
    else:
        ops = source("e-p3-v27-controls-display", PARENT)
        version, suffix, overlay, pin = "K", "zebra", OVERLAY, PIN
        note = "Fit Zebra and coincident edges to the LCD picture, excluding row padding"
        description = "Match Zebra to the LCD picture across nine aspects and ignore video row padding."
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    code = link(marks=True, live=True, bus=True, lcd=True, steady=steady)
    if sha256(code).hexdigest() != overlay:
        raise ValueError("unexpected LCD marks overlay")
    ops[515] = checked(unpack(stock)[0][0].code, TICK, b"\xff" * len(code), code, note)
    ops[8].update(new=f"%X.{version}\0".encode("utf-16le").hex(), note=f"Display BODY 1.{version} in Setup > Firmware")
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != pin:
        raise ValueError(f"BODY 1.{version} differs from the Zebra trial")
    return dict(name=f"e-p3-v27-controls-{suffix}", stock=name, stock_sha256=digest, ops=ops, sha256=pin,
                description=f"#201: E-P3 Group 2, BODY 1.{version}. {description} No LUT reader.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steady", action="store_true", help="build BODY 1.N instead of 1.K")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(steady=args.steady), indent=2) + "\n")
