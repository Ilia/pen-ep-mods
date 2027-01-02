"""Keep the E085 effect 83 recording timer and lift its standby delay."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, HERE, PREFIX, ROOT, apply, check_ranges, source, unpack, verify
from custom_rows import checked

PARENT = "d21c14475fedd84c7c72d1ea53205cf5ef62cabe62a28666c53363466f50a659"
LINKED = "9945d29420d7416def2dd3a6be2afd7de3ce4053b68482d34c07f2bec4eefb17"
PIN = "f0931799c6a8b9988e679347a96f236d61711cff0f58a2b169882759594724aa"
ENTRY = 0x6EA77700
SCAN_PIN = "a9c09a3355ba18ce641e05c7f85cbdb6ac2cb988972f60557dd2f1a760c972ea"


def standby():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        obj, elf, raw = [Path(tmp) / name for name in ("timer.o", "timer.elf", "timer.bin")]
        run([PREFIX + "as", "-o", obj, HERE / "movie_standby.S"], check=True)
        run([PREFIX + "ld", "--no-relax", f"-Ttext={ENTRY:#x}", "--defsym=timer_return=0x6e8a1975",
             "--defsym=effect83=0x6e8a18ed", "-e", "standby", "-o", elf, obj], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".text", elf, raw], check=True)
        return raw.read_bytes()


def scan_budget(ops):
    # The native directory scan can hold the first open for most of
    # the original budget. MOV still chooses once and never waits.
    bank = ops[655]
    code = bytearray.fromhex(bank["new"])
    if int(bank["offset"], 16) != 0x4723E0 or code[0x409:0x411] != bytes.fromhex("fcc89f860100c503"):
        raise ValueError("unexpected reader deadline")
    code[0x40B:0x40F] = (140_000 - 1).to_bytes(4, "little")
    bank.update(new=code.hex(), note="Allow 140,000 counter ticks for collection, subject to first through-start")


def combine(main, scan=False):
    ops = source("e-p3-v27-ten-mount", PARENT)
    code = standby()
    if sha256(code).hexdigest() != LINKED:
        raise ValueError("unexpected standby code")
    ops.append(checked(main, 0x6E9E370C, bytes.fromhex("ed188a6e"), ENTRY.to_bytes(4, "little"),
                       "Check Movie standby before choosing the ART5 timer"))
    ops.append(checked(main, ENTRY, b"\xff" * len(code), code,
                       "Request zero delay only for the MOV standby caller"))
    if scan:
        scan_budget(ops)
    check_ranges(ops)
    return ops


def build(scan=False):
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine(unpack(stock)[0][0].code, scan)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    pin = SCAN_PIN if scan else PIN
    if sha256(image).hexdigest() != pin:
        raise ValueError("unexpected Movie image")
    return dict(name="e-p3-v27-ten-scan" if scan else "e-p3-v27-ten-movie", stock=name, stock_sha256=digest,
                sha256=pin, ops=ops,
                description="#211 E-P3 BODY 2.7: bounded SD mount wait and TRI-X 400 Movie standby preview."
                + (" Allow for the native directory scan." if scan else ""))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(build(args.scan), indent=2) + "\n")
