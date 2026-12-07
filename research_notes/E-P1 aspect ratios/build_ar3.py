"""E-P1 2.6 aspect ratios, stage 3 (camera fixes after the ar2 test, 2026-12-07).

    python3 -I build_ar3.py <out-dir> [ar2-spec.json]       (default: builds/e-p1-v26-ar2.json, 340 ops)

ar2 on the camera: 21:9 fine; 65:24 live view looked like 21:9 and rec-view never ended; 5:4 live view showed dotted diagonal lines.
Fixes (all live-view side; the still/JPEG pipeline, EXIF and menus stay exactly as ar2):
 1. 65:24 live view uses the 21:9 window (known good on the camera): LV ratio table index 8 (65,24) -> (21,9).  The 65:24 framing is
    still shown, by the op-193 bars 3207 (y 0-61 / 179-240, ar2) over the 138 px window; JPEG crop stays 4032x1488.
    Grid height table B (job height on the 80x60 grid = the LV window height for every stock row) code 9: 29 -> 34 to match.
 2. 5:4 live view window 76 of 80 cells (608 of 640 px, 1824 of 1920) instead of 75 (odd; chains that even-ify gave 74): table entry
    index 4 (5,4) -> (19,15) (3*19/(4*15) = 0.95 exactly in every chain).  Overlay pillars 3203 10 px -> 8 px (x 0 / 312), AF row 5
    x 10-310 -> 8-312, face row 5 x 9 -> 7.
Ops: two ar2 ops get a new value (same offset, same stock expect), 5 are added: 340 + 5 = 345.
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
AR2 = ROOT / "builds" / "e-p1-v26-ar2.json"
RATIO = 0x6F595270            # 10 x {num, den} bytes, index = code - 1 (LV only)
OVERLAY_3203 = 0x6F410BF4     # element 3203 (code 5 bars): two op-7 rows {7,0,x,y,w,h,...}, 24 B each
AF_ROWS, FACE_ROWS = 0x6F5AD33C, 0x6F5AD42C      # 8 B {x0,x1,y0,y1} / 16 B {x,y,w,h,xmin,ymin,xmax,ymax}, row = code
B_TABLE = 0x6F5AE07C          # grid height B, u16 per code
CELLS = 76                    # 5:4 window width in the 80-cell grid
PILLAR = (80 - CELLS) * 4 // 2  # 8 px each side of the 320 px overlay


def h(*v, fmt="<%dH"): return struct.pack(fmt % len(v), *v)


def main(out, ar2=AR2):
    spec = json.loads(Path(ar2).read_text())
    assert len(spec["ops"]) == 340
    st = (ROOT / "firmware" / spec["stock"]).read_bytes()
    s0 = unpack(st)[0][0].code
    ops = [dict(o) for o in spec["ops"]]

    def stock(addr, n): return s0[addr - BASE:addr - BASE + n]

    def new_op(addr, new, note):
        exp = stock(addr, len(new))
        return {"block": 0, "offset": f"{addr - BASE:#x}", "expect": exp.hex(), "new": new.hex(), "note": note}

    def replace(addr, new, note):
        k = [i for i, o in enumerate(ops) if int(o["offset"], 16) == addr - BASE]
        assert len(k) == 1 and len(ops[k[0]]["new"]) == 2 * len(new), hex(addr)
        ops[k[0]] = dict(ops[k[0]], new=new.hex(), note=note)

    assert (CELLS * 4) % 16 == 0 and 3 * 19 * 80 == 4 * 15 * CELLS and PILLAR == 8
    # 1. 65:24 LV window = the 21:9 window; B[9] follows
    replace(RATIO + 14, bytes([21, 9, 21, 9]), "LV ratio table: code 8 7:5 -> 21:9, code 9 3:4 -> 21:9 window (ar3: the 65:24 look comes from the bars 3207)")
    replace(B_TABLE + 16, h(34), "grid height table B code 9: 60 -> 34 (= LV window height, as code 8)")
    # 2. 5:4
    add = [
        new_op(RATIO + 8, bytes([19, 15]), "LV ratio table: code 5 5:4 -> 19:15 (width 3*19/(4*15) = 76 of 80 cells, even and 16 px aligned)"),
        new_op(OVERLAY_3203 + 8, h(PILLAR), "element 3203 (code 5 bars) left pillar w 10 -> 8"),
        new_op(OVERLAY_3203 + 24 + 4, h(320 - PILLAR, 0, PILLAR), "element 3203 right pillar x 310 w 10 -> x 312 w 8"),
        new_op(AF_ROWS + 8 * 5, h(PILLAR, 320 - PILLAR), "AF area row code 5: x 10-310 -> 8-312"),
        new_op(FACE_ROWS + 16 * 5, h(PILLAR - 1), "face-frame area row code 5: x 9 -> 7"),
    ]
    ops += add
    patched, edits = make.apply(st, ops)
    bad = make.verify(st, patched, edits)
    assert not bad, bad
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sp = dict(spec, name="e-p1-ar3", ops=ops)
    sp.pop("sha256", None)
    (out / "e-p1-ar3-oplist.json").write_text(json.dumps(sp, indent=1))
    (out / "p0-ar3.bin").write_bytes(unpack(patched)[0][0].code)
    print(f"ops {len(spec['ops'])} (2 changed) + {len(add)} = {len(ops)}; apply+verify OK; sha256 {hashlib.sha256(patched).hexdigest()}")


if __name__ == "__main__":
    main(*sys.argv[1:])
