"""Turn the loadable sections of a linked mn10300 ELF (C or assembly built with build/toolchain) into build-spec ops.

    python3 -I tools/elf_ops.py prog.elf stock.BIN > ops.json

One op per allocated, non-empty PROGBITS section: `new` is the section, `expect` the stock bytes at the same place
(so the usual make.apply check refuses a section that lands on anything but the bytes the link script was written
for). Addresses are block 0 runtime addresses; the 0xAF.. / 0x6F.. aliases of the same RAM are the same place.
No .bss: the camera copies the image once, nothing zeroes it, so the link script must keep it empty.
"""
import json, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from oe import unpack

BASE = 0x6F191420          # E-P1 1.4: runtime address of block 0 offset 0
ALIAS = 0x0FFFFFFF         # 0x6F.. cached, 0xAF.. uncached: the same RAM
EM_MN10300, SHT_PROGBITS, SHF_ALLOC = 89, 1, 2


def sections(elf: bytes) -> list[tuple[str, int, bytes]]:
    """(name, address, bytes) of every allocated, non-empty PROGBITS section."""
    if elf[:6] != b"\x7fELF\x01\x01" or struct.unpack_from("<H", elf, 18)[0] != EM_MN10300:
        raise SystemExit("refusing: not a 32-bit little-endian mn10300 ELF")
    shoff = struct.unpack_from("<I", elf, 32)[0]
    entsize, num, strndx = struct.unpack_from("<3H", elf, 46)
    heads = [struct.unpack_from("<10I", elf, shoff + i * entsize) for i in range(num)]
    strtab = elf[heads[strndx][4]:][:heads[strndx][5]]
    out = []
    for name, typ, flags, addr, off, size, *_ in heads:
        if typ == SHT_PROGBITS and flags & SHF_ALLOC and size:
            out.append((strtab[name:strtab.index(b"\0", name)].decode(), addr, elf[off:off + size]))
    return out


def to_ops(elf: bytes, stock_code: bytes, base: int = BASE) -> list[dict]:
    ops = []
    for name, addr, data in sections(elf):
        off = (0x60000000 | addr & ALIAS) - base
        if off < 0 or off + len(data) > len(stock_code):
            raise SystemExit(f"refusing: section {name} at {addr:#x} is outside block 0")
        ops.append({"block": 0, "offset": hex(off), "expect": stock_code[off:off + len(data)].hex(),
                    "new": data.hex(), "note": f"{name} at {addr:#x} ({len(data)} B, from the ELF)"})
    return ops


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    blocks, _ = unpack(Path(argv[1]).read_bytes())
    print(json.dumps(to_ops(Path(argv[0]).read_bytes(), blocks[0].code), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
