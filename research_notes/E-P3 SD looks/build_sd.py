"""E085 BODY 1.S: install the once-per-boot LUT1 loader on BODY 1.V."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "E-P3 film looks")]
from link_loader import ENTRY, FILE, LABELS, STATE, link
from port_ep1_looks import BODIES, E085, ROOT, apply, check_ranges, op, source, unpack, verify

WAIT = 0x6E89AF67


def combine(main, code):
    if sha256(code).hexdigest() != "1fd7b2c33367cebec42bbaf084f1b57a47423ea022e76fd61041e0135da0e8fe":
        raise ValueError("unexpected E085 loader")
    ops = source("e-p3-v27-vignette", "a6db143ee878530f51d3535f9f4977a855751930ae4d7d63ad8cc069566463df")
    ops[8].update(new="%X.S\0".encode("utf-16le").hex(), note="BODY 1.S in the extended reset copy")
    if main[WAIT - E085:WAIT - E085 + 9].hex() != "004208fca4705e6060":
        raise ValueError("unexpected live wait entry")
    jump = pack("<Bi", 0xDC, ENTRY - WAIT) + b"\xcb" * 4
    ops.append(op(main, WAIT, jump, "Load looks before the first mounted live wait, then replay its prologue"))
    for at, data, note in [(ENTRY, code, "E085 LUT1 loader"),
                           (FILE - 0x40000000, bytes(1028), "Aligned file buffer, read through the uncached alias"),
                           (STATE, bytes(3), "Started, accepted and named slot masks"),
                           (LABELS, bytes(6 * 44), "Six UTF-16 icon and plain labels")]:
        if main[at - E085:at - E085 + len(data)] != b"\xff" * len(data):
            raise ValueError(f"occupied loader space at {at:#x}")
        ops.append(op(main, at, data, note))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, link())
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-sd", stock=name, stock_sha256=digest,
                description="#202 BODY 1.S: BODY 1.V plus six LUT1 slots at startup. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
