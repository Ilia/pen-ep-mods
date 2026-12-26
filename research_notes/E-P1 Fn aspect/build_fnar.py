"""Build the E068 single-press IMAGE ASPECT trial from the eight-ratio crop spec."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops
import make

BASE = elf_ops.BASE
CONTROL = "5237d2bd193f779f96fdbff522dc6aef8bd0125fd6936284afe29aa2b36b475e"
GATE = 0x6F332B00
KEY = 0x6F333000
ICON = 1389  # stock 4:3
NAME = "e-p1-v27-fnar"


def assemble(gate):
    tools = ROOT / "build/toolchain/bin"
    with TemporaryDirectory() as d:
        Path(d, "gate.bin").write_bytes(gate)
        subprocess.run([tools / "mn10300-elf-as", HERE / "fnar.S", "-o", "fnar.o"], cwd=d, check=True)
        subprocess.run([tools / "mn10300-elf-ld", "-T", HERE / "fnar.ld", "-o", "fnar.elf", "fnar.o"],
                       cwd=d, check=True)
        return {a: data for _, a, data in elf_ops.sections(Path(d, "fnar.elf").read_bytes())}


def changes(code):
    def read(addr, n):
        return code[addr-BASE:addr-BASE+n]

    blobs = assemble(read(GATE, 0x170))
    if set(blobs) != {GATE, KEY} or blobs[GATE][0x88:0x170] != read(GATE+0x88, 0xe8):
        raise SystemExit("unexpected layout or changed Picture Mode BODY")
    yield GATE, blobs[GATE], "Fn gate: Picture Mode or native aspect step"
    yield KEY, blobs[KEY], "Fn row keys: 35, 150 or default"
    yield 0x6F460FCC, pack("<I", KEY), "Fn key function"
    yield 0x6F3F51A0, pack("<H", ICON), "element 712: aspect icon"
    values = read(0x6F330F60, 20) + pack("<HH", 396, 2000)
    yield 0x6F330F60, values, "Fn assignment: IMAGE ASPECT before OFF"
    yield 0x6F4A480C, pack("<H", len(values)), "Fn list size"
    # Clone the two Picture Mode elements, changing only the GUI resource.
    for eid, gui, src, dest, old, new, count, field in [
        (600, ICON, 0x6F334100, KEY+0x40, 0x6F334160, KEY+0xa0, 11, 0x6F429AD0),
        (601, 452, 0x6F331088, KEY+0x70, 0x6F331048, KEY+0xd0, 16, 0x6F429AE8),
    ]:
        rec = bytearray(read(src, 48))
        rec[2:4] = pack("<H", gui)
        yield dest, rec, f"Fn picker element {eid}"
        yield 0x6F45AA0C + 4*eid, pack("<I", dest), f"element slot {eid}"
        yield new, read(old, 4*count) + pack("<HH", 396, eid), f"Fn picker list with {eid}"
        yield field, pack("<H", count+1), f"picker count for {eid}"
        yield field+8, pack("<I", new), f"picker pointer for {eid}"


def operations(ops, code, stock):
    # Replace complete operations, never patch over an existing edit. Retire
    # the old 33-byte key function; its only pointer is replaced above.
    replace = {GATE, 0x6F330F60, 0x6F4A480C, 0x6F460FCC, 0x6F3341D0,
               0x6F429AD0, 0x6F429AD8, 0x6F429AE8, 0x6F429AF0}
    keep = [op for op in ops if op["block"] or BASE + int(op["offset"], 16) not in replace]
    if len(keep) != len(ops) - len(replace):
        raise SystemExit("unexpected control operations")
    for addr, data, note in changes(code):
        off = addr - BASE
        keep.append(dict(block=0, offset=hex(off), expect=stock[off:off+len(data)].hex(),
                         new=data.hex(), note="#66: " + note))
    return keep


def build():
    spec = json.loads((ROOT / "builds/e-p1-v27-crop.json").read_text())
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    if sha256(stock).hexdigest() != spec["stock_sha256"]:
        raise SystemExit("wrong E068 stock")
    control, _ = make.apply(stock, spec["ops"])
    if sha256(control).hexdigest() != CONTROL:
        raise SystemExit("wrong crop control")
    ops = operations(spec["ops"], make.unpack(control)[0][0].code, make.unpack(stock)[0][0].code)
    image, edits = make.apply(stock, ops)
    errors = make.verify(stock, image, edits)
    if errors:
        raise SystemExit(errors)
    spec.update(name=NAME, ops=ops, sha256=sha256(image).hexdigest(),
                description="E-P1 #66: Fn steps IMAGE ASPECT via Live Control on the #163 crop trial. BODY 2.6.")
    return spec


if __name__ == "__main__":
    spec = build()
    Path(sys.argv[1]).write_text(json.dumps(spec, indent=1) + "\n")
    print(spec["name"], spec["sha256"])
