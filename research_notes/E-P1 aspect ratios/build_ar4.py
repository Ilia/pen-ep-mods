"""E-P1 2.6 aspect ratios, stage 4 (camera fix after the ar3 test, 2026-12-07).

    python3 -I build_ar4.py <out-dir> [ar3-spec.json]       (default: builds/e-p1-v26-ar3.json, 345 ops)

ar3 on the camera: 5:4 fine, 21:9 fine, 65:24 (code 9): live view frozen on one 21:9-shaped frame, shots still work, JPEGs correct.
The LV window of code 9 is bit-identical to code 8 since ar3, so the cause is a code-9-keyed value read somewhere else.
Cause not provable without the camera, so ar4 makes every NON-JPEG code-9 value equal to code 8's (same op count: 345, values only):

 LV group (read while live view runs):   AF area row 9, face-frame row 9, LCD bars 3207 (= the 3206 bars).
 REC group (rec-view / playback / jobs): crop-box T2 and pair table, the ten size-set ROM images (1920/1280/640/320/160),
                                         the playback cap stub (944 -> 1096), area % (shots-remaining estimate).
 Kept exactly as ar3 (the proven JPEG path): W/H rows, {code,w,h} lists, still crop + chain stubs, class list, AspectFrame jump
 table, tables A..H (B, D, E, F, G, H), op 161 icon list, menus, LV ratio table.

Bisect: `part` = "lv" (ar4a), "rec" (ar4b) or "all" (ar4).  Writes e-p1-ar4-oplist.json, -ar4a-, -ar4b- and p0-ar4.bin.
"""
import hashlib, json, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
AR3 = ROOT / "builds" / "e-p1-v26-ar3.json"
AF9, AF8 = 0x6F5AD384, 0x6F5AD37C            # AF area rows, 8 B {x0,x1,y0,y1}
FACE9, FACE8 = 0x6F5AD4BC, 0x6F5AD4AC        # face rows, 16 B
BARS9 = (0x6F410D1C, 0x6F410D30)             # element 3207: top bar h (4 B at +12 of row 1), bottom bar y/h (8 B)
T2_9, PAIR9 = 0x6F5AD8FD, 0x6F5A3528
CAP_STUB = 0x6F1B4B38
AREA = [0x6F5ADFCF + 9 * i for i in range(18)]   # 2 B {code 8, code 9} in each of the 18 area % rows
SETS9 = [0x6F344954, 0x6F34497C, 0x6F344A48, 0x6F344A1C, 0x6F344A70, 0x6F3449A4, 0x6F344A98, 0x6F3449CC, 0x6F3449F4, 0x6F344AC0]
LV, REC = "lv", "rec"


def off(a): return f"{a - BASE:#x}"


class Edit:
    """replace the `new` bytes of the one ar3 op that starts at `addr` (same offset, same stock expectation)"""
    def __init__(self, ops):
        self.ops = ops

    def find(self, addr):
        k = [i for i, o in enumerate(self.ops) if o["block"] == 0 and o["offset"] == off(addr) and "new" in o]
        assert len(k) == 1, hex(addr)
        return k[0]

    def get(self, addr): return bytes.fromhex(self.ops[self.find(addr)]["new"])

    def put(self, addr, new, note):
        i = self.find(addr)
        assert len(bytes.fromhex(self.ops[i]["new"])) == len(new), hex(addr)
        self.ops[i] = dict(self.ops[i], new=new.hex(), note=note)


def lv_group(e):
    e.put(AF9, e.get(AF8), "AF area row code 9: = row code 8 (21:9 window, ar4)")
    e.put(FACE9, e.get(FACE8), "face-frame area row code 9: = row code 8 (ar4)")
    top, bot = e.get(BARS9[0]), e.get(BARS9[1])      # ar3: 40 01 3d 00 / 00 00 b3 00 40 01 3d 00 (61 / y 179 h 61)
    assert top[2:] == bytes([61, 0]) and bot[2:4] == bytes([179, 0]) and bot[6:] == bytes([61, 0])
    e.put(BARS9[0], top[:2] + bytes([51, 0]), "element 3207 top bar h 61 -> 51 (= element 3206, ar4)")
    e.put(BARS9[1], bot[:2] + bytes([189, 0]) + bot[4:6] + bytes([51, 0]), "element 3207 bottom bar y 179 h 61 -> y 189 h 51 (= 3206, ar4)")


def rec_group(e):
    e.put(T2_9, e.get(T2_9 - 1), "crop box T2 code 9: = code 8 (14, ar4)")
    e.put(PAIR9, e.get(PAIR9 - 4), "crop box pair table code 9: = code 8 (18,14) (ar4)")
    for a in SETS9:
        e.put(a, e.get(a - 4), f"size set image {a:#x} code 9: = code 8 (ar4)")
    for a in AREA:
        v = e.get(a)
        e.put(a, bytes([v[0], v[0]]), "area % code 9: = code 8 (ar4)")
    stub = e.get(CAP_STUB)
    old = bytes([0x2C, 0xB0, 0x03])                  # mov 944,d0
    assert stub.count(old) == 1
    e.put(CAP_STUB, stub.replace(old, bytes([0x2C, 0x48, 0x04])), "playback cap stub code 9: height 944 -> 1096 (= code 8, ar4)")


def build(spec, part):
    ops = [dict(o) for o in spec["ops"]]
    e = Edit(ops)
    if part in (LV, "all"): lv_group(e)
    if part in (REC, "all"): rec_group(e)
    return ops


def finish(spec, stock, ops, name):
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    sp = {k: v for k, v in spec.items() if k != "sha256"}
    sp.update(name=name, ops=ops)
    return sp, patched


def main(out, ar3=AR3):
    spec = json.loads(Path(ar3).read_text())
    assert len(spec["ops"]) == 345
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for part, name in (("all", "ar4"), (LV, "ar4a"), (REC, "ar4b")):
        sp, patched = finish(spec, stock, build(spec, part), f"e-p1-{name}")
        (out / f"e-p1-{name}-oplist.json").write_text(json.dumps(sp, indent=1))
        digest = hashlib.sha256(patched).hexdigest()
        if part == "all":
            (out / "p0-ar4.bin").write_bytes(unpack(patched)[0][0].code)
        print(f"{name}: ops {len(sp['ops'])}; apply+verify OK; sha256 {digest}")


if __name__ == "__main__":
    main(*sys.argv[1:])
