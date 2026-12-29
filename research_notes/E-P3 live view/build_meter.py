"""Build BODY 1.M: the E085 relative focus meter on BODY 1.O."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, E085, ROOT, STATE, TICK, apply, check_ranges, link, op, source, unpack, verify

IMAGE = "37fc8ae05db890e88442014b8ed78d0d84ec2b8450d7d4afc5368a0aa30a79f0"


def combine(main, code):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected meter image")
    ops = source("e-p3-v27-overlay", "8dcefe0ccaed5f31f02f41f52c21b08fc39d22bb1c2b64896b5983286621e8dc")
    ops[8].update(new="%X.M\0".encode("utf-16le").hex(), note="BODY 1.M in the extended reset copy")
    for at, data, note in [(TICK, code, "Film name and relative MF meter with native AF priority"),
                           (STATE, bytes(12), "Published plane, label key, contrast reference, level and cadence")]:
        if main[at - E085:at - E085 + len(data)] != b"\xff" * len(data):
            raise ValueError(f"occupied meter space at {at:#x}")
        target, = [o for o in ops if not o["block"] and int(o["offset"], 16) == at - E085]
        target.clear()
        target.update(op(main, at, data, note))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, link(meter=True))
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-meter", stock=name, stock_sha256=digest,
                description="#147 BODY 1.M: relative MF meter with the BODY 1.O film label. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
