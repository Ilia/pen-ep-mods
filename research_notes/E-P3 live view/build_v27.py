"""Combine the E085 shooting aids, MIN SHUTTER and MF Face Priority edits."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, apply, check_ranges, source, unpack, verify
from min_shutter import move
import face_display


def review_heights(ops):
    # RecView uses display pixels, not the JPEG encoder's eight-line units.
    # Multi-exposure, primary and secondary use different registers.
    # Keep each load opcode and jump back to its native scaler in place.
    for index, height in [(268, 236), (270, 274), (274, 236), (276, 274), (280, 236), (282, 274)]:
        stub = bytearray.fromhex(ops[index]["new"])
        stub[4:6] = height.to_bytes(2, "little")
        ops[index]["new"] = stub.hex()


def combine(main, resources):
    base = source("e-p3-v27-sa", "a5c28344bd8f381ede2946c80a9f2ea12f434068230ecef69faea0becd7fe458")
    ops = move(main, resources, base)
    review_heights(ops)
    ops.extend(face_display.display_ops(main, ops, face_display.link()))
    # Only the BODY line uses this private format. Keep the other
    # components' formatter, version fields and updater identity intact.
    ops[8].update(new="2.7\0\0".encode("utf-16le").hex(), note="Display BODY 2.7 in Setup > Firmware")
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
    return dict(name="e-p3-v27", stock=name, stock_sha256=digest,
                description="#201, #146, #145 and #147: E-P3 BODY 2.7, MIN SHUTTER, MF Face Priority and corrected wide review on 1.Z. Emulator only.",
                ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
