"""Rebuild the E085 BODY 1.V emulator spec from BODY 1.C and vig.S."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vignette_ops as vig
from port_ep1_looks import BODIES, ROOT, E085, apply, check_ranges, source, unpack, verify


def combine(main):
    base = source("e-p3-v27-colour", "c79ad5349481691060d10de06b15e4e6a28839a347a6eb7bdf23b680378cd5c3")
    base[8].update(new="%X.V\0".encode("utf-16le").hex(), note="BODY 1.V in the extended reset copy")
    edits, symbols = vig.ops(vig.Body("e085", main, E085))
    region = edits[0]
    image = bytes.fromhex(region.pop("new"))
    if sha256(image).hexdigest() != "a5907e9207e3ff39187a62c1231b8ebfb213dbe579e87f9b9a388afb812c508e":
        raise ValueError("unexpected vignette code or tables")
    # Copy the original scale calculation locally from the owner's stock file.
    offset = symbols["BODY"] - vig.REGION
    size = 0x6E744249 - vig.STAGE
    region["parts"] = [{"hex": image[:offset].hex()}, {"copy": hex(vig.STAGE - E085), "length": size},
                       {"hex": image[offset + size:].hex()}]
    region["expect_sha256"] = sha256(bytes.fromhex(region.pop("expect"))).hexdigest()
    for edit in edits:
        del edit["address"]
    check_ranges(base + edits)
    return base + edits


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
    return dict(name="e-p3-v27-vignette", stock=name, stock_sha256=digest,
                description="#203 BODY 1.V: BODY 1.C plus six still vignette slots, CINE 800 installed. "
                            "No SD loader yet. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
