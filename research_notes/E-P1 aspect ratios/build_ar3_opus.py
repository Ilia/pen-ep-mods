"""E-P1 2.6 aspect ratios, stage 3, Opus-corrected (2026-12-07).  Independent rebuild of build_ar3.py with two changes.

    python3 -I build_ar3_opus.py <out-dir> [ar2-spec.json]     (default: builds/e-p1-v26-ar2.json, 340 ops)

Live-view only.  The ratio table 0x6F595270 is read by six LV functions and nothing else, so the still/JPEG/EXIF path stays ar2.
 - 65:24 live view uses the 21:9 window: ratio entries index 7, 8 = (21,9) (21,9).  Bars 3207 (ar2) still frame 65:24 on the LCD.
 - 5:4 live view: ratio entry index 4 (5,4) -> (19,15) = 0.95, width 76 of 80 cells, 608/640, 912/960, 1824/1920 (16-aligned);
   pillars 3203 8 px, AF row 5 x 8-312, face row 5 x 7 w 304 (the pattern of the stock rows 4/6/7; stock row 5 had w 320).
Changes against build_ar3.py: table B code 9 stays 29 (ar2; B is read only by the still jobs, stock rule B = floor(60*h/3024),
34 would ask for more grid rows than a 1488-row picture has); face row 5 also gets w 304.
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
AR2 = ROOT / "builds" / "e-p1-v26-ar2.json"
RATIO = 0x6F595270            # 10 x {num, den} bytes, index = code - 1
EL_3203 = 0x6F410BF4          # two op-7 rows of 24 B: {7, 0, x, y, w, h, ...}
AF_ROW5 = 0x6F5AD33C + 8 * 5  # {x0, x1, y0, y1}
FACE_ROW5 = 0x6F5AD42C + 16 * 5   # {x, y, w, h, xmin, ymin, xmax, ymax}
PIL = 8                       # (320 - 76 * 4) / 2


def h(*v): return struct.pack(f"<{len(v)}H", *v)


def ops_for(spec, s0):
    ops = [dict(o) for o in spec["ops"]]
    k = [i for i, o in enumerate(ops) if o["block"] == 0 and int(o["offset"], 16) == RATIO + 14 - BASE]
    assert len(k) == 1 and ops[k[0]]["new"] == "15094118", ops[k[0]]   # ar2: (21,9) (65,24)
    ops[k[0]] = dict(ops[k[0]], new="15091509", note="LV ratio table idx 7, 8: (21,9) (21,9); 65:24 live view = the 21:9 window, bars 3207 crop it (ar3)")
    new = [(RATIO + 8, bytes([19, 15]), "LV ratio table idx 4: 5:4 -> 19:15 (76 of 80 cells, 16-aligned widths) (ar3)"),
           (EL_3203 + 8, h(PIL), "element 3203 left pillar w 10 -> 8 (ar3)"),
           (EL_3203 + 28, h(320 - PIL, 0, PIL), "element 3203 right pillar x 310 w 10 -> x 312 w 8 (ar3)"),
           (AF_ROW5, h(PIL, 320 - PIL), "AF area row code 5: x 10-310 -> 8-312 (ar3)"),
           (FACE_ROW5, h(PIL - 1, 0, 320 - 2 * PIL), "face area row code 5: x 9 w 320 -> x 7 w 304 (ar3)")]
    for a, b, note in new:
        ops.append({"block": 0, "offset": f"{a - BASE:#x}", "expect": s0[a - BASE:a - BASE + len(b)].hex(), "new": b.hex(), "note": note})
    return ops


def main(out, ar2=AR2):
    spec = json.loads(Path(ar2).read_text())
    assert len(spec["ops"]) == 340
    st = (ROOT / "firmware" / spec["stock"]).read_bytes()
    ops = ops_for(spec, unpack(st)[0][0].code)
    patched, edits = make.apply(st, ops)
    bad = make.verify(st, patched, edits)
    assert not bad, bad
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sp = {k: v for k, v in spec.items() if k != "sha256"}
    sp.update(name="e-p1-ar3-opus", ops=ops)
    (out / "e-p1-ar3-opus-oplist.json").write_text(json.dumps(sp, indent=1))
    (out / "p0-ar3-opus.bin").write_bytes(unpack(patched)[0][0].code)
    digest = hashlib.sha256(patched).hexdigest()
    print(f"ops {len(ops)} (340 ar2, 1 changed, + {len(ops) - 340}); apply+verify OK; sha256 {digest}")
    return digest


if __name__ == "__main__":
    main(*sys.argv[1:])
