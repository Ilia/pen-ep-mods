"""E-P1 2.7, issue #57: boxed icons "2:1", "21:9", "XPN" for the Live Control strip, the icon column and the info screens (2026-12-10).

The stock ratios are drawn from icons (black characters on a white rounded box); stock also holds such icons for the aspect codes the
E-P1 never offers.  Three of those are repainted here: GUI 1179 (7:6) -> "2:1", 1178 (7:5) -> "21:9", 1176 (6:5) -> "XPN", in both
stored sizes (variant 0 = 29x20, variant 1 = 50x35).  Block 1 only, 14 ops.

Image table (block 1): GUI id g (730..1555), variant v -> u32 at 0x65CC + 8 * (g - 730) + 4 * v = the runtime address of a 12-B record
{u16 w, u16 h, u32 data, u8 type 0, 3 pad}; runtime address = BASE1 + block-1 offset.  Data: u32 (h-1) | (w-1) << 12 | 1 << 24, then
nibbles, the low nibble of each byte first, each = colour << 2 | (run - 1): 4 colours, runs of 1..4, coded row by row; 0x00 pad to 4 B.
Colours: 0 outside the rounded corners, 1 outline and characters, 3 box fill (2 is not used by these icons).

"2:1" fits the slot of 1179.  "21:9" and "XPN" are longer than their slots, so they also take the pixel data of the help pictures 1244
and 1242 (shown only for never-offered codes: the base blanks element 2144 = 1244; 2143 = 1242 is code 7's), whose record slots become the new records: 1244 and 1242 then
show "21:9" and "XPN" too.  The two large slots of 1178 and 1179 are swapped ("21:9" needs the longer one).
    python3 -I icons.py        self-check on the stock file: every other image of the table still decodes to the same pixels
"""
import struct

BASE1 = 0xAFC84320                       # runtime address of block 1 offset 0 (for this table and its records)
TABLE, FIRST, LAST = 0x65CC, 730, 1555   # the image table of GUI ids 730..1555: 8 B per id (two variants)
CH = ".#+o"                              # art characters for colours 0..3
SIZE = {0: (29, 20), 1: (50, 35)}
ART = {
    ("2:1", 0): """
.###########################.
##ooooooooooooooooooooooooo##
#ooooooooooooooooooooooooooo#
#ooooooo###oooooooooo##ooooo#
#oooooo#####oooooooo###ooooo#
#ooooo###o###oooooo####ooooo#
#ooooo##ooo##oo##oo####ooooo#
#oooooooooo##oo##oooo##ooooo#
#oooooooooo##oooooooo##ooooo#
#ooooooooo###oooooooo##ooooo#
#ooooooooo##ooooooooo##ooooo#
#oooooooo###ooooooooo##ooooo#
#ooooooo###oooooooooo##ooooo#
#oooooo###ooooo##oooo##ooooo#
#ooooo###oooooo##oooo##ooooo#
#ooooo#######oooooooo##ooooo#
#ooooo#######oooooooo##ooooo#
#ooooooooooooooooooooooooooo#
##ooooooooooooooooooooooooo##
.###########################.
""",
    ("2:1", 1): """
...############################################...
..##############################################..
.###oooooooooooooooooooooooooooooooooooooooooo###.
###oooooooooooooooooooooooooooooooooooooooooooo###
##oooooooooooooooooooooooooooooooooooooooooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
##oooooooooooo####oooooooooooooooooo###ooooooooo##
##oooooooooo########ooooooooooooooo####ooooooooo##
##ooooooooo##########ooooooooooooo#####ooooooooo##
##ooooooooo####oo####oooooooooooo######ooooooooo##
##oooooooo####oooo####ooooooooooo######ooooooooo##
##oooooooo###oooooo###oooo###oooo##o###ooooooooo##
##oooooooo###oooooo###oooo###oooo#oo###ooooooooo##
##ooooooooooooooooo###oooo###ooooooo###ooooooooo##
##ooooooooooooooooo###oooooooooooooo###ooooooooo##
##oooooooooooooooo####oooooooooooooo###ooooooooo##
##oooooooooooooooo###ooooooooooooooo###ooooooooo##
##ooooooooooooooo####ooooooooooooooo###ooooooooo##
##oooooooooooooo####oooooooooooooooo###ooooooooo##
##ooooooooooooo####ooooooooooooooooo###ooooooooo##
##ooooooooooooo###oooooooooooooooooo###ooooooooo##
##oooooooooooo####oooooooooooooooooo###ooooooooo##
##ooooooooooo####ooooooooooooooooooo###ooooooooo##
##oooooooooo####oooooooooo###ooooooo###ooooooooo##
##ooooooooo####ooooooooooo###ooooooo###ooooooooo##
##ooooooooo###oooooooooooo###ooooooo###ooooooooo##
##oooooooo####oooooooooooooooooooooo###ooooooooo##
##oooooooo############oooooooooooooo###ooooooooo##
##oooooooo############oooooooooooooo###ooooooooo##
##oooooooo############oooooooooooooo###ooooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
###oooooooooooooooooooooooooooooooooooooooooooo###
.###oooooooooooooooooooooooooooooooooooooooooo###.
..##############################################..
...############################################...
""",
    ("21:9", 0): """
.###########################.
##ooooooooooooooooooooooooo##
#ooooooooooooooooooooooooooo#
#oooo###ooooo##oooooo###oooo#
#ooo#####ooo###ooooo#####ooo#
#oo###o###o####oooo###o###oo#
#oo##ooo##o####o##o##ooo##oo#
#ooooooo##ooo##o##o##ooo##oo#
#ooooooo##ooo##oooo##ooo##oo#
#oooooo###ooo##oooo###o###oo#
#oooooo##oooo##ooooo######oo#
#ooooo###oooo##oooooo##o##oo#
#oooo###ooooo##ooooooooo##oo#
#ooo###oooooo##o##o##ooo##oo#
#oo###ooooooo##o##o###o###oo#
#oo#######ooo##ooooo#####ooo#
#oo#######ooo##oooooo###oooo#
#ooooooooooooooooooooooooooo#
##ooooooooooooooooooooooooo##
.###########################.
""",
    ("21:9", 1): """
...############################################...
..##############################################..
.###oooooooooooooooooooooooooooooooooooooooooo###.
###oooooooooooooooooooooooooooooooooooooooooooo###
##oooooooooooooooooooooooooooooooooooooooooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
##ooooooo####ooooooooo###ooooooooooo####oooooooo##
##ooooo########oooooo####ooooooooo########oooooo##
##oooo##########oooo#####oooooooo##########ooooo##
##oooo####oo####ooo######oooooooo####oo####ooooo##
##ooo####oooo####oo######ooooooo####oooo####oooo##
##ooo###oooooo###oo##o###oo###oo###oooooo###oooo##
##ooo###oooooo###oo#oo###oo###oo###oooooo###oooo##
##oooooooooooo###ooooo###oo###oo###oooooo###oooo##
##oooooooooooo###ooooo###ooooooo###oooooo###oooo##
##ooooooooooo####ooooo###ooooooo###oooooo###oooo##
##ooooooooooo###oooooo###ooooooo####oooo####oooo##
##oooooooooo####oooooo###oooooooo####oo#####oooo##
##ooooooooo####ooooooo###oooooooo###########oooo##
##oooooooo####oooooooo###ooooooooo##########oooo##
##oooooooo###ooooooooo###oooooooooo#####o###oooo##
##ooooooo####ooooooooo###oooooooooooooooo###oooo##
##oooooo####oooooooooo###oooooooooooooooo###oooo##
##ooooo####ooooooooooo###oo###ooooooooooo###oooo##
##oooo####oooooooooooo###oo###oo###oooooo###oooo##
##oooo###ooooooooooooo###oo###oo####oooo####oooo##
##ooo####ooooooooooooo###oooooooo####oo####ooooo##
##ooo############ooooo###oooooooo##########ooooo##
##ooo############ooooo###ooooooooo########oooooo##
##ooo############ooooo###ooooooooooo####oooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
###oooooooooooooooooooooooooooooooooooooooooooo###
.###oooooooooooooooooooooooooooooooooooooooooo###.
..##############################################..
...############################################...
""",
    ("XPN", 0): """
.###########################.
##ooooooooooooooooooooooooo##
#ooooooooooooooooooooooooooo#
#oo##ooo##o######oo##ooo##oo#
#oo##ooo##o#######o##ooo##oo#
#ooo##o##oo##ooo##o###oo##oo#
#ooo##o##oo##ooo##o###oo##oo#
#oooo###ooo##ooo##o####o##oo#
#oooo###ooo##ooo##o####o##oo#
#oooo###ooo#######o####o##oo#
#oooo###ooo######oo##o####oo#
#oooo###ooo##oooooo##o####oo#
#oooo###ooo##oooooo##o####oo#
#ooo##o##oo##oooooo##oo###oo#
#ooo##o##oo##oooooo##oo###oo#
#oo##ooo##o##oooooo##ooo##oo#
#oo##ooo##o##oooooo##ooo##oo#
#ooooooooooooooooooooooooooo#
##ooooooooooooooooooooooooo##
.###########################.
""",
    ("XPN", 1): """
...############################################...
..##############################################..
.###oooooooooooooooooooooooooooooooooooooooooo###.
###oooooooooooooooooooooooooooooooooooooooooooo###
##oooooooooooooooooooooooooooooooooooooooooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
##oooooo###oooo###oo########ooo###oooo###ooooooo##
##oooooo###oooo###oo########ooo###oooo###ooooooo##
##ooooooo###oo###ooo#########oo####ooo###ooooooo##
##ooooooo###oo###ooo###ooo###oo####ooo###ooooooo##
##ooooooo###oo###ooo###ooo###oo####ooo###ooooooo##
##oooooooo######oooo###ooo###oo#####oo###ooooooo##
##oooooooo######oooo###ooo###oo#####oo###ooooooo##
##oooooooo######oooo###ooo###oo#####oo###ooooooo##
##oooooooo######oooo###ooo###oo#####oo###ooooooo##
##ooooooooo####ooooo###ooo###oo######o###ooooooo##
##ooooooooo####ooooo###ooo###oo######o###ooooooo##
##ooooooooo####ooooo#########oo######o###ooooooo##
##ooooooooo####ooooo########ooo###o######ooooooo##
##ooooooooo####ooooo########ooo###o######ooooooo##
##ooooooooo####ooooo###oooooooo###o######ooooooo##
##oooooooo######oooo###oooooooo###oo#####ooooooo##
##oooooooo######oooo###oooooooo###oo#####ooooooo##
##oooooooo######oooo###oooooooo###oo#####ooooooo##
##oooooooo######oooo###oooooooo###oo#####ooooooo##
##ooooooo###oo###ooo###oooooooo###ooo####ooooooo##
##ooooooo###oo###ooo###oooooooo###ooo####ooooooo##
##ooooooo###oo###ooo###oooooooo###ooo####ooooooo##
##oooooo###oooo###oo###oooooooo###oooo###ooooooo##
##oooooo###oooo###oo###oooooooo###oooo###ooooooo##
##oooooooooooooooooooooooooooooooooooooooooooooo##
###oooooooooooooooooooooooooooooooooooooooooooo###
.###oooooooooooooooooooooooooooooooooooooooooo###.
..##############################################..
...############################################...
""",
}


def decode(data):
    """(w, h, rows of colour indices) of the image whose data starts at data[0]"""
    hw = struct.unpack_from("<I", data, 0)[0]
    h, w = (hw & 0xFFF) + 1, (hw >> 12 & 0xFFF) + 1
    assert hw >> 24 == 1, hex(hw)
    px = []
    for y in data[4:]:
        for n in (y & 15, y >> 4):
            if len(px) < w * h:
                px += [n >> 2] * ((n & 3) + 1)
        if len(px) >= w * h:
            break
    assert len(px) == w * h, (len(px), w, h)
    return w, h, [px[r * w:(r + 1) * w] for r in range(h)]


def encode(rows, length=None):
    """the stored bytes, as stock codes them (longest runs, each row on its own, 0x00 pad to 4 B).  With `length`: the longest runs are
    split until the stream fills a slot of that many bytes (at most 3 pad bytes, as in stock), so the record behind the slot can stay"""
    h, w = len(rows), len(rows[0])
    assert all(len(r) == w for r in rows)
    runs = []
    for px in rows:
        i = 0
        while i < w:
            k = 1
            while k < 4 and i + k < w and px[i + k] == px[i]:
                k += 1
            runs.append([px[i], k])
            i += k
    while length and len(runs) < (length - 4) * 2 - 1 and any(k > 1 for _, k in runs):
        i = max(range(len(runs)), key=lambda j: runs[j][1])
        c, k = runs[i]
        runs[i:i + 1] = [[c, k // 2], [c, k - k // 2]]
    nib = [c << 2 | (k - 1) for c, k in runs] + [0] * (len(runs) % 2)
    out = struct.pack("<I", (h - 1) | (w - 1) << 12 | 1 << 24) + bytes(nib[j] | nib[j + 1] << 4 for j in range(0, len(nib), 2))
    out += b"\0" * ((length or -len(out) // 4 * -4) - len(out))
    assert len(out) == (length or len(out)) and decode(out)[2] == rows
    return out


def parse(text):
    return [[CH.index(c) for c in line] for line in text.strip("\n").split("\n")]


def slot(g, v):
    return TABLE + 8 * (g - FIRST) + 4 * v


def image(b1, g, v):
    """(w, h, rows) of GUI g variant v through the table of block 1 `b1`, None for an empty entry or another record type"""
    p = struct.unpack_from("<I", b1, slot(g, v))[0]
    if not p:
        return None
    w, h, q, typ = struct.unpack_from("<HHIB", b1, p - BASE1)
    return decode(b1[q - BASE1:q - BASE1 + 4 + w * h]) if typ == 0 and w else None


# (block-1 offset, kind, what, note).  kind: "px" = pixel data of ART[what] (a tuple: + the slot length to fill), "rec" = a record
# {w, h, data offset}, "tab" = the table word of (GUI, variant) -> a record offset
PLAN = (
    (0x04203C, "px", ("2:1", 0, 112), "GUI 1179 small (29x20): '2:1' (was 7:6), its own slot and length; record 0x420AC stays"),
    (0x041F50, "px", ("21:9", 0), "GUI 1178 small: '21:9' (was 7:5), over its old data and record and the data of GUI 1244 (help picture 7:5)"),
    (0x042030, "rec", (0, 0x041F50), "record of GUI 1178 small, in the record slot of GUI 1244"),
    (0x041D6C, "px", ("XPN", 0), "GUI 1176 small: 'XPN' (was 6:5), over its old data and record and the data of GUI 1242 (help picture 6:5)"),
    (0x041E50, "rec", (0, 0x041D6C), "record of GUI 1176 small, in the record slot of GUI 1242"),
    (0x07D400, "px", ("21:9", 1, 272), "the large (50x35) slot of GUI 1179 (272 B): '21:9' (was 7:6); its record 0x7D510 stays"),
    (0x07D2E8, "px", ("2:1", 1, 268), "the large slot of GUI 1178 (268 B): '2:1' (was 7:5); its record 0x7D3F4 stays"),
    (0x07D0B4, "px", ("XPN", 1, 280), "GUI 1176 large: 'XPN' (was 6:5), 280 B over its old data and record"),
    (0x041E44, "rec", (1, 0x07D0B4), "record of GUI 1176 large, in the space the small one freed"),
    (slot(1176, 0), "tab", 0x041E50, "image table: GUI 1176 small -> record 0x41E50"),
    (slot(1176, 1), "tab", 0x041E44, "image table: GUI 1176 large -> record 0x41E44"),
    (slot(1178, 0), "tab", 0x042030, "image table: GUI 1178 small -> record 0x42030"),
    (slot(1178, 1), "tab", 0x07D510, "image table: GUI 1178 large -> record 0x7D510 (the 272-B slot)"),
    (slot(1179, 1), "tab", 0x07D3F4, "image table: GUI 1179 large -> record 0x7D3F4 (the 268-B slot)"),
)
SHOWS = {1179: "2:1", 1178: "21:9", 1176: "XPN", 1244: "21:9", 1242: "XPN"}     # what each changed id shows (1242 / 1244: the small size only)


def stock_ok(s1):
    """the stock layout this plan relies on: the three icons and the two help pictures are where the offsets above say"""
    rec = lambda g, v: struct.unpack_from("<I", s1, slot(g, v))[0] - BASE1
    want = {(1176, 0): 0x041DDC, (1176, 1): 0x07D1C0, (1178, 0): 0x041FC0, (1178, 1): 0x07D3F4, (1179, 0): 0x0420AC, (1179, 1): 0x07D510,
            (1242, 0): 0x041E50, (1244, 0): 0x042030}
    assert {k: rec(*k) for k in want} == want, "the stock image table moved"
    for (g, v), r in want.items():
        w, h, q, typ = struct.unpack_from("<HHIB", s1, r)
        assert typ == 0 and (w, h) == ((29, 18) if g > 1200 else SIZE[v]), (g, v, w, h)
        assert encode(decode(s1[q - BASE1:r])[2]) == s1[q - BASE1:r], f"GUI {g}: the stock data is not what the codec writes"


def ops(s1):
    """the 14 block-1 ops over stock block 1 `s1`"""
    stock_ok(s1)
    out = []
    for off, kind, what, note in sorted(PLAN):
        if kind == "px":
            new = encode(parse(ART[what[:2]]), *what[2:])
        elif kind == "rec":
            new = struct.pack("<HHI4x", *SIZE[what[0]], BASE1 + what[1])
        else:
            new = struct.pack("<I", BASE1 + what)
        out.append({"block": 1, "offset": f"{off:#x}", "expect": s1[off:off + len(new)].hex(), "new": new.hex(), "note": note + " (#57)"})
    spans = [(int(o["offset"], 16), int(o["offset"], 16) + len(o["new"]) // 2) for o in out]
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "two icon ops overlap"
    check(s1, out)
    return out


def check(s1, out):
    """through the patched table: the five changed ids show the art, every other image decodes to the stock pixels"""
    n = bytearray(s1)
    for o in out:
        a = int(o["offset"], 16)
        n[a:a + len(o["new"]) // 2] = bytes.fromhex(o["new"])
    n = bytes(n)
    for g in range(FIRST, LAST + 1):
        for v in (0, 1):
            if g in SHOWS and (v == 0 or g < 1200):
                w, h, rows = image(n, g, v)
                assert (w, h) == SIZE[v] and rows == parse(ART[SHOWS[g], v]), (g, v)
            else:
                assert image(n, g, v) == image(s1, g, v), f"GUI {g} variant {v} changed"


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from oe import unpack
    s1 = unpack((Path(__file__).resolve().parents[2] / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes())[0][1].code
    o = ops(s1)
    print(f"icons: {len(o)} ops, {sum(len(x['new']) // 2 for x in o)} bytes; every other image of the table unchanged")
