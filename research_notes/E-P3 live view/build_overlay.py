"""Build BODY 1.O: E085 private film label on the BODY 1.T loader."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "E-P3 film looks"))
from port_ep1_looks import BODIES, E085, ROOT, apply, check_ranges, op, source, unpack, verify

PREFIX = str(ROOT / "build/toolchain/bin/mn10300-elf-")
TICK, STATE = 0x6EA6D000, 0x6EA75000
WAIT, STORE = 0x6E89AF67, 0x6E8904C3
IMAGE = "9d2dd76aa5745c9782243f6212e98cc4876b9cb8116c1d078f5a4a3f17c9e7b3"


def link(*, meter=False, battery=False, menu=False, marks=False, bank=False, live=False, bus=False, lcd=False,
         steady=False, frame=False, smooth=False, count=False, positioned=False, native=False):
    menu = menu or marks
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "overlay.elf", Path(tmp) / "overlay.bin"
        run([PREFIX + "gcc", "-ffreestanding", "-Os", "-Wall", "-Werror", "-fno-builtin", "-nostdlib",
             # Keep the banked count overlay below the fixed bracket hook.
             *(["-fno-guess-branch-probability", "-fno-tree-dominator-opts"] if bank and count else []),
             *(["-DWITH_METER"] if meter or battery or menu else []),
             *(["-DWITH_BATTERY"] if battery or menu else []),
             *(["-DWITH_MENU"] if menu else []),
             *(["-DWITH_MARKS"] if marks else []),
             *(["-DPRIVATE_BANK"] if bank else []),
             *(["-DLIVE_CONTROLS"] if live else []),
             *(["-DDISPLAY_BUS"] if bus else []),
             *(["-DLCD_MARKS"] if lcd else []),
             *(["-DSTEADY_MARKS"] if steady else []),
             *(["-DFRAME_METER"] if frame else []),
             *(["-DSMOOTH_METER"] if smooth else []),
             *(["-DCOUNT_LABELS"] if count else []),
             *(["-DTFT_ORIGIN"] if positioned else []),
             *(["-DNATIVE_LABELS"] if native else []),
             f"-Wl,--no-relax,-T,{HERE / 'overlay.ld'}", HERE / "overlay.S", HERE / "overlay.c", "-o", elf],
            check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".overlay", "-j", ".bracket",
             "-j", ".figures", elf, raw], check=True)
        if native:
            osd = Path(tmp) / "osd.bin"
            run([PREFIX + "objcopy", "-O", "binary", "-j", ".osd", elf, osd], check=True)
            return raw.read_bytes(), osd.read_bytes()
        return raw.read_bytes()


def combine(main, code):
    if sha256(code).hexdigest() != IMAGE:
        raise ValueError("unexpected overlay image")
    ops = source("e-p3-v27-params", "792963e738c52ea80b729c3b20dbeec86806348e449989b518dc98f1447dfd8e")
    ops[8].update(new="%X.O\0".encode("utf-16le").hex(), note="BODY 1.O in the extended reset copy")
    wait, = [o for o in ops if not o["block"] and int(o["offset"], 16) == WAIT - E085]
    if wait["new"] != "dc99c01d00cbcbcbcb":
        raise ValueError("unexpected SD loader jump")
    wait.update(new=(pack("<Bi", 0xDC, TICK - WAIT) + b"\xcb" * 4).hex(),
                note="Prepare the overlay, then enter the startup loader")
    if main[STORE - E085:STORE - E085 + 6].hex() != "fc814000909a":
        raise ValueError("unexpected img3 register store")
    ops.append(op(main, STORE, pack("<BiB", 0xDC, TICK + 20 - STORE, 0xCB), "Give native AF marks priority"))
    for at, data, note in [(TICK, code, "MOV and DISPLAY hooks for the active look"),
                           (STATE, bytes(8), "Published plane and last label key")]:
        if main[at - E085:at - E085 + len(data)] != b"\xff" * len(data):
            raise ValueError(f"occupied overlay space at {at:#x}")
        ops.append(op(main, at, data, note))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, link())
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-overlay", stock=name, stock_sha256=digest,
                description="#147 BODY 1.O: private film label with AF priority on BODY 1.T. Emulator only.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
