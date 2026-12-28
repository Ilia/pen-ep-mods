"""E108 BODY 1.J: reduce the interval for three default live effects."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_blend import assemble
from build_films import BASE, ROOT, STOCK, source

CODE = 0x7E12DE20
TABLE = 0x7E4F3BC0


def preview():
    return assemble("preview", CODE, (("interval30", 0x7E3A8BB6), ("interval55", 0x7E3A8B5E),
                                      ("interval85", 0x7E3A8BAB)))


def spec(main, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(code).hexdigest() != "d04fbc8052d7da0cfcf6cf8b0492b66f7a2b3a2fec0c905f7aa80dc0c8210db2":
        raise ValueError("unexpected preview code")
    result = source("e-p5-v27-blend", "f9e40c147da7b53b3eb95598910d73af4bcce337bacd413ab3ab5f68eaa32039")
    result.update(name="e-p5-v27-preview", description="#153: E-P5 BODY 1.J, 1.H plus film preview. Emulator only.")
    result["ops"][0].update(new="1.J\0".encode("utf-16le").hex(), note="BODY 1.J")
    for mode, original in [(69, 0x7E3A8AAE), (73, 0x7E3A8AE3), (74, 0x7E3A8ACA)]:
        offset = TABLE - BASE + 4 * (mode - 69)
        result["ops"].append(dict(block=0, offset=hex(offset), expect=pack("<I", original).hex(),
                                  new=pack("<I", CODE).hex(), note=f"ISP {mode}: check live job before reducing interval"))
    result["ops"].append(dict(block=0, offset=hex(CODE - BASE), expect="ff" * len(code), new=code.hex(),
                              note="Use the native 30 interval only for the three observed preview inputs"))
    return result


if __name__ == "__main__":
    result = spec((ROOT / "build" / STOCK / "b0.bin").read_bytes(), preview())
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
