"""Build the E108 aspect-ratio spec from the decoded 1.8 MAIN."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research_notes/E-P3 site map"))
from strip_icons import HIGHLIGHT, encode, pixels

BASE = 0x7E101020
ORDER = (1, 3, 2, 4, 9, 5, 6, 8, 7)
WIDE = {6: (2, 1), 7: (65, 24), 8: (21, 9)}
HEIGHT = {6: 320, 7: 236, 8: 274}
CHOICES = 0x7E128020
LABELS = {5: "5:4", 6: "2:1", 8: "21:9", 7: "65:24"}
DIRECTORY = 0x7E129000
FIRST = 0xD00


def half(*values):
    return struct.pack(f"<{len(values)}H", *values)


def word(value):
    return struct.pack("<I", value)


class Edits:
    def __init__(self, main):
        if hashlib.sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
            raise ValueError("expected E108 1.8 MAIN")
        self.main = main
        self.ops = []

    def at(self, address, data, note):
        offset = address - BASE
        old = self.main[offset:offset + len(data)]
        if offset < 0 or len(old) != len(data):
            raise ValueError(f"outside MAIN: {address:#x}")
        if old != data:
            guard = (dict(expect=old.hex()) if len(old) <= 48 else
                     dict(expect_sha256=hashlib.sha256(old).hexdigest()))
            self.ops.append(dict(block=0, offset=hex(offset), **guard, new=data.hex(), note=note))

    def extend(self, target, pointer, extra):
        # Preserve the five original records in their original order.
        source = struct.unpack_from("<I", self.main, pointer - BASE)[0]
        size = 120 + len(extra)
        self.ops.append(dict(block=0, offset=hex(target-BASE), note=f"Extend choices at {source:#x}",
                             expect_sha256=hashlib.sha256(b"\xff" * size).hexdigest(),
                             parts=[dict(copy=hex(source-BASE), length=120), dict(hex=extra.hex())]))
        self.at(pointer, word(target), "Extended list of nine aspect records")
        return target + size


def menu(p):
    # Type 5 holds up to 15 ASCII characters and a NUL at record +6.
    # The RAW row always shows full sensor dimensions.
    cursor = 0x7E128040
    for addr in [0x7EDDB31A, 0x7EDB696A, 0x7EDB4912]:
        p.at(addr, half(9), "Aspect choice count")
    tables = [(0x7EDB696C, None), (0x7EDB4914, None), (0x7EDB4918, None),
              (0x7EDDB330, None), (0x7EDDB334, -1), (0x7EDDB338, 0)]
    for addr in range(0x7EDDB2E0, 0x7EDDB318, 8):
        tables.append((addr + 4, struct.unpack_from("<I", p.main, addr - BASE)[0]))
    for pointer, column in tables:
        if pointer in (0x7EDB4914, 0x7EDB4918):
            cursor = p.extend(cursor, pointer, icon_rows(pointer == 0x7EDB4918))
            continue
        extra = bytearray()
        for code, label in LABELS.items():
            if column == -1:
                label = "4608x3456"
            elif column is not None:
                row = code if code == 5 else 3
                offset = (row - 1) * 40 + column * 2
                w, h = (struct.unpack_from("<H", p.main, table - BASE + offset)[0]
                        for table in (0x7E552D88, 0x7E552EF0))
                if code != 5:
                    w, h = crop(w, code)
                label = f"{w}x{h}"
            extra.extend(struct.pack("<IH16sH", code, 0, label.encode("ascii"), 5))
        cursor = p.extend(cursor, pointer, extra)
    # Live Control's bottom strip has its own count and pointers. Missing
    # entries lead to a null fallback object at 0x7EACC2D2. Keep its
    # native order, which differs from the sidebar for square and portrait.
    p.at(0x7EDABB48, word(9), "Live Control strip count")
    end = p.extend(0x7E12D800, 0x7EDABB40, icon_rows(False))
    p.extend(end, 0x7EDABB44, icon_rows(True))


def icon_rows(active):
    return b"".join(struct.pack("<IH16xH", code, FIRST + 2*i + active, 3)
                    for i, code in enumerate(LABELS))


def badges(p):
    # MAIN and the resource directory use different aliases of DRAM.
    # Keep the entire native pointer directory, including the null entry.
    alias = 0x40000000
    p.ops.append(dict(block=1, offset="0x7f0", expect="e4857ebf", new=word(DIRECTORY + alias).hex(),
                      note="OSD bitmap directory including the twelve new badges"))
    directory, images = bytearray(), bytearray()
    start = DIRECTORY + 4 * (FIRST + 12)
    for label in LABELS.values():
        for active in (False, True):
            w, h, image = pixels(label, active)
            if active:
                # E108's yellow ramp is at 84..95, not the E085 indices.
                image = image.translate(bytes.maketrans(bytes(HIGHLIGHT), bytes([84, 86, 87, 89, 90, 91, 93, 94, 95])))
            data = encode(w, h, image)
            address = start + len(images) + alias
            directory.extend(word(address))
            images.extend(struct.pack("<4H4I", 14, w, h, 8, 0, len(data), address + 24, 0))
            images.extend(data)
    # The SCP recolours opaque pixels. The digits must be transparent.
    tiles = bytearray()
    for label in LABELS.values():
        w, h, image = pixels(label, False)
        data = encode(w, h, bytes(22 if pixel == 4 else 0 for pixel in image))
        address = 0x7E12DC40 + len(tiles) + alias
        directory.extend(word(address))
        tiles.extend(struct.pack("<4H4I", 14, w, h, 8, 0, len(data), address + 24, 0))
        tiles.extend(data)
    p.at(0x7E12DC40, tiles, "Super Control Panel aspect masks")
    p.ops.append(dict(block=0, offset=hex(DIRECTORY - BASE),
                      expect_sha256=hashlib.sha256(b"\xff" * (start - DIRECTORY)).hexdigest(),
                      parts=[dict(source_block=1, copy="0x28d9c4", length=FIRST*4), dict(hex=directory.hex())],
                      note="Keep all stock bitmaps before the new aspect badges"))
    p.at(start, images, "Normal and highlighted aspect bitmaps")


def panel(p):
    # The tile subtracts two from the display code. The picker opened
    # with OK instead uses a one-based index and 16-byte mapping records.
    grid, direct = 0x7E12DA00, 0x7E12DA50
    rows = b"".join(struct.pack("<II", code, index) for index, code in enumerate(LABELS, 7))
    p.ops.append(dict(block=0, offset=hex(grid-BASE), note="SCP aspect display codes",
                      expect_sha256=hashlib.sha256(b"\xff" * 72).hexdigest(),
                      parts=[dict(copy="0xcac74c", length=40), dict(hex=rows.hex())]))
    p.at(0x7EACE780, word(grid) + bytes([0x85, 9]), "SCP aspect lookup and count")
    rows = b"".join(struct.pack("<4I", code, index, 0, 0) for index, code in enumerate(LABELS, 6))
    p.ops.append(dict(block=0, offset=hex(direct-BASE), note="Direct selector aspect indices",
                      expect_sha256=hashlib.sha256(b"\xff" * 144).hexdigest(),
                      parts=[dict(copy="0xcaffcc", length=80), dict(hex=rows.hex())]))
    p.at(0x7EDB15FC, word(9) + word(direct), "Direct selector lookup and count")
    for pointer, table, first, stride in [(0x7ED2F37C, 0x7E12DAE0, FIRST+8, 1),
                                         (0x7ED60DA0, 0x7E12DB84, FIRST, 2)]:
        source = struct.unpack_from("<I", p.main, pointer-BASE)[0]
        icons = b"".join(struct.pack("<4I", 65535, 7, 7, first + i*stride) for i in range(4))
        p.ops.append(dict(block=0, offset=hex(table-BASE), note="SCP icons and colours",
                          expect_sha256=hashlib.sha256(b"\xff" * 162).hexdigest(),
                          parts=[dict(copy=hex(source-BASE), length=80), dict(hex=(icons + bytes(18)).hex())]))
        p.at(pointer - 3, bytes([9, 0, 0]) + word(table) + word(table + 144), "Nine SCP icons")


def shooting(p):
    # Leave the native 4:3 hide/show predicate intact. Reject IDs outside
    # 2..9 at the original return, then load the display code and store it
    # through the original instruction at 0x7EA37D00.
    p.at(0x7EA37CAF, bytes.fromhex("a002c40ea009c50aca3b"), "Bound the shooting aspect lookup")
    p.at(0x7EA37CF2, b"\xfc\xdc" + word(0x7E128E00) + bytes.fromhex("f160f040ca04"),
         "Read the display code for the chosen aspect")
    p.at(0x7E128E00, bytes([0, 2, 4, 3, 5, 7, 8, 10, 9, 6]), "Setting to display code")
    # MENU exit assembles a separate 34-byte display message (group 43).
    # The two searches share a count. The second field is a different,
    # five-entry display index: retain its cleared value for the additions.
    for pointer, table, codes in [(0x7EADF4FE, 0x7E128EE0, (7, 8, 9, 10)),
                                  (0x7EADF507, 0x7E128F28, (0, 0, 0, 0))]:
        source = struct.unpack_from("<I", p.main, pointer-BASE)[0]
        extra = b"".join(struct.pack("<II", k, v) for k, v in zip(LABELS, codes))
        p.ops.append(dict(block=0, offset=hex(table-BASE), note="Group 43 aspect mapping",
                          expect_sha256=hashlib.sha256(b"\xff" * 72).hexdigest(),
                          parts=[dict(copy=hex(source-BASE), length=40), dict(hex=extra.hex())]))
        p.at(pointer, word(table), "Group 43 full lookup")
        p.at(pointer + 48, word(table + 8), "Group 43 lookup without 4:3")
    p.at(0x7EADF503, b"\x09", "Group 43 count")
    p.at(0x7EADF533, b"\x08", "Group 43 count without 4:3")
    # The three layouts have identical compare chains, icon rows and colour
    # entries. Zero is hidden before the switch. Unknown codes use row 0.
    p.at(0x7E128E10, bytes([0, 0, 0, 4, 1, 3, 2, 5, 6, 7, 8]), "Display code to badge index")
    table = 0x7E128E20
    rows = b"".join(struct.pack("<4I", 65535, 7, 7, FIRST + 2*i) for i in range(4))
    p.ops.append(dict(block=0, offset=hex(table-BASE), note="Shooting badges and colour entries",
                      expect_sha256=hashlib.sha256(b"\xff" * 162).hexdigest(),
                      parts=[dict(copy=hex(0x7ED19D84-BASE), length=80), dict(hex=(rows + bytes(18)).hex())]))
    for switch, pointer in [(0x7EA74CFC, 0x7ECEBCA4), (0x7EA7A2C5, 0x7ECF7078),
                            (0x7EA91671, 0x7ED1D024)]:
        p.at(switch, bytes.fromhex("a00ac522fcdd") + word(0x7E128E10) + bytes.fromhex("f161f049ca16"),
             "Bounded display code to shooting icon lookup")
        p.at(pointer - 3, bytes([9, 0, 0]) + word(table) + word(table + 144), "Nine shooting icons")


def control_sizes(p):
    table = 0x7E128C00
    data = bytearray(half(*ORDER))
    for i in range(8):
        column, *original = struct.unpack_from("<11H", p.main, 0x7EDF71CA - BASE + i * 22)
        data.extend(half(column))
        for axis, start in enumerate((0x7E552D88, 0x7E552EF0)):
            old = original[axis*5:axis*5+5]
            narrow = struct.unpack_from("<H", p.main, start - BASE + 160 + 2*column)[0]
            data.extend(half(*old, narrow, *(crop(original[1], code)[axis] for code in (6, 8, 7))))
    p.at(table, data, "Live Control size list")
    p.at(0x7EB22DB5, word(table), "Live Control aspect IDs")
    p.at(0x7EB22DA6, word(table+18), "Live Control size rows")
    p.at(0x7EB22DC6, bytes([20]), "Height offset")
    p.at(0x7EB22DD5, bytes([9]), "Aspect count")
    p.at(0x7EB22DDB, bytes([38]), "Size stride")


def live(p):
    p.at(0x7E4F1ACC, bytes([19, 15, 2, 1, 65, 24, 21, 9]), "Live ratios for IDs 5–8")
    for table in (0x7E4F1AE0, 0x7E4F1BE2):
        for code, h in [(5, 480), *HEIGHT.items()]:
            w = 608 if code == 5 else 640
            p.at(table + 10 * (code - 1), half(code, w, h, (640-w)//2, (480-h)//2), f"Live rectangle {code}")
    p.at(0x7E4F286C, word(0x7E3A8459) * 2, "Live height crop for indices 5 and 6")
    for branch in (0x7E3B49F5, 0x7E3B49F9):
        p.at(branch + 1, bytes([0x7E3B4A02 - branch]), "Use the wide crop calculation")
    for table in (0x7E4C8896, 0x7E4DC58C):
        p.at(table + 40, half(8, 312, 0, 240, 0, 320, 40, 200, 0, 320, 61, 179, 0, 320, 51, 189),
             "320×240 focus windows")
    p.at(0x7E507484 + 40, half(16, 624, 0, 480, 0, 640, 80, 400, 0, 640, 122, 358, 0, 640, 103, 377),
         "640×480 focus windows")


def review(p):
    # Swap the independent 16:9 loads so each wide case can branch to
    # its mov 640. Keep the 640×512 and 384×512 paths and their rounding.
    for start, width, height in [(0x7E738F6B, 0x2E, 0x2F), (0x7E73903E, 0x2F, 0x2E)]:
        p.at(start, bytes([height]) + half(360) + bytes([width]) + half(640), "Shared wide review width")
        for code, h in HEIGHT.items():
            at = start + 19 + 5 * (code - 6)
            jump = struct.pack("<b", start - at)
            p.at(at, bytes([height]) + half(h) + b"\xca" + jump, f"Immediate review height {code}")


def crop(width, code):
    x, y = WIDE[code]
    step = 2 if width == 160 else 8
    return width, step * round(width * y / (x * step))


def recording(p):
    # The first full-frame MakerNote writer classifies 6 and 7 as tall
    # crops in stock. Use the same full-width path as 16:9 and 21:9.
    p.at(0x7E55286C, word(0x7E3F2BA3) * 2, "Centre the 2:1 and 65:24 full-frame MakerNotes")
    # Each aspect has twenty size classes. Keep the holes and use the
    # 16:9 widths, including the camera's dedicated thumbnail class.
    widths = struct.unpack_from("<20H", p.main, 0x7E552D88 - BASE + 80)
    for code in WIDE:
        rows = [crop(w, code) for w in widths]
        for i, table in enumerate((0x7E552D88, 0x7E552EF0)):
            p.at(table + 40 * (code - 1), half(*(r[i] for r in rows)), f"JPEG dimension {i}, aspect {code}")
        w, h = crop(4608, code)
        for table, value in [(0x7E5531AC, 82), (0x7E5531BE, 64*h//3456), (0x7E5531D0, 640),
                             (0x7E5531E2, HEIGHT[code]), (0x7E5531F4, w), (0x7E553218, h)]:
            p.at(table + 2 * (code - 1), half(value), f"Recording geometry {code}")
    for directory, count, stride in [(0x7E9321D4, 16, 8), (0x7E98C07C, 17, 12)]:
        for index in range(count):
            table, size = struct.unpack_from("<II", p.main, directory - BASE + index * 8)
            # Class 16 begins with a second 4:3 entry. Do not crop video.
            first = table + (size == 16) * stride
            fmt = "<HH" if stride == 8 else "<II"
            w, h = struct.unpack_from(fmt, p.main, first - BASE + 2 * stride + 4)
            if not w or struct.unpack_from(fmt, p.main, first - BASE + 4) == (w, h):
                continue
            for code in WIDE:
                p.at(first + (code - 1) * stride + 4, struct.pack(fmt, *crop(w, code)),
                     f"Size class {size}, aspect {code}")


def spec(main):
    p = Edits(main)
    p.at(0x7E128010, "1.S\0".encode("utf-16le"), "BODY 1.S")
    p.at(0x7EAC86FE, word(0x7E128010), "BODY format pointer")
    p.at(CHOICES, bytes(ORDER), "Keep all five native choices before the four additions")
    p.at(0x7E54984C, word(CHOICES), "Image Aspect setting 271")
    p.at(0x7E549854, half(len(ORDER)), "Image Aspect count")
    menu(p)
    badges(p)
    panel(p)
    shooting(p)
    control_sizes(p)
    live(p)
    review(p)
    recording(p)
    return dict(name="e-p5-v27-aspects-scp", description="#156: E-P5 BODY 1.S, nine aspect choices including Live SCP.",
                stock="OLY_E_108_1800_0000_0000.BIN",
                stock_sha256="cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd",
                sha256="c1bc69098ee828fe6bba322624dc7d73cdc8c6272ae5cafc181bf2bcc19aa983", ops=p.ops)


if __name__ == "__main__":
    source = ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin"
    Path(sys.argv[1]).write_text(json.dumps(spec(source.read_bytes()), indent=2, ensure_ascii=False) + "\n")
