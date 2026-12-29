"""E108 BODY 1.G: use Natural RGB for the two film families only."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_films import BASE, ROOT, STOCK, source


def routes(main):
    # These four keys have no collision. Search neither for the pointer
    # nor for the target instruction: both are shared by other modes.
    for mode, native in [(71, 0x7E22F62B), (72, 0x7E22F634),
                         (80, 0x7E22F62B), (81, 0x7E22F634)]:
        key = mode - 70
        offset = 0x7E47A140 - BASE + 8 * key
        if unpack_from("<II", main, offset) != (key, native):
            raise ValueError(f"unexpected E108 RGB route for mode {mode}")
        yield dict(block=0, offset=hex(offset + 4), expect=pack("<I", native).hex(),
                   new=pack("<I", 0x7E22F6B0).hex(), note=f"ISP {mode}: Natural RGB")


def spec(main):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    result = source("e-p5-v27-films", "207d2878bebeba5559c646f607d7ddd346b5354b227db6de1e53727ab13c4833")
    result.update(name="e-p5-v27-tones", description="#153: E-P5 BODY 1.G, film names, ISP tables and Natural RGB. Emulator only.")
    result["ops"][0].update(new="1.G\0".encode("utf-16le").hex(), note="BODY 1.G")
    result["ops"].extend(routes(main))
    return result


if __name__ == "__main__":
    data = spec((ROOT / "build" / STOCK / "b0.bin").read_bytes())
    Path(sys.argv[1]).write_text(json.dumps(data, indent=2) + "\n")
