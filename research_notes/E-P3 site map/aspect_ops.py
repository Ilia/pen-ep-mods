"""#145: the byte-level patch list of the E-P3 aspect build (5:4, 2:1, 21:9, 65:24), computed from the stock bytes. Research
tool: it writes no firmware and no builds/ file; the build step takes its ops.

    python3 -I "research_notes/E-P3 site map/aspect_ops.py" [out.json]      prints the ops by part, optionally writes them

Codes 1-4 and 9 (3:4) stay stock. 5 = 5:4 (stock still sizes, live view 19:15 = 76 of 80 cells, as camera-proven on the
E-P1), 6 = 2:1, 7 = 65:24, 8 = 21:9. New data and code sit in the route B region (#138 s12, camera probe P1 first).
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aspect_tables as T  # noqa: E402
from e3map import Body, TEXT_ARRAY, TEXT_OFF0, TEXT_PTR0, block1, body, dis  # noqa: E402

REGION, REGION_END = 0x6EA7E000, 0x6EA7E800
CODES = (6, 7, 8)
ORDER = (1, 3, 2, 4, 9, 5, 6, 8, 7)
TEXTS = {5: (1052, "5:4"), 6: (1053, "2:1"), 8: (1054, "21:9"), 7: (1055, "65:24")}   # PictBridge panorama paper names
TEXT_OF = {1: 292, 3: 291, 2: 293, 4: 294, 9: 295} | {c: t for c, (t, _) in TEXTS.items()}
RATIO_COPIES = (0x6E9E1E5C, 0x6E9E2884, 0x6E9E29AC, 0x6E9E376C, 0x6E9E9030)
RECTS = (0x6E9E1E78, 0x6E9E1FA0)
LV_BRANCH = {0x6E89E4A1: 0x6E89E4AD, 0x6E89E4A5: 0x6E89E4AD, 0x6E89ED54: 0x6E89ED61, 0x6E89ED58: 0x6E89ED61,
             0x6E8A0D2C: 0x6E8A0D38, 0x6E8A0D30: 0x6E8A0D38, 0x6E8A0EB8: 0x6E8A0EC4, 0x6E8A0EBC: 0x6E8A0EC4,
             0x6E8A0F70: 0x6E8A0F7C, 0x6E8A0F74: 0x6E8A0F7C}
LV_JUMP = (0x6E9E2988, 0x6E9E3748, 0x6E9E3B78, 0x6E9E909C)
WINDOW_SWITCHES = (0x6EE8F8AC, 0x6EE8F8D4, 0x6EE8F8FC, 0x6EEA4984, 0x6EEA6934, 0x6EEA695C, 0x6EEA6984, 0x6EEAC5EC)
CUT_SWITCH = 0x6E9BCF68
LV = {5: (608, 480), 6: (640, 320), 7: (640, 236), 8: (640, 274)}
SIZE_FN = (0x6F0C175A, 0x6F0C1990)
SIZE_CODES, SIZE_ROWS = 0x6F1D07DC, 0x6F1D07E6
GETTER_TAIL, PAGE_RET, ROW_TEXT_RET = 0x6F0FDBBF, 0x6F0F19A7, 0x6F0E1865
CAP, CAP_END, CAP_STORE_H = 0x6EB55BEE, 0x6EB55C26, 0x6EB55C3A


def u16(*v: int) -> bytes:
    return struct.pack(f"<{len(v)}H", *v)


def u32(*v: int) -> bytes:
    return struct.pack(f"<{len(v)}I", *v)


def rel8(at: int, to: int) -> bytes:
    """Displacement byte of a short branch at `at`."""
    d = to - at
    if not -128 <= d <= 127:
        raise ValueError(f"short branch {at:#x} -> {to:#x}: {d}")
    return struct.pack("b", d)


def jmp32(at: int, to: int) -> bytes:
    return b"\xdc" + struct.pack("<i", to - at)


def size(w: int, code: int) -> tuple[int, int]:
    """{w, h} of a new code: heights to a multiple of 8, thumbnails (160 wide) to an even number (the stock 7:5 row)."""
    return w, T.height(w, code, 2 if w == 160 else 8)


class Ops:
    """Patch list; every op reads its expected bytes from stock and refuses to touch a byte twice."""

    def __init__(self, b: Body):
        self.b, self.ops, self.taken, self.free = b, [], set(), REGION

    def at(self, a: int, new: bytes, part: str, note: str, stock: bytes | None = None) -> None:
        old = self.b.at(a, len(new))
        if stock is not None and old != stock:
            raise ValueError(f"{a:#x}: stock {old.hex()} is not {stock.hex()} ({note})")
        cells = set(range(a, a + len(new)))
        if cells & self.taken:
            raise ValueError(f"{a:#x}: byte patched twice ({note})")
        self.taken |= cells
        if old != new:
            self.ops.append({"block": 0, "address": a, "offset": f"{a - self.b.base:#x}", "expect": old.hex(),
                             "new": new.hex(), "part": part, "note": note})

    def put(self, data: bytes, part: str, note: str) -> int:
        """Place data or code in the region, 4-aligned; the file bytes there must be 0xFF."""
        a = (self.free + 3) & ~3
        if a + len(data) > REGION_END:
            raise ValueError("region full")
        self.at(a, data, part, note, b"\xff" * len(data))
        self.free = a + len(data)
        return a


def live_view(p: Ops) -> None:
    for t in RATIO_COPIES:
        p.at(t + 8, bytes([19, 15, 2, 1, 65, 24, 21, 9]), "LV", "ratio bytes, codes 5-8", bytes([5, 4, 7, 6, 6, 5, 7, 5]))
    for t in RECTS:
        for c, (w, h) in LV.items():
            p.at(t + 10 * (c - 1), u16(c, w, h, (640 - w) // 2, (480 - h) // 2), "LV", f"LCD rect, code {c}")
    for a, to in LV_BRANCH.items():
        p.at(a, b"\xc8" + rel8(a, to), "LV", "beq of index 5 / 6 -> height class")
    for t in LV_JUMP:
        p.at(t + 20, u32(p.b.u32(t + 4)) * 2, "LV", "jump words of index 5, 6 -> height class")


def af_windows(p: Ops) -> None:
    for t in (0x6E9B9552, 0x6E9C8468):
        p.at(t + 40, u16(8, 312, 0, 240, 0, 320, 40, 200, 0, 320, 61, 179, 0, 320, 51, 189), "AF", "AF window, codes 5-8")
    p.at(0x6E9F2800 + 40, u16(16, 624, 0, 480, 0, 640, 80, 400, 0, 640, 124, 356, 0, 640, 104, 376), "AF",
         "AF window 640 x 480, codes 5-8")


def still(p: Ops) -> None:
    wide = struct.unpack("<18H", p.b.at(T.W_ROWS + 36 * 2, 36))                 # the 16:9 row's widths
    full = [struct.unpack("<18H", p.b.at(t, 36)) for t in (T.W_ROWS, T.H_ROWS)]
    for c in CODES:
        rows = [size(w, c) if w else (0, 0) for w in wide]
        p.at(T.W_ROWS + 36 * (c - 1), u16(*(r[0] for r in rows)), "still", f"W per size class, code {c}")
        p.at(T.H_ROWS + 36 * (c - 1), u16(*(r[1] for r in rows)), "still", f"H per size class, code {c}")
        w, h = size(4032, c)
        p.at(0x6E9FB5AE + 2 * (c - 1), u16(84), "still", f"grid width A, code {c}")
        p.at(0x6E9FB5C0 + 2 * (c - 1), u16(60 * h // 3024), "still", f"grid height B, code {c}")
        p.at(0x6E9FB5D2 + 2 * (c - 1), u16(640), "still", f"frame width C, code {c}")
        p.at(0x6E9FB5E4 + 2 * (c - 1), u16(LV[c][1]), "still", f"frame height D, code {c}")
        p.at(0x6E9FB5F6 + 2 * (c - 1), u16(w), "still", f"full-frame W, code {c}")
        p.at(0x6E9FB61A + 2 * (c - 1), u16(h), "still", f"full-frame H, code {c}")
        for half in (0, 18):
            p.at(0x6E9FB63E + half + 2 * (c - 1), u16(84), "still", f"grid 2 width, code {c}")
            p.at(0x6E9FB662 + half + 2 * (c - 1), u16(-(-62 * h // 3024)), "still", f"grid 2 height, code {c}")
        for k in range(18):
            w, h = rows[k] if wide[k] else rows[0]
            fw, fh = (full[0][k], full[1][k]) if wide[k] else (full[0][0], full[1][0])
            p.at(0x6E9FB50C + 9 * k + c - 1, bytes([100 * w * h // (fw * fh)]), "still", f"area % class {k}, code {c}")
        p.at(0x6E9FB090 + 4 * (c - 1), u32(0x6E8E4CC8), "still", f"AspectFrame jump word, code {c}")
        p.at(0x6E93A230 + 4 * c, u16(128, 2 * round(64 * T.RATIO[c][1] / T.RATIO[c][0])), "still", f"128 x 96 size, code {c}")
        p.at(T.img(0x6034B15C) + 2 * c, bytes(T.RATIO[c]), "still", f"capture ratio pair, code {c}")


def playback(p: Ops) -> None:
    for a, rows in T.ram_sets(p.b):
        for c in CODES:
            p.at(T.img(a) + 4 * c, u16(*size(rows[3][0], c)), "playback", f"size set {rows[1][0]}, code {c}")
    for d, n in ((T.DIR32, 4), (T.DIR16, 2)):
        for cls, (a, rows) in T.lists(p.b, d, n).items():
            wide = next(w for c, w, _ in rows if c == 3)
            if not wide or cls == 1:                                            # class 1 is 1920 x 1080 for every code
                continue
            for k, (c, _, _) in enumerate(rows):
                if c in CODES:
                    w, h = size(wide, c)
                    p.at(a + k * (4 + 2 * n) + 4, u32(w, h) if n == 4 else u16(w, h), "playback",
                         f"size list class {cls}, code {c}")
    to = lambda at, x: b"\xc8" + rel8(at, x)                                    # noqa: E731
    a = CAP
    code = bytes.fromhex("af06") + b"\xc0" + rel8(a + 2, CAP_END)               # cmp 6,d3 ; blt CAP_END
    code += bytes.fromhex("af08") + b"\xc1" + rel8(a + 6, CAP_END)              # cmp 8,d3 ; bgt CAP_END
    code += bytes.fromhex("891dfac9000a") + b"\xc3" + rel8(a + 14, CAP_END)     # w <= 2560: CAP_END
    code += bytes.fromhex("2c000af072")                                         # mov 2560,d0 ; movhu d0,(a2)
    for c in (6, 7):
        code += b"\x2c" + u16(size(2560, c)[1]) + bytes([0xAF, c])              # mov H,d0 ; cmp c,d3 ; beq store
        code += to(a + len(code), CAP_STORE_H)
    code += b"\x2c" + u16(size(2560, 8)[1])
    code += b"\xca" + rel8(a + len(code), CAP_STORE_H)
    p.at(a, code.ljust(CAP_END - CAP, b"\xcb"), "playback", "playback cap, codes 6-8")


def bra_case(p: Ops, table: int) -> tuple[bytes, int]:
    """(code of the 16:9 case of a window switch up to its `bra`, the address the `bra` goes to)."""
    a, code = p.b.u32(table + 12), b""
    for ad, by, t in dis(p.b, a, 24):
        if t.startswith("bra"):
            return code, ad + struct.unpack("b", by[1:2])[0]
        code += by
    raise ValueError(f"{table:#x}: no bra in the 16:9 case")


def gui_windows(p: Ops) -> None:
    """New cases = the stock 16:9 case with another height, in the region; the jump words point at them."""
    jobs = [(t, u16(360), {c: u16(size(640, c)[1]) for c in CODES}) for t in WINDOW_SWITCHES]
    jobs.append((CUT_SWITCH, b"\x80\x1e", {6: b"\x80\x28", 7: b"\x80\x3d", 8: b"\x80\x33"}))
    for t, old, new in jobs:
        code, end = bra_case(p, t)
        if code.count(old) != 1:
            raise ValueError(f"{t:#x}: 16:9 height not found once")
        for c in CODES:
            a = (p.free + 3) & ~3
            body_ = code.replace(old, new[c])
            p.put(body_ + jmp32(a + len(body_), end), "GUI", f"window switch {t:#x}, code {c}")
            p.at(t + 4 * c, u32(a), "GUI", f"window switch {t:#x} jump word, code {c}")
    p.at(p.b.u32(CUT_SWITCH + 20), b"\x80\x08", "GUI", "320 x 240 cut of 5:4: x 10 -> 8", b"\x80\x0a")


def menu(p: Ops) -> None:
    n = len(ORDER)
    values = p.put(bytes(ORDER), "menu", "value list of setting 392")
    p.at(0x6EA170A0 + 4, u32(values), "menu", "mode-controller record 392: value pointer", u32(0x6EA1578B))
    p.at(0x6EA170A0 + 12, u16(n), "menu", "mode-controller record 392: count 5 -> 9", u16(5))
    codes = p.put(u32(*ORDER), "menu", "Image Aspect page: codes")
    for a in (0x6F0F19EF, 0x6F0F1A3F, 0x6F0F1ADE):
        p.at(a, b"\xfc\xdc" + u32(codes), "menu", "page: code list address", b"\xfc\xdc" + u32(0x6F1E3C7C))
    cls = {k: dict((c, (w, h)) for c, w, h in rows) for k, (_, rows) in T.lists(p.b, T.DIR32, 4).items()}
    for k in cls:
        cls[k] |= {c: size(cls[k][3][0], c) for c in CODES if cls[k][3][0]}
    rows = b"".join(u16(TEXT_OF[c], 4032, 3024, *cls[0][c], *cls[11][c], *cls[7][c]) for c in ORDER)
    page = p.put(rows, "menu", "Image Aspect page: rows {text, sizes}")
    for a in (0x6F0F19E4, 0x6F0F1AD3):
        p.at(a, b"\xfc\xdc" + u32(page), "menu", "page: row table address", b"\xfc\xdc" + u32(0x60353938))
    find = bytes.fromhex("fad2ac00fcdc") + u32(codes) + bytes.fromhex("0478a8c809")   # a2 += 172 ; d1 = 0 ; L: d2 = (a0)
    find += bytes([0x50, 0x44, 0xA5, n, 0xC9, 0xF8, 0x04, 0x84])                      # next ; not found: index 0
    p.at(0x6F0F19A9, find.ljust(0x6F0F19E0 - 0x6F0F19A9, b"\xcb"), "menu", "page: code -> index by list search")
    p.at(0x6F0F1AB1, bytes([0xA0, n - 1]), "menu", "page: last index", b"\xa0\x04")
    p.at(0x6F0F1AC9, bytes([0x80, n - 1]), "menu", "page: wrap to the last index", b"\x80\x04")
    vt = p.put(b"".join(u32(c, TEXT_OF[c]) for c in ORDER) + struct.pack("<iI", -15, 0), "menu", "value -> text list")
    p.at(0x6EAF9F4C, u32(vt), "menu", "text directory word 5", u32(0x6F1E62F0))
    order = [p.b.u16(SIZE_ROWS + 22 * k) for k in range(8)]
    table = u16(*ORDER) + b"".join(u16(k, *(cls[k][c][0] for c in ORDER), *(cls[k][c][1] for c in ORDER)) for k in order)
    sizes(p, p.put(table, "menu", "pixel-size table, 9 codes"), n)


def sizes(p: Ops, table: int, n: int) -> None:
    """Point the two pixel-size functions at the table of n codes: addresses, the W -> H step, the row step, the count."""
    rows = table + 2 * n
    moved = {SIZE_CODES: table, SIZE_ROWS: rows, SIZE_ROWS + 2: rows + 2, SIZE_ROWS + 12: rows + 2 + 2 * n}
    short = {bytes([0x21, 12]): bytes([0x21, 2 + 2 * n]), bytes([0x21, 22]): bytes([0x21, 2 + 4 * n]),
             bytes([0xAA, 5]): bytes([0xAA, n])}
    for a, by, t in dis(p.b, SIZE_FN[0], SIZE_FN[1] - SIZE_FN[0]):
        v = struct.unpack("<I", by[-4:])[0] if len(by) == 6 else None
        if v in moved:
            p.at(a, by[:2] + u32(moved[v]), "menu", f"pixel sizes: {t.split()[0]} address")
        elif by in short:
            p.at(a, short[by], "menu", f"pixel sizes: {t}")


def getter(p: Ops) -> None:
    """Value alias for the stock GUI: 392 = 5 -> 1, 6-8 -> 3, except for the Image Aspect page and the menu row's text."""
    code = bytes.fromhex("f8fef84704f0f25d04f8fe08faca8801c900")          # sp -= 8 ; calls (a2) ; sp += 8 ; cmp 392,d2 ; bne out
    code += b"\x5c\x0c\xfc\xd8" + u32(PAGE_RET) + b"\xc8\0"               # a0 = return address ; the page: out
    code += b"\xfc\xd8" + u32(ROW_TEXT_RET) + b"\xc8\0"                    # the menu row's text: out
    code += bytes.fromhex("75a505c400a508c500")                             # d1 = value ; below 5, above 8: out
    code += bytes.fromhex("a5058503c904850165")                             # d1 = value == 5 ? 1 : 3 ; (a1) = d1
    out, code = len(code), bytearray(code)
    for k in (16, 26, 34, 39, 43):                                          # the branches to `out`
        code[k + 1] = out - k
    a = p.put(bytes(code) + bytes.fromhex("dfa00c"), "GUI", "getter stub: alias of 392")
    p.at(GETTER_TAIL, jmp32(GETTER_TAIL, a), "GUI", "getter 0x6F0FDBAE tail -> stub", bytes.fromhex("f0f2dfa00c"))


def texts(b1: bytes) -> list[dict]:
    """In-place English texts (UTF-16LE, NUL padded to the old length)."""
    out = []
    for tid, s in sorted(TEXTS.values()):
        o = struct.unpack_from("<I", b1, TEXT_ARRAY + 4 * tid)[0] - TEXT_PTR0 + TEXT_OFF0
        n = b1.index(b"\0\0", o) - o
        n += n % 2
        new = s.encode("utf-16-le").ljust(n, b"\0")
        if len(new) != n:
            raise ValueError(f"text {tid}: {s} is longer than the stock string")
        out.append({"block": 1, "offset": f"{o:#x}", "expect": b1[o:o + n].hex(), "new": new.hex(), "part": "text",
                    "note": f"English text {tid} -> {s}"})
    return out


def build(b: Body) -> Ops:
    p = Ops(b)
    for part in (live_view, af_windows, still, playback, gui_windows, menu, getter):
        part(p)
    return p


def main(argv: list[str]) -> int:
    p = build(body("e085"))
    ops = p.ops + texts(block1())
    for o in ops:
        print(f"{o['part']:9}{o.get('address', 0):#x} b{o['block']} {o['offset']:>9} {o['expect']} -> {o['new']}  {o['note']}")
    print(f"{len(ops)} ops, region {REGION:#x}-{p.free - 1:#x}")
    if argv:
        Path(argv[0]).write_text(json.dumps(ops, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
