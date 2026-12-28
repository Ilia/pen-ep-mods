"""Install the output-only E085 name hook in the combined image."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from build_overlay import HERE, PREFIX, ROOT, op
from custom_rows import checked


def link():
    src = HERE.parent / "E-P3 film name EXIF"
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "output.elf", Path(tmp) / "out.bin"
        run([PREFIX + "gcc", "-nostdlib", f"-Wl,--no-relax,-T,{src / 'output.ld'}",
             src / "output.S", "-o", elf], check=True)
        result = []
        for section in (".text", ".tail"):
            run([PREFIX + "objcopy", "-O", "binary", "-j", section, elf, raw], check=True)
            result.append(raw.read_bytes())
        return result


def description(main, ops):
    code, tail = link()
    if sha256(code).hexdigest() != "5833a3e1112bcc3b987ae3e415d6fb9433687c9b10ebd785807558d78a8792de":
        raise ValueError("unexpected recorded mode hook")
    if sha256(tail).hexdigest() != "777304b887d90b221281b1f26135217491d43ff8ec4332685f1d2ea833e01b25":
        raise ValueError("unexpected EXIF description guard")
    # Replace the inherited prologue edit, leaving the original getter-free
    # entry in place. The later site runs after the native description copy.
    ops[416] = checked(main, 0x6E8D8007, bytes.fromhex("5c0cf16f5b10"), bytes.fromhex("dcf926faffcb"),
                       "Choose a name after copying the shot record into the TIFF")
    ops[417] = op(main, 0x6E87A700, code, "Use recorded mode, variant and RAW effect on CPU 0")
    default = b"OLYMPUS DIGITAL CAMERA".ljust(31) + b"\0"
    ops.append(op(main, 0x6E87A820, default, "Stock description including padding and terminator"))
    ops.append(op(main, 0x6E87A840, tail, "Only replace the stock description in the output"))
