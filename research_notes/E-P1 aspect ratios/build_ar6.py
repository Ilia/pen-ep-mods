"""E-P1 2.6 aspect ratios, stage 6: ar6 = ar5p + 65:24 gets its OWN live-view look (2026-12-08).

    python3 -I build_ar6.py <out-dir> [ar5p-spec.json]      (default: builds/e-p1-v26-ar5p.json, 352 ops; writes ar6 and ar6b)

ar5i (code 9 -> LV index 7) works on the camera, so the freeze was the unbounded 4-record LCD rect table 0x6F595288.  ar5p keeps index 8
and gives it a record, but a copy of 21:9's.  ar6 turns every LV value of index 8 / code 9 into a real 65:24 (320 x 118 picture, y 61):

  ratio table entry 8 (0x6F595280)   (21,9) -> (65,24)   all six readers: window 29 of 60 cells (28 where `and -2` follows)
  AF area row 9 (0x6F5AD384)          y 51-189 -> y 61-179
  face-frame row 9 (0x6F5AD4BC)       y 51 / h 138 / 51-189 -> 61 / 118 / 61-179
  LCD bars 3207 (0x6F410D1C, D30)     top h 51 -> 61, bottom y 189 h 51 -> y 179 h 61
  rect record 8 (0x6F33A280)          (392,800,450,640,360) -> (9,320,118,0,61)

Records 0-7 of the rect table are the ar5p bytes.  ar6b also gives records 4 (5:4) and 7 (21:9) proper values (5,304,240,8,0) and
(8,320,138,0,51) instead of the bytes behind the stock table; it changes two ratios that work today, so it is a separate test.
No new free space is used: every edit is a `new` value of an existing ar5p op (same offset, same stock expectation).
"""
import hashlib, json, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4 as b4
import build_ar5_opus as o5
import make
from oe import unpack

AR5P = b4.ROOT / "builds" / "e-p1-v26-ar5p.json"
AR5P_SHA = "d5bc22c8588e356fdc1b958afb97977c136972256a67dbd218d2569f43395958"
RATIO = 0x6F59527E                      # ratio table entries 7 and 8, 2 B {num, den} each
REC = {4: (5, 304, 240, 8, 0), 7: (8, 320, 138, 0, 51)}   # ar6b: 5:4 and 21:9 records
OLD = {4: (960, 240, 640, 436, 640), 7: (392, 800, 450, 640, 360)}   # what indexes 4 and 7 read behind the stock table


def rec(i, v): return (o5.NEW + o5.SIZE * i, struct.pack("<5H", *v))


def ar6(spec):
    """the ar5p op list with 65:24's LV values"""
    ops = [dict(o) for o in spec["ops"]]
    e = b4.Edit(ops)
    r = e.get(RATIO)
    assert r == bytes([21, 9, 21, 9]), "not the ar5p ratio entries"
    e.put(RATIO, r[:2] + bytes([65, 24]), "LV ratio table idx 8 (65:24): (21,9) -> (65,24); idx 7 stays (21,9) (ar6)")
    assert e.get(b4.AF9) == e.get(b4.AF8) and e.get(b4.FACE9) == e.get(b4.FACE8)
    e.put(b4.AF9, struct.pack("<4H", 0, 320, 61, 179), "AF area row code 9: 65:24 = 320 x 118, y 61-179 (ar6)")
    e.put(b4.FACE9, struct.pack("<8H", 0, 61, 320, 118, 39, 61, 279, 179), "face-frame area row code 9: 65:24, y 61 h 118, 61-179 (ar6)")
    top, bot = e.get(b4.BARS9[0]), e.get(b4.BARS9[1])
    assert top == struct.pack("<2H", 320, 51) and bot == struct.pack("<4H", 0, 189, 320, 51)
    e.put(b4.BARS9[0], struct.pack("<2H", 320, 61), "element 3207 top bar h 51 -> 61 (65:24: y 0-61) (ar6)")
    e.put(b4.BARS9[1], struct.pack("<4H", 0, 179, 320, 61), "element 3207 bottom bar y 189 h 51 -> y 179 h 61 (ar6)")
    t = e.get(o5.NEW)
    assert t[80:] == t[70:80], "not the ar5p rect table (record 8 = 7)"
    e.put(o5.NEW, t[:80] + struct.pack("<5H", 9, 320, 118, 0, 61), "LV picture rectangle record 8 (65:24) = (9,320,118,0,61) (ar6)")
    return ops


def ar6b(ops):
    """ar6 + proper rect records for 5:4 (idx 4) and 21:9 (idx 7)"""
    e = b4.Edit(ops)
    t = bytearray(e.get(o5.NEW))
    for i, v in REC.items():
        a, b = rec(i, v)
        assert t[a - o5.NEW:a - o5.NEW + o5.SIZE] == struct.pack("<5H", *OLD[i]), i
        t[a - o5.NEW:a - o5.NEW + o5.SIZE] = b
    e.put(o5.NEW, bytes(t), "LV picture rectangle records 4 (5:4) and 7 (21:9) = proper 320x240-frame values (ar6b)")


def main(out, ar5p=AR5P):
    spec = json.loads(Path(ar5p).read_text())
    stock = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    base_p, _ = make.apply(stock, spec["ops"])
    assert hashlib.sha256(base_p).hexdigest() == AR5P_SHA, "not the ar5p build"
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    ops = ar6(spec)
    for name in ("ar6", "ar6b"):
        if name == "ar6b":
            ops = [dict(o) for o in ops]
            ar6b(ops)
        sp, patched = b4.finish(spec, stock, ops, f"e-p1-v26-{name}")
        sp["description"] = (f"E-P1 1.4, 2.6 aspect ratios stage 6 ({name}): ar5p + 65:24 with its own live-view look (320x118 window, bars 61/179, "
                             "LV ratio 65:24, AF/face rows, rect record 8)" + (" + proper LCD rect records for 5:4 and 21:9" if name == "ar6b" else "")
                             + ". research_notes/E-P1 aspect ratios/")
        (out / f"e-p1-{name}-oplist.json").write_text(json.dumps(sp, indent=1))
        (out / f"p0-{name}.bin").write_bytes(unpack(patched)[0][0].code)
        res[name] = hashlib.sha256(patched).hexdigest()
        print(f"{name}: ops {len(sp['ops'])}; apply+verify OK; sha256 {res[name]}")
    return res


if __name__ == "__main__":
    main(*sys.argv[1:])
