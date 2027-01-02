"""Rebuild only the E085 SD reader task on the camera-tested label image."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, PREFIX, ROOT, apply, check_ranges, source, unpack, verify
from custom_rows import checked
from private_bank import SD, WORKER

PARENT = "12f8a71fe380a8a1b3946057ddaf2ca380efcbfc3a2bae29a744fcc307a99dd9"
LINKED = "5957d6ecda151b4c6317c038694990ba1c1bb227d255b47af61a5b84ecb8df8c"
PIN = "a3c038a5423c2d66fe930fdfc62c2c9ee58030c90ba149bef1c7b0b1aed59c64"


def worker():
    # The parent fixes the entry to the existing ten-slot collector.
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        obj, elf, raw = [Path(tmp) / name for name in ("worker.o", "worker.elf", "worker.bin")]
        run([PREFIX + "as", "--defsym=WAIT_MOUNT=1", "-o", obj, SD / "bank.S"], check=True)
        run([PREFIX + "ld", "--no-relax", "--gc-sections", "-e", "worker", "--defsym=_collect=0x6ea73c3b",
             "-T", SD / "bank.ld", obj, "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".worker", elf, raw], check=True)
        return raw.read_bytes()


def combine(main):
    ops = source("e-p3-v27-ten-native", PARENT)
    code = worker()
    if sha256(code).hexdigest() != LINKED:
        raise ValueError("unexpected mount worker")
    ops[656] = checked(main, WORKER, b"\xff" * len(code), code,
                       "Allow a late card mount before the one-time ART selection")
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("unexpected mount image")
    return dict(name="e-p3-v27-ten-mount", stock=name, stock_sha256=digest, sha256=PIN, ops=ops,
                description="#211 E-P3 BODY 2.7: wait for late SD mounts in task 82 before choosing the ART looks.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
