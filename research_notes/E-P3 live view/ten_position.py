"""E085 BODY 2.7: centre the shooting aids and publish busy before timer expiry."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

PARENT = "5815aa9ef2b5e649a320b44792a863618ef5b88f8f18f204aaa479be44e08b5c"
LINKED = "15fdd8b825c4dd997ad8ddc50187ddb7d8828cdc671d1aadc29a305cec765077"
PIN = "42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683"
FIGURES = 0x6EA6CD80


def combine(main):
    ops = source("e-p3-v27-ten-count", PARENT)
    linked = link(marks=True, bank=True, live=True, bus=True, lcd=True, steady=True,
                  frame=True, smooth=True, count=True, positioned=True)
    if sha256(linked).hexdigest() != LINKED:
        raise ValueError("unexpected positioned overlay")
    figures, code = linked[:TICK - FIGURES], linked[TICK - FIGURES:]
    ops[517] = checked(main, TICK, b"\xff" * len(code), code,
                       "Sample the positioned TFT image for peaking, Zebra and focus")
    ops.append(checked(main, FIGURES, b"\xff" * len(figures), figures,
                       "Counter-style glyphs between the Fn selector and MOV"))
    # d0 is already 1. Move the six-byte busy store ahead of registration.
    # Both relative calls move six bytes; MOV still reaches dispatch with
    # d0 = 1 and its original interrupt mask. The callback alone clears busy.
    ops.append(checked(main, 0x6E89D232,
                       bytes.fromhex("dd3b2edaff8008 88 dd0669d8ff0000 8001 fc82ae5f6060"),
                       bytes.fromhex("fc82ae5f6060 dd352edaff8008 88 dd0069d8ff0000 8001"),
                       "Set MOV busy before arming the ART preview timer"))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("unexpected positioned BODY 2.7 image")
    return dict(name="e-p3-v27-ten-position", stock=name, stock_sha256=digest,
                description="#211 E-P3 BODY 2.7: align live aids with DISPLAY and preserve early ART timer expiry.",
                ops=ops, sha256=PIN)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
