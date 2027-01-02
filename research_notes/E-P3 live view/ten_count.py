"""Combine the verified ten-slot reader and 1.Q display on E085."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, ROOT, TICK, apply, check_ranges, link, source, unpack, verify
from custom_rows import checked

TEN = "2090dee409418e209692a2885f6e338134cec82e3ff509c3a537f8a2a5ccf5c6"
COUNT = "42b6b93d3e5b23f299df11fbc7232461b7af1e04473ecfa963453accac3b72e8"
OVERLAY = "9faf220e12aaf38caa1cf27f2899a8500e3d49f7d148ce1d7149ccca0a7bc006"
PIN = "7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8"


def combine(main):
    ops = source("e-p3-v27-ten", TEN)
    controls = source("e-p3-v27-controls-count", COUNT)
    code = link(marks=True, bank=True, live=True, bus=True, lcd=True, steady=True,
                frame=True, smooth=True, count=True)
    if sha256(code).hexdigest() != OVERLAY:
        raise ValueError("unexpected ten-slot count overlay")
    ops[517] = checked(main, TICK, b"\xff" * len(code), code,
                       "Read the published film name and draw count-style labels")
    ops[518] = controls[516]  # 44 bytes including the contrast history
    # All 1.Q changes after the 1.H base: selector, preview timers and MF hooks.
    ops.extend(controls[594:])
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
        raise ValueError("unexpected combined BODY 2.7 image")
    return dict(name="e-p3-v27-ten-count", stock=name, stock_sha256=digest,
                description="#211 and #201: BODY 2.7, ten SD looks with 1.Q labels, smooth focus frame and ART previews.",
                ops=ops, sha256=PIN)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
