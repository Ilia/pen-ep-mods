"""E-P1 2.6 aspect ratios, stage 5, Opus: ar5p = ar4a + the missed per-index LCD picture-rectangle table, LV index 8 kept (2026-12-07).

    python3 -I build_ar5_opus.py <out-dir> [ar4a-spec.json]      (default: builds/e-p1-v26-ar4a.json, 349 ops)

0x6F595288 is a stock table of 4 records {code, w, h, x, y} (u16; 320 x 240 LCD frame: 4:3 320x240, 3:2 320x212 y 14, 16:9 320x180
y 30, 6:6 240x240 x 40), read with the LV index (0x6F533D6C result, message +4) times 10 and no bound by 0x6F532B33 (`mov RECT,a3`
at 0x6F532B62) and 0x6F532BEB (`mov RECT,a2` at 0x6F532CB7).  Index 4-8 read the bytes behind it: index 7 (21:9) gets
{392, 800, 450, 640, 360}, index 8 (65:24) gets {0, 0, 0, 0, 0}, i.e. a 0 x 0 picture rectangle.  ar5p moves the table to
free space with 9 records: 0-7 the exact bytes each index reads today (4:3 ... 21:9 unchanged), 8 := record 7 (65:24 gets
21:9's rectangle, as ar5i does by index).  Both immediates point to the copy.  Nothing else changes.
"""
import hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4 as b4
import build_ar5 as b5
import make
from oe import unpack

RECT = 0x6F595288                  # stock table, 10 B records
READERS = (0x6F532B64, 0x6F532CB9)  # imm32 of the two `mov RECT,aN`
NEW = 0x6F33A230                   # aspect free space (stage 1 data ends 0x6F33A224), 0xFF in ar4a, no reference
N, SIZE = 9, 10


def table(img):
    rec = lambda i: img[RECT + SIZE * i - b4.BASE:RECT + SIZE * (i + 1) - b4.BASE]
    return b"".join(rec(i) for i in range(N - 1)) + rec(N - 2)


def ops(img):
    t = table(img)
    at = lambda a, n: img[a - b4.BASE:a - b4.BASE + n]
    assert at(NEW, len(t)) == b"\xff" * len(t)
    out = [b5.op(NEW, at(NEW, len(t)), t, f"LV picture rectangle table, 9 records (0-7 as read from {RECT:#x}, 8 := 7) (ar5p)")]
    for a in READERS:
        out.append(b5.op(a, at(a, 4), NEW.to_bytes(4, "little"), f"`mov {RECT:#x},aN` -> {NEW:#x} (ar5p)"))
    return out


def main(out, ar4a=b5.AR4A):
    spec = json.loads(Path(ar4a).read_text())
    stock = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    base_p, _ = make.apply(stock, spec["ops"])
    assert hashlib.sha256(base_p).hexdigest() == b5.STOCK_SHA, "not the ar4a build"
    img = unpack(base_p)[0][0].code
    sp, patched = b4.finish(spec, stock, spec["ops"] + ops(img), "e-p1-v26-ar5p")
    sp["description"] = ("E-P1 1.4, 2.6 aspect ratios stage 5 (Opus): ar4a + per-index LCD picture-rectangle table 0x6F595288 relocated "
                         "with a record for LV index 8 (65:24 = 21:9's). research_notes/E-P1 aspect ratios/")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "e-p1-ar5p-oplist.json").write_text(json.dumps(sp, indent=1))
    (out / "p0-ar5p.bin").write_bytes(unpack(patched)[0][0].code)
    digest = hashlib.sha256(patched).hexdigest()
    print(f"ar5p: ops {len(sp['ops'])}; apply+verify OK; sha256 {digest}")
    return digest


if __name__ == "__main__":
    main(*sys.argv[1:])
