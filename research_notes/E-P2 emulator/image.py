"""#176: a build spec's patched container as a scratch file for the emulator checks (never a card file).
    python3 -I "research_notes/E-P2 emulator/image.py" SPEC.json OUT.BIN"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make


def image(spec: dict) -> bytes:
    return make.apply((ROOT / "firmware" / spec["stock"]).read_bytes(), spec["ops"])[0]


if __name__ == "__main__":
    out = Path(sys.argv[2])
    if "DCOLYMP" in str(out.resolve()):
        raise SystemExit("not a card folder")
    out.write_bytes(image(json.loads(Path(sys.argv[1]).read_text())))
