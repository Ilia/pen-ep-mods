"""E108 1.8: label the TIFF copy, leaving the recorded settings intact."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# The 1.K Drive dependency directory ends at 0x7E12F440.
BASE, SITE, CODE = 0x7E101020, 0x7E3E7471, 0x7E12F480
STOCK = "OLY_E_108_1800_0000_0000"
PARENT = ROOT / "builds/e-p5-v27-residency.json"


def assemble():
    tool = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    with TemporaryDirectory(dir=ROOT / "build") as temp:
        subprocess.run([tool + "as", "-o", "name.o", HERE / "output.S"], cwd=temp, check=True)
        subprocess.run([tool + "ld", "--no-relax", f"-Ttext={CODE:#x}", f"--defsym=resume={SITE+8:#x}",
                        "-e", "output", "-o", "name.elf", "name.o"], cwd=temp, check=True)
        subprocess.run([tool + "objcopy", "-O", "binary", "-j", ".text", "name.elf", "name.bin"],
                       cwd=temp, check=True)
        return (Path(temp) / "name.bin").read_bytes()


def spec(main, parent, code):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "84b679e5130f1698d37327e34ca141f365cc1b556828b0a42318f739d8a11781":
        raise ValueError("expected BODY 1.R")
    if sha256(code).hexdigest() != "5a5cc17ec38dd8d663e554354c90979a704d6d44eb6cae2671011a661979b6e3":
        raise ValueError("unexpected EXIF code")
    result = json.loads(parent)
    result.update(name="e-p5-v27-description",
                  description="#154: E-P5 BODY 1.E, recorded film names in ImageDescription. Emulator only.")
    result["ops"][0].update(new="1.E\0".encode("utf-16le").hex(), note="BODY 1.E")
    jump = pack("<Bi", 0xDC, CODE - SITE) + b"\xcb" * 3
    for address, old, new, note in [
        (SITE, bytes.fromhex("5c0c5810fad0580a"), jump, "After the first TIFF data copy; resume at 0x7E3E7479"),
        (CODE, b"\xff" * len(code), code, "Check recorded mode, variant and both ART pairs before naming the output"),
    ]:
        offset = address - BASE
        if main[offset:offset + len(old)] != old:
            raise ValueError(f"unexpected original bytes at {address:#x}")
        result["ops"].append(dict(block=0, offset=hex(offset), expect=old.hex(), new=new.hex(), note=note))
    return result


if __name__ == "__main__":
    result = spec((ROOT / "build" / STOCK / "b0.bin").read_bytes(), PARENT.read_bytes(), assemble())
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
