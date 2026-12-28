"""E108 BODY 1.N: route the two new assignments to the native direct selector."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "E-P5 integration"))
from build_stills import check_ranges

BASE, SITE = 0x7E101020, 0x7E9F9C9D
TABLE, CODE = 0x7E126700, 0x7E126800
SYMBOLS = dict(dial=0x7E1CC40D, classify=0x7E9F2314, resume=SITE + 6, direct=0x7E9F9CB7, finish=0x7E9F9CBF)


def assemble(entry="dispatch", address=CODE, symbols=SYMBOLS):
    tool = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        subprocess.run([tool + "as", "-o", "fn.o", HERE / f"{entry}.S"], cwd=tmp, check=True)
        definitions = [f"--defsym={name}={value:#x}" for name, value in symbols.items()]
        subprocess.run([tool + "ld", "--no-relax", f"-Ttext={address:#x}", *definitions,
                        "-e", entry, "-o", "fn.elf", "fn.o"], cwd=tmp, check=True)
        subprocess.run([tool + "objcopy", "-O", "binary", "-j", ".text", "fn.elf", "fn.bin"],
                       cwd=tmp, check=True)
        return (Path(tmp) / "fn.bin").read_bytes()


def spec(main, parent, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "73b5354c2f6671ec4d4f52b2f2b056fcd8eaf297a9c7c90e7fbce548aeb2a05c":
        raise ValueError("expected BODY 1.M picker")
    if sha256(code).hexdigest() != "4793af060fdc668f4b4b81bac830641edd3bb4c8384a49716afa61cfdca7b1c5":
        raise ValueError("unexpected shooting dispatch")
    result = json.loads(parent)
    result.update(name="e-p5-v27-actions", description="#155: E-P5 BODY 1.N, Fn and Magnify direct "
                  "Picture Mode and Image Aspect probe. Emulator only.")
    ops = result["ops"]
    ops[0].update(new="1.N\0".encode("utf-16le").hex(), note="BODY 1.N")
    # Use the Aspect key handling state, with Picture Mode's own setting
    # and native availability checks. The terminator has four Off fields.
    direct = 0x7EC499FC
    extra = pack("<8I", 111, 111, 2000, 0x5808, 2000, 2000, 2000, 2000)
    ops.append(dict(block=0, offset=hex(TABLE - BASE), note="Direct selectors plus Picture Mode",
                    expect_sha256=sha256(b"\xff" * 256).hexdigest(),
                    parts=[dict(copy=hex(direct - BASE), length=224), dict(hex=extra.hex())]))
    for addr, before, after, note in [
        (SITE, bytes.fromhex("82cd7686a008"), pack("<BiB", 0xDC, CODE - SITE, 0xCB), "Shooting key dispatch"),
        (CODE, b"\xff" * len(code), code, "Check event, mode dial and shutter before direct selection"),
        (0x7E9FF856, pack("<I", direct), pack("<I", TABLE), "Direct selector table"),
        (0x7E9FF85C, pack("<I", direct), pack("<I", TABLE), "Direct selector first entry"),
        (0x7E9FF932, b"\xc9\x17", b"\xca\x17", "Skip the unused preset-9 write on opening Picture Mode"),
    ]:
        off = addr - BASE
        if main[off:off + len(before)] != before:
            raise ValueError(f"unexpected dispatch bytes at {addr:#x}")
        ops.append(dict(block=0, offset=hex(off), expect=before.hex(), new=after.hex(), note=note))
    check_ranges(ops)
    return result


if __name__ == "__main__":
    main = (ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
    parent = (ROOT / "builds/e-p5-v27-picker.json").read_bytes()
    Path(sys.argv[1]).write_text(json.dumps(spec(main, parent, assemble()), indent=2) + "\n")
