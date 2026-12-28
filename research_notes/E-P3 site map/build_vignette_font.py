"""Rebuild the BODY 1.V crop lettering trial from the original 1.V spec."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "E-P3 film looks")]
import aspect_badges
from port_ep1_looks import BODIES, ROOT, apply, check_ranges, source, unpack, verify

FONT_SHA256 = "7673c1b96e14b9e9e4fb39cf9d1bd28a66470aa6a6efa0ae4dc777cc875090f0"


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = source("e-p3-v27-vignette", "a6db143ee878530f51d3535f9f4977a855751930ae4d7d63ad8cc069566463df")
    aspect_badges.install(unpack(stock)[0][1].code, ops, grid=False)
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != FONT_SHA256:
        raise ValueError("BODY 1.V lettering trial did not reproduce")
    return dict(name="e-p3-v27-vignette-font", stock=name, stock_sha256=digest,
                description="#145, #203: BODY 1.V with stock-style aspect digits in Live Control and shooting.",
                ops=ops, sha256=FONT_SHA256)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
