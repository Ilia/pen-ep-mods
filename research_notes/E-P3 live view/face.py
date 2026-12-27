"""Guarded E085 Face Priority edits for a base with the exp printer disabled."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import E085, HERE, PREFIX, ROOT, check_ranges, op, source

ENTRY = 0x6E87A900
IMAGE = "5096f5ef70d3f4c248c3d6b29f24ccb124e17dd17cef2849da8330568677b8a1"


def link():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        raw = Path(tmp) / "face.bin"
        run([PREFIX + "gcc", "-nostdlib",
             f"-Wl,--no-relax,-Ttext={ENTRY:#x},--defsym,GETTER=0x6e630d6b,"
             "--defsym,CHK79=0x6ec0be06,--oformat=binary,-e,fdget3",
             HERE / "fdmf3.S", "-o", raw], check=True)
        return raw.read_bytes()


def face_ops(main, base, code):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected face code")
    if not any(edit["block"] == 0 and int(edit["offset"], 16) == 0x2790F8
               and edit.get("new") == "cbcbcbcbcb" for edit in base):
        raise ValueError("exp printer must be disabled")
    if sha256(main[ENTRY - E085:ENTRY - E085 + 73]).hexdigest() != (
            "cd9eca364a04299abb3aca2c90a62b44d8dc1c12c67438709e3300380275b05e"):
        raise ValueError("unexpected printer space")
    for pc, original in [
        (0x6E87A518, "cdc5000004"),
        (0x6E788630, "fccc21910000900004dd3287eaffc00c"),
        (0x6E788654, "fccc21910000900004dd0e87eaffc00c"),
        (0x6EE88388, "74b8c06e"),
        (0x6EE89354, "660100001788e86e07000000"),
        (0x6EE88817, "0210111418194f"),
    ]:
        if main[pc - E085:pc - E085 + len(original) // 2].hex() != original:
            raise ValueError(f"unexpected face site at {pc:#x}")
    edits = [op(main, ENTRY, code, "MF face getter and availability rule")]
    for pc in (0x6E788639, 0x6E78865D):
        edits.append(op(main, pc, pack("<BiBB", 0xDD, ENTRY - pc, 0xC0, 12), "Suppress Face Priority in MF"))
    edits.append(op(main, 0x6EE88388, pack("<I", ENTRY + 35), "Unused rule 57 inherits rule 79 outside MF"))
    edits.append(op(main, 0x6EE8881D, bytes([57]), "Grey Face Priority in MF"))
    check_ranges(base + edits)
    return edits


if __name__ == "__main__":
    main = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
    base = source("e-p3-v27-menu", "b92c9d94da37025eed13e06f079f8e1da20d81386121ad7d96a250b65fa72e47")
    Path(sys.argv[1]).write_text(json.dumps(face_ops(main, base, link())) + "\n")
