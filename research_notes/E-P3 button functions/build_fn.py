"""Build the E085 Button Function development spec on the reviewed BODY 1.A."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from struct import pack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import picker
from fetch import BODIES
from make import apply, verify


def assemble(*, refresh=False, direct=False, live=False):
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        out = Path(tmp) / "actions.bin"
        subprocess.run([ROOT / "build/toolchain/bin/mn10300-elf-gcc", "-nostdlib",
                         "-Wl,-T,actions.ld,--oformat=binary", *(["-DREFRESH_ASPECT"] if refresh else []),
                         *(["-DDIRECT_PICTURE"] if direct else []), *(["-DLIVE_CONTROLS"] if live else []),
                         "actions.S", "-o", out], cwd=HERE, check=True)
        return out.read_bytes()


def combine(base, code):
    if hashlib.sha256(base).hexdigest() != "05c5ef239b1fb05ddda1ff0d5c3e7a308469ed1ee2fd4367261e2a4f23872ede":
        raise ValueError("expected reviewed BODY 1.A spec")
    if hashlib.sha256(code).hexdigest() != "b6f8973305c42b4e850c2c152cc528ee94201b8ce533bf7819a3ae1da598a1d1":
        raise ValueError("unexpected Fn constructor or actions")
    ops = json.loads(base)["ops"]
    ops[8].update(new="%X.F\0".encode("utf-16le").hex(), note="BODY 1.F in the extended reset copy")
    ops.extend(picker.operations())
    ops.append(picker.replacement(0x6EA6CA00, None, code, "Fn constructor and paired actions"))
    ops.append(picker.replacement(0x6F1E9284, pack("<I", 0x6F060562), pack("<I", 0x6EA6CA00),
                                  "Install Fn callback before the stock constructor"))
    return ops


def check_ranges(ops):
    # make.apply records changed bytes only. Include unchanged bytes of the
    # relocated stock tables when checking for collisions with the base.
    used = set()
    for op in ops:
        offset = int(op["offset"], 16)
        size = len(bytes.fromhex(op["new"])) if "new" in op else sum(
            p["length"] if "copy" in p else len(bytes.fromhex(p["hex"])) for p in op["parts"])
        for i in range(offset, offset + size):
            key = (op["block"], i)
            if key in used:
                raise ValueError(f"overlap in block {key[0]} at {i:#x}")
            used.add(key)


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if hashlib.sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine((ROOT / "builds/e-p3-v27-ar1.json").read_bytes(), assemble())
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-fn1", stock=name, stock_sha256=digest,
                description="#144 E-P3 2.7 development build, BODY 1.F. Assign Picture Mode and Image Aspect "
                            "to Fn1 or Fn2 over #145 BODY 1.A. Emulator only: extended reset unverified on camera.",
                ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
