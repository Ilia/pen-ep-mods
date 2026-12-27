"""E108 1.H: change the single-effect Soft Focus blend in pass four."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_films import BASE, ROOT, STOCK, source

SITE, CODE, GETTER = 0x7E402924, 0x7E12DE00, 0x7E214718


def assemble(name="blend", address=CODE, symbols=(("stock_weight", GETTER),)):
    prefix = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        subprocess.run([prefix + "as", "-o", "job.o", HERE / f"{name}.S"], cwd=tmp, check=True)
        definitions = [f"--defsym={symbol}={value:#x}" for symbol, value in symbols]
        subprocess.run([prefix + "ld", "--no-relax", f"-Ttext={address:#x}", *definitions,
                        "-e", name, "-o", "job.elf", "job.o"], cwd=tmp, check=True)
        subprocess.run([prefix + "objcopy", "-O", "binary", "-j", ".text", "job.elf", "job.bin"],
                       cwd=tmp, check=True)
        return (Path(tmp) / "job.bin").read_bytes()


def call(target):
    return pack("<BiH", 0xDD, target - SITE, 0)


def spec(main, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(code).hexdigest() != "39304123f46e1942e10e17380d2c3df27f5538ebc29e50e911c660e6b9eea5df":
        raise ValueError("unexpected blend code")
    result = source("e-p5-v27-tones", "db6404baaed7ab35e9059deab642ffc952553735a2b255ae0a4fa5a8af03e465")
    result.update(name="e-p5-v27-blend", description="#153: E-P5 BODY 1.H, 1.G plus PRO-MIST live and still blend. Emulator only.")
    result["ops"][0].update(new="1.H\0".encode("utf-16le").hex(), note="BODY 1.H")
    for address, old, new, note in [
        (SITE, call(GETTER), call(CODE), "Pass four: use the saved input to choose the blend"),
        (CODE, b"\xff" * len(code), code, "PRO-MIST 218/38 for mode 69 in type 1 and 2 jobs only"),
    ]:
        result["ops"].append(dict(block=0, offset=hex(address - BASE), expect=old.hex(), new=new.hex(), note=note))
    return result


if __name__ == "__main__":
    result = spec((ROOT / "build" / STOCK / "b0.bin").read_bytes(), assemble())
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
