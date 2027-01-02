"""Build BODY 1.R from the camera-tested 1.N controls and stock E085."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, apply, check_ranges, source, unpack, verify
from custom_rows import checked

PARENT = "7045c4654533af115fc071c03ea39b4b09825b61194c014f800b08011a6abc06"
PIN = "98798ac5781609182c1a940e6e132ec313787f0a2b7031082cc772c2189c95af"


def build():
    ops = source("e-p3-v27-controls-steady", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    ops[8].update(new="%X.R\0".encode("utf-16le").hex(), note="Display BODY 1.R in Setup > Firmware")
    # Code 69 uses the same timer tail as ART 1. Leave the shared 85 ms
    # handler, alternate code 78 and the separate effect dispatch alone.
    ops.append(checked(unpack(stock)[0][0].code, 0x6E9E36D4, bytes.fromhex("d8188a6e"), bytes.fromhex("4b198a6e"),
                       "Use the native zero-delay timer entry for PRO-MIST preview"))
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.R differs from the PRO-MIST trial")
    return dict(name="e-p3-v27-controls-mist", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.R. Refresh PRO-MIST without the 85 ms delay. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
