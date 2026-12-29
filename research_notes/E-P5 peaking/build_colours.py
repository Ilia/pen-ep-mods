"""E108 BODY 1.S: exercise the Peaking Settings picker and saved value only."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research_notes/E-P5 button functions"))
from build_picker import Tables


def spec(main, parent):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "84b679e5130f1698d37327e34ca141f365cc1b556828b0a42318f739d8a11781":
        raise ValueError("expected BODY 1.R spec")
    result = json.loads(parent)
    result.update(name="e-p5-v27-colours", description="#151: E-P5 BODY 1.S, peaking menu only. "
                  "Red and Yellow still produce stock Black. Emulator only.")
    result["ops"][0].update(new="1.S\0".encode("utf-16le").hex(), note="BODY 1.S")
    t = Tables(main, result["ops"])
    t.pos = 0x7E126A00
    # Keep the two stock records in each list. Use existing translated
    # colour names for the additions, including in the help list.
    values = t.extend(0x7E547E29, 2, bytes([3, 4]), "Peaking Settings values")
    t.edit(0x7E54A788, pack("<I", values), "Peaking Settings value list")
    for length in (0x7E54A790, 0x7EDA19E6, 0x7EDE1E68):
        t.edit(length, pack("<H", 4), "Peaking Settings count")
    extra = b"".join(pack("<IH16xH", value, label, 4) for value, label in ((3, 122), (4, 124)))
    for field in (0x7EDA1A14, 0x7EDE1E6C, 0x7EDE1E70):
        source, = t.read(field, "I")
        address = t.extend(source, 48, extra, f"Peaking rows from {source:#x}")
        t.edit(field, pack("<I", address), "Peaking Settings rows")
    return result


if __name__ == "__main__":
    image = ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin"
    parent = ROOT / "builds/e-p5-v27-residency.json"
    Path(sys.argv[1]).write_text(json.dumps(spec(image.read_bytes(), parent.read_bytes()), indent=2) + "\n")
