"""BODY 1.M: E108 assignment tables only. No custom button dispatch."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x7E101020
START, END = 0x7E124000, 0x7E128000
CHOICES = ((111, 203), (271, 70))  # Picture Mode and Image Aspect


class Tables:
    def __init__(self, main, ops):
        self.main = main
        self.ops = ops
        self.pos = START

    def read(self, addr, fmt):
        return unpack_from("<" + fmt, self.main, addr - BASE)

    def edit(self, addr, data, note):
        off = addr - BASE
        self.ops.append(dict(block=0, offset=hex(off), note=note,
                             expect=self.main[off:off + len(data)].hex(), new=data.hex()))

    def extend(self, source, size, extra, note):
        # Copy the original records directly from stock, preserving order,
        # flags and any unused fields. Never write a source table in place.
        target = self.pos
        self.pos += size + len(extra)
        if self.pos > END:
            raise ValueError("Fn tables exceed the reset bank")
        self.ops.append(dict(block=0, offset=hex(target - BASE), note=note,
                             expect_sha256=sha256(b"\xff" * (size + len(extra))).hexdigest(),
                             parts=[dict(copy=hex(source - BASE), length=size), dict(hex=extra.hex())]))
        return target


def picker(t, index, setting, count):
    desc = 0x7E5488D0 + 20 * (setting - 47)
    values, = t.read(desc + 4, "I")
    extra = b"".join(pack("<H", code) for code, _ in CHOICES)
    dest = t.extend(values, 2 * count, extra, f"Setting {setting} values")
    t.edit(desc + 4, pack("<I", dest), "Assignment value list")
    t.edit(desc + 12, pack("<H", 2 * (count + 2)), "Assignment value bytes")
    # The middle (icon) list only includes choices with native bitmaps.
    # The other two lists hold the labels and help for every choice.
    row = 0x7EDDE9F4 + 28 * index
    parent = 0x7EDD55C4 + 60 * index
    extra = b"".join(pack("<IH16xH", code, label, 4) for code, label in CHOICES)
    for pointer, length, n, name in [
        (row + 12, row + 2, count, "labels"),
        (row + 20, row + 6, count, "help"),
        (parent, parent + 4, t.read(parent + 4, "H")[0], "menu"),
    ]:
        source, = t.read(pointer, "I")
        dest = t.extend(source, n * 24, extra, f"Setting {setting} {name}")
        t.edit(pointer, pack("<I", dest), f"Assignment {name} pointer")
        t.edit(length, pack("<H", n + 2), f"Assignment {name} count")


def maps(t, rules):
    # Follow the availability of assignment 106. Keep forced Art Fade,
    # the forced second-button function and Off as native results.
    copies = {}
    for i in range(83):
        field = rules + 16 * i + 8
        source, count = t.read(field, "II")
        if source not in copies:
            pairs = dict(t.read(source + 4 * j, "HH") for j in range(count))
            result = pairs[106]
            extra = b"".join(pack("<HH", code, code if result == 106 else result) for code, _ in CHOICES)
            copies[source] = t.extend(source, count * 4, extra, f"Assignment map {source:#x}")
        t.edit(field, pack("<II", copies[source], count + 2), f"Assignment rule {i} map and count")


def spec(main, parent):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "84b679e5130f1698d37327e34ca141f365cc1b556828b0a42318f739d8a11781":
        raise ValueError("expected BODY 1.R spec")
    result = json.loads(parent)
    result.update(name="e-p5-v27-picker", description="#155: E-P5 BODY 1.M, Picture Mode and Image Aspect "
                  "assignment tables only. Emulator only.")
    result["ops"][0].update(new="1.M\0".encode("utf-16le").hex(), note="BODY 1.M")
    t = Tables(main, result["ops"])
    picker(t, 0, 47, 20)
    picker(t, 1, 49, 26)
    for site, flags in [(0x7EACEE1A, False), (0x7EACEE2C, True)]:
        source, = t.read(site, "I")
        extra = b"".join(pack("<II", code, 1 if flags else label) for code, label in CHOICES)
        dest = t.extend(source, 30 * 8, extra, "Parent row lookup")
        t.edit(site, pack("<I", dest), "Parent row table")
        t.edit(site + 5, b"\x20", "Parent row search count")
    maps(t, 0x7E513BAC)
    maps(t, 0x7E515BE8)
    return result


if __name__ == "__main__":
    image = ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin"
    parent = ROOT / "builds/e-p5-v27-residency.json"
    Path(sys.argv[1]).write_text(json.dumps(spec(image.read_bytes(), parent.read_bytes()), indent=2) + "\n")
