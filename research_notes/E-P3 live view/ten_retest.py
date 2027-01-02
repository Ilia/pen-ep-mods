"""E085: coordinate the first look selection and cover both Movie preview callers."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, HERE, PREFIX, ROOT, apply, check_ranges, source, unpack, verify
from custom_rows import checked
from private_bank import SD, WORKER, jump

PARENT = "b70b0d7bf8f027198af4cad637bddab8df8f9dcf8e38ffc433a3082745c7bcaa"
ENTRY = 0x6EA74400
PIN = "e18ed4b3e71f4a2f5c56c19ee15aebcf347623a82182d95b5ffe4e7f182ef576"


def assemble(src, section, asm, link):
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        obj, elf, raw = [Path(tmp) / name for name in ("part.o", "part.elf", "part.bin")]
        run([PREFIX + "as", *asm, "-o", obj, src], check=True)
        run([PREFIX + "ld", "--no-relax", *link, obj, "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", section, elf, raw], check=True)
        return raw.read_bytes()


def combine(main):
    # Restore the original effect 83 table entry: the new hook precedes both tables.
    ops = source("e-p3-v27-ten-scan", PARENT)[:-2]
    worker = assemble(SD / "bank.S", ".worker", ["--defsym=WAIT_MOUNT=1", "--defsym=RETEST=1"],
                      ["--gc-sections", "-e", "worker", "--defsym=_collect=0x6ea73c3b", "-T", SD / "bank.ld"])
    hooks = assemble(HERE / "ten_retest.S", ".text", [], [
        "-e", "request", f"-Ttext={ENTRY:#x}", "--defsym=delay=0x6e6214fc", "--defsym=send_back=0x6e789990",
        "--defsym=read_stream=0x6ea7381c", "--defsym=finish=0x6ea73838",
        "--defsym=timer_back=0x6e8a18be", "--defsym=timer_return=0x6e8a1975"])
    ops[656] = checked(main, WORKER, b"\xff" * len(worker), worker, "Wait for mount and signal scan completion")
    bank = bytearray.fromhex(ops[655]["new"])
    bank[0x16:0x1c] = jump(0x6EA73816, ENTRY + 0x80)
    bank[0x40b:0x40f] = (240_000 - 1).to_bytes(4, "little")
    ops[655].update(new=bank.hex(), note="Bound collection at 240,000 ticks and report the ART10 open")
    labels = bytearray.fromhex(ops[568]["new"])
    labels[704:768] = "Show film name. SD 000".encode("utf-16le").ljust(64, b"\0")
    ops[568].update(new=labels.hex(), note="English overlay labels and Film name help with SD status")
    ops.extend([
        checked(main, 0x6EA7190C, b"\xff" * 4, bytes(4), "Reader finished flag"),
        checked(main, ENTRY, b"\xff" * len(hooks), hooks, "First request, SD status and Movie standby"),
        checked(main, 0x6E78998A, bytes.fromhex("fcac347d696e"), jump(0x6E78998A, ENTRY),
                "Yield before posting the first live-view request for up to 16 five-tick delays"),
        checked(main, 0x6E8A18B9, bytes.fromhex("860c16aa45"), jump(0x6E8A18B9, ENTRY + 0xc0)[:5],
                "Bypass both delay tables for the ten ART effects in Movie standby"),
    ])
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
        raise ValueError("unexpected retest image")
    return dict(name="e-p3-v27-ten-retest", stock=name, stock_sha256=digest, sha256=PIN, ops=ops,
                description="#211 E-P3 BODY 2.7: first SD look selection and all ten Movie standby previews.")


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
