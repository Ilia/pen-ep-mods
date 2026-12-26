"""E085 BODY 1.S or 1.T: install the startup LUT1 loader with optional per-image settings."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "E-P3 film looks")]
from link_loader import ENTRY, FILE, LABELS, PARAMS, STATE, TABLE, link, link_params
from port_ep1_looks import BODIES, E085, ROOT, apply, check_ranges, op, source, unpack, verify

WAIT = 0x6E89AF67


def parameter_ops(main, params):
    if sha256(params).hexdigest() != "cf47ef8b9dd6ac74ccedfd1f6eada41189ad94117ece62df7d2df0849c2cda53":
        raise ValueError("unexpected parameter hooks")
    for site, old, dest in [(0x6E793CD4, "900026633af16af052", PARAMS),
                            (0x6E89C7F0, "f852509053f178", PARAMS + 76)]:
        size = len(old) // 2
        if main[site - E085:site - E085 + size].hex() != old:
            raise ValueError(f"unexpected parameter store at {site:#x}")
        jump = pack("<Bi", 0xDC, dest - site).ljust(size, b"\xcb")
        yield op(main, site, jump, "Use the slot's settings in this image only")


def combine(main, code, params=None):
    settings = params is not None
    expected = ("81786af45be225afbe180a3e3ad601da3cb408e37a65c9cf70d36d1b53f29767" if settings else
                "1fd7b2c33367cebec42bbaf084f1b57a47423ea022e76fd61041e0135da0e8fe")
    if sha256(code).hexdigest() != expected:
        raise ValueError("unexpected E085 loader")
    ops = source("e-p3-v27-vignette", "a6db143ee878530f51d3535f9f4977a855751930ae4d7d63ad8cc069566463df")
    version = "T" if settings else "S"
    ops[8].update(new=f"%X.{version}\0".encode("utf-16le").hex(), note=f"BODY 1.{version} in the extended reset copy")
    if main[WAIT - E085:WAIT - E085 + 9].hex() != "004208fca4705e6060":
        raise ValueError("unexpected live wait entry")
    jump = pack("<Bi", 0xDC, ENTRY - WAIT) + b"\xcb" * 4
    ops.append(op(main, WAIT, jump, "Load looks before the first mounted live wait, then replay its prologue"))
    regions = [(ENTRY, code, "E085 LUT1 loader"),
               (FILE - 0x40000000, bytes(1028), "Aligned file buffer, read through the uncached alias"),
               (STATE, bytes(3), "Started, accepted and named slot masks"),
               (LABELS, bytes(6 * 44), "Six UTF-16 icon and plain labels")]
    if settings:
        ops.extend(parameter_ops(main, params))
        regions.extend([(PARAMS, params, "Per-image sharpness, saturation and noise filter"),
                        (TABLE, b"\x80" * 24, "Six override rows; keep the stored values until loaded")])
    for at, data, note in regions:
        if main[at - E085:at - E085 + len(data)] != b"\xff" * len(data):
            raise ValueError(f"occupied loader space at {at:#x}")
        ops.append(op(main, at, data, note))
    check_ranges(ops)
    return ops


def build(settings=False):
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, link(settings), link_params() if settings else None)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if settings:
        return dict(name="e-p3-v27-params", stock=name, stock_sha256=digest,
                    description="#202 BODY 1.T: six startup LUT1 slots with per-image settings. Emulator only.", ops=ops)
    return dict(name="e-p3-v27-sd", stock=name, stock_sha256=digest,
                description="#202 BODY 1.S: BODY 1.V plus six LUT1 slots at startup. Emulator only.", ops=ops)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--settings", action="store_true")
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(args.settings), indent=2) + "\n")
