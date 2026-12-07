"""E-P1 2.6 aspect ratios, stage 2: JPEG crop + size tables + playback + EXIF frame for 21:9 (code 8) and 65:24 (code 9).

    python3 -I build_ar2.py <ar1-opus-oplist.json> <out-dir>

Input: the Opus-corrected stage 1 list (v25 + 47 ops = 240).  Output: <out-dir>/e-p1-ar2-oplist.json (+ p0-ar2.bin, the patched
block 0), proved with tools/make.py apply + verify; every stock byte asserted (`expect`), no earlier op touched twice, new code only
in 0x6F1B4B00-0x6F1B5F00 (0xFF in stock and v25, unreferenced).  No new data is needed (every table is edited in place), so
0x6F33A230-0x6F33B800 stays free.  Nothing in builds/, nothing flashed, no commit.

Codes (setting 396, prm 0x3081): 8 = 21:9 (stock 7:5), 9 = 65:24 (stock 3:4).  Both are height cuts (letterbox): the stock height
class is {2, 3, 8}, the width class {4, 5, 6, 7, 9}; code 9 moves to the height class.  Cut heights (4:3 sensor 4032 x 3024):
21:9 = h * 4/7 (= w * 3/7 on a scaled frame), 65:24 = h * 32/65 (= w * 24/65).
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make
from oe import unpack
import build_ar1 as A1

BASE = A1.BASE
CODE = (0x6F1B4B00, 0x6F1B5F00)          # new code (stubs); 0xFF in stock and v25, proved free
RATIO = {8: (21, 9), 9: (65, 24)}        # width : height
TXT = {8: A1.G_21_9, 9: A1.G_65_24}      # text GUIs 591 / 590 (stage 1)
N_PRIOR = 240                            # ops of the stage 1 list this stage builds on

# JPEG sizes: column of the 18-entry rows of the W/H tables 0x6F5ADCB0 / 0x6F5ADDF4 -> width (the 16:9 row's widths)
COLS = {0: 4032, 2: 160, 3: 1920, 4: 4032, 5: 640, 6: 1024, 7: 1280, 8: 1536, 11: 2560, 13: 3200, 17: 4032}
WH_W, WH_H = 0x6F5ADCB0, 0x6F5ADDF4
KEY_LISTS = 0x6F3EEB8C                                      # {key u32, list ptr} until key 128
LIST_KEYS = (0, 5, 6, 7, 8, 11, 13, 17)                     # list key == W/H column; key 4 = the 320 set, key 1 = 1920x1080 for every code
# RAM size sets (ROM images; RAM = ROM - 0x0F1B8920), 10 x {w,h} per set, entry = code (RAM tables are never written, the images occur once)
SET_BASES = {1920: [0x6F344930], 1280: [0x6F344958, 0x6F344A24], 640: [0x6F3449F8, 0x6F344A4C], 320: [0x6F344980, 0x6F344A74],
             160: [0x6F3449A8, 0x6F3449D0, 0x6F344A9C]}
SET_STOCK = {1920: {8: (1904, 1360), 9: (1104, 1472)}, 1280: {8: (1232, 880), 9: (720, 960)}, 640: {8: (672, 480), 9: (384, 512)},
             320: {8: (336, 240), 9: (192, 256)}, 160: {8: (160, 114), 9: (90, 120)}}


def u16(v): return struct.pack("<H", v)
def u32(v): return struct.pack("<I", v)
def H(*v): return b"".join(u16(x) for x in v)
def jmp32(at, to): return b"\xdc" + struct.pack("<i", to - at)           # jmp (d32,PC): target = address of the opcode + d32


def grid_h(w, ratio, grid=8):
    """Height for width w: nearest multiple of `grid` of w * den / num (every stock height is a multiple of 8, widths of 16).
    ratio = (num, den).  With (16, 9) it reproduces every stock 16:9 height (4032 -> 2272, 3200 -> 1800, ..., 640 -> 360)."""
    return round(w * ratio[1] / ratio[0] / grid) * grid


def size_for(w, code):
    return (w, 68 if code == 8 else 60) if w == 160 else (w, grid_h(w, RATIO[code]))     # 160 wide thumbnail: nearest multiple of 4


def fit16(ratio, box=(336, 256)):
    """The 320-wide set uses 16 x 16 multiples inside 336 x 256 with the ratio as exact as possible, widest first.  It reproduces
    every stock row of the set (4:3 320x240, 3:2 336x224, 16:9 256x144, 1:1 256x256, 5:4 320x256, 7:6 224x192, 6:5 288x240, 7:5 336x240, 3:4 192x256)."""
    r = ratio[0] / ratio[1]
    return min(((abs(w / h - r) / r, -w, w, h) for w in range(16, box[0] + 1, 16) for h in range(16, box[1] + 1, 16)))[2:]


class Patch:
    """The op list under construction: stock bytes asserted, no overlap with earlier ops, stubs packed into CODE."""

    def __init__(self, s0, prior_ops):
        self.s0, self.ops, self.stubs = s0, [], 0
        self.taken = [(int(o["offset"], 16), self._len(o)) for o in prior_ops if o["block"] == 0]

    @staticmethod
    def _len(o):
        return len(o["new"]) // 2 if "new" in o else sum(len(p["hex"]) // 2 if "hex" in p else p["length"] for p in o["parts"])

    def u16(self, addr, n=1): return struct.unpack_from(f"<{n}H", self.s0, addr - BASE)

    def at(self, addr, exp, new, note):
        """One op at a stock address; `exp` is what the stock bytes must be, `new` the replacement (same length)."""
        off = addr - BASE
        assert len(exp) == len(new) and exp != new, note
        assert self.s0[off:off + len(exp)] == exp, (hex(addr), self.s0[off:off + len(exp)].hex(), exp.hex())
        assert all(off + len(new) <= o or off >= o + n for o, n in self.taken), f"{note}: overlaps an earlier op"
        self.taken.append((off, len(new)))
        self.ops.append({"block": 0, "offset": f"{off:#x}", "expect": exp.hex(), "new": new.hex(), "note": note})

    def stub(self, fn, note):
        """New code in the code area; fn(addr) -> bytes (so the jumps can be relative).  Returns its address."""
        a = (CODE[0] + self.stubs + 3) & ~3
        d = fn(a)
        self.stubs = a - CODE[0] + len(d)
        assert CODE[0] + self.stubs <= CODE[1]
        self.at(a, b"\xff" * len(d), d, f"stub: {note}")
        return a

    def hook(self, addr, old, target, note):
        """Replace a stock block by `jmp target` + nops (the block is only entered from the compare chain's beq)."""
        self.at(addr, old, jmp32(addr, target) + b"\xcb" * (len(old) - 5), note)

    def tab(self, addr, width, vals, note):
        """vals {code: (stock, new)} in a table of u16 (width 2) or u8 (width 1) entries, index code - 1."""
        enc = u16 if width == 2 else (lambda v: bytes([v]))
        for code, (old, new) in vals.items():
            self.at(addr + width * (code - 1), enc(old), enc(new), f"{note} code {code}: {old} -> {new}")


def check_free(s0, v0):
    lo, hi = CODE
    assert all(x == 0xFF for x in s0[lo - BASE:hi - BASE]) and all(x == 0xFF for x in v0[lo - BASE:hi - BASE]), "code area not 0xFF"
    assert not A1.refs(v0, lo, hi), A1.refs(v0, lo, hi)[:3]
    assert hi < A1.RAM and not any(lo < n1 and n0 < hi for n0, n1 in A1.NEVER + A1.OTHERS + [(0x6F33A100, 0x6F33B800)])


def sizes(p):
    """1. JPEG output sizes: rows 8 and 9 of the W and H tables (18 u16 per row, row = code - 1)."""
    for code in RATIO:
        dims = {c: size_for(w, code) for c, w in COLS.items()}
        for tbl, idx, name in ((WH_W, 0, "W"), (WH_H, 1, "H")):
            a = tbl + 36 * (code - 1)
            row = list(p.u16(a, 18))
            assert all((row[c] != 0) == (c in COLS) for c in range(18)), (name, code, row)
            new = [dims[c][idx] if c in dims else v for c, v in enumerate(row)]
            p.at(a, H(*row), H(*new), f"{name} table row code {code}: {RATIO[code][0]}:{RATIO[code][1]} sizes (cols {sorted(dims)})")


def lists(p):
    """2. {code,w,h} lookup lists (size key -> code -> w,h; forward and reverse lookups 0x6F362D99 / 0x6F362DF1 / 0x6F362E5E)."""
    ent, a = {}, KEY_LISTS
    while True:
        k, lst = struct.unpack_from("<II", p.s0, a - BASE)
        if k == 128:
            break
        ent[k] = lst
        a += 8
    assert sorted(ent) == [0, 1] + list(range(4, 18)), sorted(ent)
    for code in RATIO:
        todo = {k: size_for(COLS[k], code) for k in LIST_KEYS}
        todo[4] = fit16(RATIO[code])                                  # key 4 = the 320 x 240 set
        for k, wh in sorted(todo.items()):
            a = ent[k]
            while p.u16(a)[0] != code:                         # records {code u16, 0, w u16, h u16}, terminator code 128
                assert p.u16(a)[0] != 128, (k, code)
                a += 8
            c_, z_, w_, h_ = p.u16(a, 4)
            assert z_ == 0
            p.at(a + 4, H(w_, h_), H(*wh), f"size list key {k} code {code}: {w_}x{h_} -> {wh[0]}x{wh[1]}")


def sets(p):
    """3. RAM size sets (ROM images): code row = base + 4 * code."""
    for code in RATIO:
        for w, bases in SET_BASES.items():
            new = fit16(RATIO[code]) if w == 320 else size_for(w, code)
            for b in bases:
                a = b + 4 * code
                assert p.u16(a, 2) == SET_STOCK[w][code], (hex(a), p.u16(a, 2))
                p.at(a, H(*SET_STOCK[w][code]), H(*new), f"size set {w} (ROM image {b:#x}) code {code}: {new[0]}x{new[1]}")


def tables(p):
    """4. other per-code tables (index code - 1)."""
    # 80 x 60 grid window (u16 x 9): A width 0x6F5AE06A, B height 0x6F5AE07C; screen px: C width 0x6F5AE08E, D height 0x6F5AE0A0
    p.tab(0x6F5AE06A, 2, {9: (48, 80)}, "grid width table A")
    p.tab(0x6F5AE07C, 2, {8: (57, 34), 9: (60, 29)}, "grid height table B")
    p.tab(0x6F5AE08E, 2, {9: (180, 320)}, "frame width table C (320 px)")
    p.tab(0x6F5AE0A0, 2, {8: (229, 137), 9: (240, 118)}, "frame height table D (320 px)")
    # full-frame W / H per code, = column 0 of the size rows: E 0x6F5AE0B2 (row 0), F 0x6F5AE0D6 (row 0)
    p.tab(0x6F5AE0B2, 2, {9: (2272, 4032)}, "full-frame width table E")
    p.tab(0x6F5AE0D6, 2, {8: (2880, 1728), 9: (3024, 1488)}, "full-frame height table F")
    # thumbnail (160 x 120) crop offsets G x 0x6F5AE14C, H y 0x6F5AE15E = (160 - w) / 2, (120 - h) / 2 of the 160-wide rows
    p.tab(0x6F5AE14C, 2, {9: (35, 0)}, "thumbnail crop x offset G")
    p.tab(0x6F5AE15E, 2, {8: (3, 26), 9: (0, 30)}, "thumbnail crop y offset H")
    # coarse 18 x 18 crop box: T1 width bytes 0x6F5AD8EC, T2 height bytes 0x6F5AD8F5, pairs {w,h} 0x6F5A3508 (extrapolated from the stock rows)
    p.tab(0x6F5AD8EC, 1, {9: (14, 18)}, "crop box T1 (width)")
    p.tab(0x6F5AD8F5, 1, {8: (18, 14), 9: (18, 13)}, "crop box T2 (height)")
    for code, (ow, oh, nw, nh) in {8: (18, 18, 18, 14), 9: (14, 18, 18, 13)}.items():
        p.at(0x6F5A3508 + 4 * (code - 1), H(ow, oh), H(nw, nh), f"crop box pair table code {code}: ({ow},{oh}) -> ({nw},{nh})")
    # area per code in % of 4:3 (shots-remaining estimate), 18 rows x 9 bytes at 0x6F5ADFC8: 7:5 -> 21:9 (x 0.6), 3:4 -> 65:24 (x 0.875)
    for r in range(18):
        a = 0x6F5ADFC8 + 9 * r
        o8, o9 = p.s0[a + 7 - BASE], p.s0[a + 8 - BASE]
        p.at(a + 7, bytes([o8, o9]), bytes([round(o8 * 0.6), round(o9 * 0.875)]),
             f"area % row {r}: code 8 {o8} -> {round(o8 * 0.6)}, code 9 {o9} -> {round(o9 * 0.875)}")


def crop(p):
    """5a-5d. still crop rectangle, the three scaled-frame crop jobs, the class list, the AspectFrame jump table."""
    # sensor crop 0x6F5567xx (still crop rectangle {w,h}); code 8: h*20/21 -> h*4/7;  code 9: width cut w*9/16 -> height cut h*32/65
    p.at(0x6F556819, b"\x85\x15\xf9\x00\x14", b"\x85\x07\xf9\x00\x04", "still crop code 8: h*20/21 -> h*4/7 (21:9)")
    s = p.stub(lambda a: b"\xf0\x62\x85\x41\xf9\x00\x20" + jmp32(a + 7, 0x6F55681E), "still crop code 9: h*32/65 (65:24), joins the code 8 tail 0x6F55681E")
    p.hook(0x6F5567F3, bytes.fromhex("5f10f063f90009"), s, "still crop code 9 block -> stub (was w*9/16)")
    # three scaled-frame crop jobs (chains at 0x6F56EC85, 0x6F56EFEF, 0x6F56F967): code 8 5*w/7 -> 3*w/7; code 9 -> height cut w*24/65
    for name, c8, c9_at, c9_old, tail, pre in (
        ("0x6F56EC85", 0x6F56ECC8, 0x6F56ECF4, "f8bc6081" "55f101", 0x6F56ECBB, b"\xf8\xbd\x5e\x80\x41\xf9\x01\x18"),
        ("0x6F56EFEF", 0x6F56F02B, 0x6F56F062, "f8bd6084" "54f104" "8504", 0x6F56F02F, b"\xf8\xbc\x5e\x85\x41\xf9\x00\x18"),
        ("0x6F56F967", 0x6F56F9A0, 0x6F56F9C9, "f064" "8454" "f104", 0x6F56F9A4, b"\xf0\x61\x85\x41\xf9\x00\x18"),
    ):
        p.at(c8, b"\x54", b"\xe0", f"crop chain {name} code 8: 5w/7 -> 3w/7 (asl2 d0 -> add d0,d0 in `mov d1,d0; x; add d1,d0`)")
        sa = p.stub(lambda a, pre=pre, tail=tail: pre + jmp32(a + len(pre), tail), f"crop chain {name} code 9: w*24/65 into the height tail {tail:#x}")
        p.hook(c9_at, bytes.fromhex(c9_old), sa, f"crop chain {name} code 9 block -> stub (was h*3/4 width cut)")
    # class list of a job builder: {4,5,6,7,9} width limited, {2,3,8} height limited; `cmp 9; beq width` -> beq height
    p.at(0x6F5767E6, b"\x0f", b"\x1c", "class list 0x6F5767E3: code 9 -> the height-limited branch 0x6F576801 (was width-limited 0x6F5767F4)")
    # AspectFrame / crop frame jump table 0x6F5ADB58 (index code - 1): code 9 width handler 0x6F572391 -> height handler 0x6F572368
    p.at(0x6F5ADB58 + 32, u32(0x6F572391), u32(0x6F572368), "AspectFrame jump table 0x6F572357: code 9 -> height-cut handler")


def playback(p):
    """5e-5f. playback caps (0x6F54F689 -> 0x6F54FE7B) and the RAW-frame icon list of op 161."""
    # code 8 2576x1840 -> 2560x1096, code 9 1440x1920 -> 2560x944
    p.at(0x6F54FF0D, b"\x10\x0a", b"\x00\x0a", "playback cap code 8 compare 2576 -> 2560")
    p.at(0x6F54FF12, b"\x10\x0a", b"\x00\x0a", "playback cap code 8 width 2576 -> 2560")
    p.at(0x6F54FF17, b"\x30\x07", b"\x48\x04", "playback cap code 8 height 1840 -> 1096")
    s = p.stub(lambda a: b"\x86\x1e\xfa\xca\x00\x0a\xc1\x07" + jmp32(a + 8, 0x6F54FF33) + b"\x2c\x00\x0a\xf0\x70\x2c\xb0\x03" + jmp32(a + 21, 0x6F54FF2F),
               "playback cap code 9: w > 2560 -> 2560 x 944, else the rounding tail 0x6F54FF33")
    p.hook(0x6F54FF1F, bytes.fromhex("841cfac8a005c30e2ca005"), s, "playback cap code 9 block -> stub (was w > 1440 -> 1440 x 1920)")
    # op 161 (playback aspect icon, list 0x6F4054A4, 9 element ids): code 8 icon 1178 (7:5) -> text 21:9, code 9 icon 1174 (3:4) -> text 65:24
    p.at(0x6F4054A4 + 10, u16(1178), u16(TXT[8]), "op 161 aspect icon list: code 8 icon 1178 (7:5) -> text 21:9")
    p.at(0x6F4054A4 + 2, u16(1174), u16(TXT[9]), "op 161 aspect icon list: code 9 icon 1174 (3:4) -> text 65:24")


def main(src: Path, out: Path) -> None:
    spec = json.loads(src.read_text())
    assert len(spec["ops"]) == N_PRIOR
    st = (ROOT / "firmware" / spec["stock"]).read_bytes()
    s0 = unpack(st)[0][0].code
    check_free(s0, unpack(make.apply(st, spec["ops"])[0])[0][0].code)
    p = Patch(s0, spec["ops"])
    for step in (sizes, lists, sets, tables, crop, playback):
        step(p)
    full = spec["ops"] + p.ops
    patched, edits = make.apply(st, full)
    bad = make.verify(st, patched, edits)
    assert not bad, bad
    out.mkdir(parents=True, exist_ok=True)
    sp = dict(spec, name="e-p1-ar2", ops=full)
    sp.pop("sha256", None)
    (out / "e-p1-ar2-oplist.json").write_text(json.dumps(sp, indent=1))
    (out / "p0-ar2.bin").write_bytes(unpack(patched)[0][0].code)
    print(f"ops {len(spec['ops'])} + {len(p.ops)} = {len(full)}; apply+verify OK; sha256 {hashlib.sha256(patched).hexdigest()}; "
          f"stubs {p.stubs} B at {CODE[0]:#x}..{CODE[0] + p.stubs:#x}")


def cli(argv):
    main(Path(argv[1]), Path(argv[2]))


if __name__ == "__main__":
    cli(sys.argv)
