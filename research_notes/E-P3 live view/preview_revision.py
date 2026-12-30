"""Build E-P3 BODY 1.U from the camera-tested PRO-MIST trial."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, apply, check_ranges, source, unpack, verify
from custom_rows import checked

PARENT = "ae87d3bf8c95cec17fa5bd231248755a554c36a59a5ad107c603afc0073140f3"
PIN = "d82eddbf45001f0dedefb47703a120d0000fd9324008dc5d9ad94c82e427e375"
# Main effect codes in slot order. Do not redirect the alternate codes
# or change the routines shared by other effects.
TIMERS = ((74, 0x6E8A18EB), (73, 0x6E8A18FB), (86, 0x6E8A191F),
          (85, 0x6E8A190E), (91, 0x6E8A1926), (96, 0x6E8A1939))


def build():
    ops = source("e-p3-v27-controls-mist", PARENT)
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected E085 stock 1.6")
    main = unpack(stock)[0][0].code
    ops[8].update(new="%X.U\0".encode("utf-16le").hex(), note="Display BODY 1.U in Setup > Firmware")
    for slot, (code, old) in enumerate(TIMERS, 5):
        ops.append(checked(main, 0x6E9E36D4 + 4 * (code - 69), old.to_bytes(4, "little"),
                           bytes.fromhex("4b198a6e"), f"Use the native zero-delay timer for ART {slot} preview"))
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.U differs from the all-slot preview trial")
    return dict(name="e-p3-v27-controls-preview", stock=name, stock_sha256=digest, ops=ops, sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.U. Use the ART 1 preview timer for ART 5–10. No LUT reader.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
