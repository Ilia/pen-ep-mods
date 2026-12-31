"""Build the E108 twelve-slot diagnostic from stock, without another mod."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE, CODE = 0x7E101020, 0x7E12FE00
NAME = "e-p5-v27-neutral"
SITES = (
    ("preview", 0x7E3A8909, "bf00c804f05b"),
    ("display", 0x7E3A247C, "9503f17df041"),
    ("interval", 0x7E39F749, "f840034e14"),
    ("balance", 0x7E3A1E36, "f84703fa97aa01f84705"),
    ("colour", 0x7E3A22BC, "f040225bf052"),
    ("capture", 0x7E2713F4, "f1e8fa50e346"),
)


def assemble():
    prefix = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    returns = [f"--defsym={name}_return={pc + len(old) // 2:#x}" for name, pc, old in SITES]
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        run([prefix + "as", "-o", "neutral.o", HERE / "neutral.S"], cwd=tmp, check=True)
        run([prefix + "ld", "--no-relax", f"-Ttext={CODE:#x}", *returns, "-e", "preview",
             "-o", "neutral.elf", "neutral.o"], cwd=tmp, check=True)
        run([prefix + "objcopy", "-O", "binary", "-j", ".text", "neutral.elf", "neutral.bin"],
            cwd=tmp, check=True)
        return (Path(tmp) / "neutral.bin").read_bytes()


def edit(pc, old, new, note):
    return dict(block=0, offset=hex(pc - BASE), expect=old, new=new.hex(), note=note)


def spec(main, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(code).hexdigest() != "7dfb6f39b49f61538e82e83a85a06e53f1b16a41eeb480c20e54fd36bd68ce99":
        raise ValueError("unexpected routing code")
    ops = [edit(0x7E128010, "ff" * 8, "1.U\0".encode("utf-16le"), "BODY 1.U"),
           edit(0x7EAC86FE, "26d3d97e", pack("<I", 0x7E128010), "BODY format pointer"),
           edit(CODE, "ff" * len(code), code, "Natural processing for twelve ART slots")]
    for index, (name, pc, old) in enumerate(SITES):
        branch = pack("<Bi", 0xDC, CODE + index * 48 - pc)
        ops.append(edit(pc, old, branch.ljust(len(old) // 2, b"\xcb"), name))
    return dict(name=NAME, description="#319: E-P5 BODY 1.U, Natural control for all twelve ART slots.",
                stock="OLY_E_108_1800_0000_0000.BIN",
                stock_sha256="cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd",
                sha256="e1f781c6e8043b5b818110b4bb29a66666eba9b77f8c375a00d1bcbf5b25ea32", ops=ops)


if __name__ == "__main__":
    stock = ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin"
    result = spec(stock.read_bytes(), assemble())
    (ROOT / "builds" / f"{NAME}.json").write_text(json.dumps(result, indent=2) + "\n")
