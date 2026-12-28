"""E108 BODY 1.O: show the requested direct selector on the opening frame."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_actions import BASE, ROOT, assemble, check_ranges

SITE, ROW = 0x7EB032CD, 0x7E126880


def link_row():
    return assemble("row", ROW, {"resume_row": 0x7EB032DB})


def spec(main, parent, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "f439bc0887dba614ebd3b678c62fde22b6593c70b11a41a4f3f9d5d130c7022a":
        raise ValueError("expected BODY 1.N actions")
    if sha256(code).hexdigest() != "3f098bcaa5c3aa3e49d925a82f05f5eaa3aa87979cd8022e149c15f9155ec97c":
        raise ValueError("unexpected GUI row")
    result = json.loads(parent)
    result.update(name="e-p5-v27-selector", description="#155: E-P5 BODY 1.O, direct Picture Mode "
                  "and Image Aspect rows on Fn and Magnify. Emulator only.")
    ops = result["ops"]
    ops[0].update(new="1.O\0".encode("utf-16le").hex(), note="BODY 1.O")
    for address, before, after, note in [
        (SITE, bytes.fromhex("fc83ac062c60"), pack("<BiB", 0xDC, ROW - SITE, 0xCB), "Direct GUI lookup"),
        (ROW, b"\xff" * len(code), code, "Show the assigned row immediately for either shortcut"),
    ]:
        off = address - BASE
        if main[off:off + len(before)] != before:
            raise ValueError(f"unexpected selector bytes at {address:#x}")
        ops.append(dict(block=0, offset=hex(off), expect=before.hex(), new=after.hex(), note=note))
    check_ranges(ops)
    return result


if __name__ == "__main__":
    main = (ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
    parent = (ROOT / "builds/e-p5-v27-actions.json").read_bytes()
    Path(sys.argv[1]).write_text(json.dumps(spec(main, parent, link_row()), indent=2) + "\n")
