"""Display Face Priority OFF in MF without changing either stored setting."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face
from build_overlay import E085, HERE, PREFIX, ROOT, check_ranges, op, source

ENTRY = face.ENTRY + 73
IMAGE = "9c429a542c8221ecd7afe7df3acb87254dcb3be84b7397b5e00cde358c41a1e3"


def link():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        raw = Path(tmp) / "pair.bin"
        run([PREFIX + "gcc", "-nostdlib",
             f"-Wl,--no-relax,-Ttext={ENTRY:#x},--defsym,GETTER=0x6e630d6b,"
             "--defsym,COMPOSITE=0x6e8cdb00,--oformat=binary,-e,face_pair",
             HERE / "face_pair.S", "-o", raw], check=True)
        return raw.read_bytes()


def display_ops(main, base, code):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected Face Priority display code")
    edits = face.face_ops(main, base, face.link())
    if sha256(main[ENTRY - E085:ENTRY - E085 + len(code)]).hexdigest() != (
            "34b2146a24b625b0abe4b006360128860af9ea7d59c06f5946f02f8264ac493e"):
        raise ValueError("unexpected display printer space")
    for address, data in [
        (0x6EA18020, pack("<4H", 358, 358, 571, 2000)),
        (0x6EA15E30, bytes.fromhex("66018000d84da16e08e9a06e4001400000060000")),
        (0x6EA14DD8, b"".join(pack("<II56x", on, eye) for on, eye in
                             [(0, 0), (1, 0), (1, 1), (1, 2), (1, 3)])),
        (0x6EA0E908, pack("<5I", 0, 1, 2, 3, 4)),
    ]:
        if main[address - E085:address - E085 + len(data)] != data:
            raise ValueError("unexpected Face Priority value table")
    edits.append(op(main, ENTRY, code, "Return the OFF pair for Face Priority display in MF"))
    for pc, old in [(0x6E8CD83B, "cdc502f058f1d1"), (0x6E8CDA82, "cd7e00f058f1d8f1d1")]:
        length = len(old) // 2
        if main[pc - E085:pc - E085 + length].hex() != old:
            raise ValueError("unexpected Face Priority display call")
        call = pack("<BiBB", 0xDD, ENTRY - pc, 0x80, 8).ljust(length, b"\xcb")
        edits.append(op(main, pc, call, "Show the effective face choice in the GUI"))
    check_ranges(base + edits)
    return edits


if __name__ == "__main__":
    main = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
    base = source("e-p3-v27-menu", "b92c9d94da37025eed13e06f079f8e1da20d81386121ad7d96a250b65fa72e47")
    Path(sys.argv[1]).write_text(json.dumps(display_ops(main, base, link())) + "\n")
