"""E085 P1: exercise the longer reset copy with a display string only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from make import apply, verify

CAMERA_SHA256 = "16cdbe3847e32df0dcfb70d1e4f1634b67fa42cfc2b25b386c62cc3cf6f4b60c"


def build(stock, source):
    if sha256(source).hexdigest() != "75987c8b42ebdee652928b836a4b1514168893ff49723ff39a4922b80d88d4ee":
        raise ValueError("expected the camera-tested 1.7 spec")
    spec = json.loads(source)
    if sha256(stock).hexdigest() != spec["stock_sha256"]:
        raise ValueError("expected stock E085 1.6")
    base, _ = apply(stock, spec["ops"])
    if sha256(base).hexdigest() != spec.pop("sha256"):
        raise ValueError("BODY 1.7 did not reproduce")

    # Retain the original string in segment 2 so only the pointer,
    # copy bound and new string differ from the camera-tested image.
    spec.update(name="e-p3-v27-loadprobe",
                description="#138: E-P3 extended reset copy on fixed IS OFF 1.7. Display BODY 1.P; no new executable code.")
    ops = spec["ops"]
    ops[-1].update(new="00f0a76e", note="Only the BODY formatter reads the extended marker at 0x6EA7F000")
    ops.extend([
        dict(block=0, offset="0x4EA", expect="fccd74c9a66e", new="fccd0000a86e",
             note="Load segment 1 up to 0x6EA80000, exclusive"),
        dict(block=0, offset="0x47DBE0", expect="ff" * 10, new="%X.P\0".encode("utf-16le").hex(),
             note="Format BODY 1.P in the eight-byte native output buffer"),
    ])
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != CAMERA_SHA256:
        raise ValueError("BODY 1.P did not reproduce")
    spec["sha256"] = CAMERA_SHA256
    return spec


if __name__ == "__main__":
    stock = (ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN").read_bytes()
    source = (ROOT / "builds/e-p3-no-ibis-v17.json").read_bytes()
    Path(sys.argv[1]).write_text(json.dumps(build(stock, source), indent=2) + "\n")
