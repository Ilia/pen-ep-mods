"""E085 BODY 1.E: the EXIF names in isolation, with stock image processing."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(HERE.parent / "E-P3 button functions")]
from build_fn import check_ranges
from fetch import BODIES
from make import apply, verify

NAMES = ("LEICA M", "PRO-MIST", "ORANGE & TEAL", "EVERYTHING", "TRI-X 400",
         "CINE 800", "", "Portra 400", "", "")


def table(names):
    if len(names) != 10:
        raise ValueError("expected Picture Modes 100 to 109")
    data = bytearray()
    for name in names:
        if len(name) > 16 or not name.isascii() or not name.isprintable():
            raise ValueError("expected up to 16 printable ASCII characters")
        data.extend(name.encode("ascii").ljust(16, b"\0"))
    return bytes(data)


def assemble():
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        out = Path(tmp) / "desc.bin"
        subprocess.run([ROOT / "build/toolchain/bin/mn10300-elf-gcc", "-nostdlib",
                        "-Wl,-T,desc.ld,--oformat=binary", "desc.S", "-o", out], cwd=HERE, check=True)
        # The separate .tab section is the old three-name test fixture.
        return out.read_bytes()[:99]


def operations(code):
    if sha256(code).hexdigest() != "d5886bc1087278e7e91cf3167dba70085dbf85f358f5958b6f226417e185e9bd":
        raise ValueError("unexpected EXIF stub")
    return [
        dict(block=0, offset="0x2d673d", expect="430c2c4949", new="dca32bfaff",
             note="Enter the name hook from the TIFF serializer"),
        dict(block=0, offset="0x2792e0", expect_sha256="f14f41854d67ee0bbb72d9f48cd8febc3b7ba8d8f23ab818a57faf5e8e90de0d",
             new=code.hex(), note="Write ImageDescription on CPU 0 and resume at 0x6E8D7B62"),
        dict(block=0, offset="0x279360", expect_sha256="b10327281c0c60d0f8447e89c6cb492d13f8c64dad93ae4e0dcbbbb04d403270",
             new=table(NAMES).hex(), note="Picture Modes 100 to 109; empty slots retain the original text"),
    ]


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    base = (ROOT / "builds/e-p3-v27-ibis.json").read_bytes()
    if sha256(base).hexdigest() != "ccba02fce725ad96f60e308aac7900d4e7a16031aa10ac10fe6ab507a7fd3c35":
        raise ValueError("expected BODY 1.I with the printer dispatch disabled")
    ops = json.loads(base)["ops"]
    ops[0].update(new="%X.E\0".encode("utf-16le").hex(), note="BODY format %X.E")
    ops.extend(operations(assemble()))
    check_ranges(ops)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-exif", stock=name, stock_sha256=digest,
                description="#143 E-P3 BODY 1.E on 1.I. Emulator-only EXIF test: planned names, stock ART processing.",
                ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
