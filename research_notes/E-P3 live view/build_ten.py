"""E085 Group 3: combine the revised controls with the ten-slot reader."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v27 as base
import aspect_badges
import controls_revision

PIN = "60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0"


def combine(main, resources):
    ops = base.before_bank(main, resources)
    aspect_badges.install(resources, ops)
    controls_revision.revise(ops)
    base.private_bank.install(main, ops, ten=True)
    ops[8].update(new="2.7\0\0".encode("utf-16le").hex(), note="Display BODY 2.7 in Setup > Firmware")
    base.check_ranges(ops)
    return ops


def build():
    _, name, digest = base.BODIES["e-p3"]
    stock = (base.ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    blocks, _ = base.unpack(stock)
    ops = combine(blocks[0].code, blocks[1].code)
    image, edits = base.apply(stock, ops)
    errors = base.verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("E085 2.7 differs from the ten-slot candidate")
    return dict(name="e-p3-v27-ten", stock=name, stock_sha256=digest,
                description="#211 and #201: E-P3 Group 3, BODY 2.7. Revised 1.H controls, corrected badges, "
                            "sentence-case menus and isolated LUT1 reader for ART1 through ART10.",
                ops=ops, sha256=PIN)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
