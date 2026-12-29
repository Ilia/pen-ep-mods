"""E085 Group 2: run the controls and shooting aids with built-in looks only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_v27 import BODIES, ROOT, apply, before_bank, check_ranges, checked, unpack, verify
import aspect_badges

PIN = "1d44fe69b74ecc91862f2f5ab81752907c7184f7f0549c130cc91fcd1bf37e57"


def combine(main, resources):
    ops = before_bank(main, resources)
    aspect_badges.install(resources, ops)
    ops[8].update(new="%X.G\0".encode("utf-16le").hex(), note="Display BODY 1.G in Setup > Firmware")
    # The overlay tail jumps to the old synchronous loader. Replay the
    # displaced MOV instructions there and return straight to stock.
    ops[507]["note"] = "Prepare the overlay, then resume MOV"
    ops[510] = checked(main, 0x6EA77000, b"\xff" * 14, bytes.fromhex("004208fca4705e6060dc673fe2ff"),
                       "Resume MOV without file calls")
    # Keep the zero name mask read by the overlay, but no file buffer or labels.
    del ops[513], ops[511]
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    blocks, _ = unpack(stock)
    ops = combine(blocks[0].code, blocks[1].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.G differs from the controls trial")
    return dict(name="e-p3-v27-controls", stock=name, stock_sha256=digest,
                description="#201: E-P3 Group 2, BODY 1.G. Built-in looks, corrected aspect badges, Fn and SCP, "
                            "wide review, recorded names, MIN SHUTTER, MF Face Priority and shooting aids. No LUT reader.",
                ops=ops, sha256=PIN)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
