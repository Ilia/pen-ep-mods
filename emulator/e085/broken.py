"""Deliberately broken E085 images for the #175 negative controls: each one changes one thing a check of
emulator/check_e085_lv.mjs looks at, in a repacked copy of the stock file (valid checksums, so the boot reaches it).

    python3 -I emulator/e085/broken.py OUTDIR        writes OUTDIR/<name>.BIN for every entry of BROKEN

Never staged, never for a camera: the files live in a scratch folder the caller removes.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from oe import unpack, repack, Block  # noqa: E402

STOCK = ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN"
BASE = 0x6E601420
# name -> (address in block 0, stock bytes, broken bytes, the check that must fail)
BROKEN = {
    "battery-75": (0x6EBC88EE, "a04b", "a04c", "GUI battery state"),                     # cmp 75,d0 -> cmp 76,d0
    "id-425-tag": (0x6E9B2B60 + 425 * 4, "5131", "8194", "info id 425"),                # setting 425 reads tag 0x9481, not 0x3151
    "wait-frame": (0x6E89AF90, "df000c", "df0008", "returns to the loop"),             # ret [],12 -> ret [],8
    "through-1000": (0x6E89B14A, "2ce803", "2ce703", "through start"),                  # mov 1000,d0 -> mov 999,d0
    "portrait-wrap": (0x6F0F1ACA, "04", "03", "Image Aspect wrap"),                      # UP from 4:3 skips portrait
}


def broken(unpacked: tuple[list[Block], bytes], addr: int, old: str, new: str) -> bytes:
    blocks, tail = list(unpacked[0]), unpacked[1]
    code = bytearray(blocks[0].code)
    o = addr - BASE
    if code[o:o + len(old) // 2].hex() != old:
        raise SystemExit(f"{addr:#x}: {code[o:o + len(old) // 2].hex()} is not the stock {old}")
    code[o:o + len(new) // 2] = bytes.fromhex(new)
    blocks[0] = Block(blocks[0].header, bytes(code), blocks[0].trailer)
    return repack(blocks, tail)


def main(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    stock, made = unpack(STOCK.read_bytes()), []
    for name, (addr, old, new, _) in BROKEN.items():
        p = out / f"{name}.BIN"
        p.write_bytes(broken(stock, addr, old, new))
        made.append(p)
    return made


if __name__ == "__main__":
    for p in main(Path(sys.argv[1])):
        print(p)
