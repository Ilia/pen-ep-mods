"""E-P1 2.6 aspect ratios, stage 4, Opus-corrected (2026-12-07).  ar4 / ar4a plus the two LV-time code-9 readers ar4 missed.

    python3 -I build_ar4_opus.py <out-dir> [ar3-spec.json]       (default: builds/e-p1-v26-ar3.json, 345 ops)

ar4's premise is "every non-JPEG code-9 value := code 8's".  ar1-ar4 found the aspect readers by the prm getter (immediate 12417);
the GUI also reads the aspect through the setting getters (setting 396: 0x6F34CA1E / 0x6F394668 / 0x6F394D5C).  Two of those readers
key a value by code that no stage touched (stock 3:4 values for code 9, 7:5 / 4:3 for code 8):
 - 0x6F350E68: jump table 0x6F3E57E0 (codes 0-9) -> margins of the AF / face bounding-box clamp 0x6F350DF9 (called from the task
   0x6F1C5EB0 and the GUI 0x6F3D9AA3): code 8 -> y 7, code 9 -> x 70 (the 3:4 pillars).  Fix: entry 9 -> code 8's block.
 - 0x6F3D98DF: per-code records {code, x0, x1, y0, y1} (u8, AF target limits in a 256 grid) in the three tables 0x6F4BC144 / 176 / 1A8
   (picked by setting 245 / 100 via the RAM pointer table 0x6018DD08, ROM image 0x6F346628): code 9 = 3:4 limits.  Fix: := code 8's.
Both join the LV group (ar4a-opus, ar4-opus).  ar4b (REC group) is unchanged, so ar4b is not rebuilt here.  No JPEG-path byte changes.
"""
import hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_ar4 as b4
import make
from oe import unpack

AFBOX_JT = 0x6F3E57E0                          # 10 x u32, index = setting-396 value (0..9)
TARGETS = (0x6F4BC144, 0x6F4BC176, 0x6F4BC1A8)  # 9 records of 5 B, record k-1 = code k
REC = 5


def gui_ops(s0):
    """the four ops that give code 9 the code-8 values of the two setting-396 readers; `expect` = stock bytes"""
    def op(a, new, note):
        old = s0[a - b4.BASE:a - b4.BASE + len(new)]
        assert old != new, hex(a)
        return {"block": 0, "offset": b4.off(a), "expect": old.hex(), "new": new.hex(), "note": note}
    e8 = s0[AFBOX_JT + 32 - b4.BASE:AFBOX_JT + 36 - b4.BASE]
    ops = [op(AFBOX_JT + 36, e8, "AF/face box clamp margins (jump table 0x6F3E57E0) code 9 -> code 8's block (ar4-opus)")]
    for t in TARGETS:
        r8, r9 = (t + REC * (k - 1) - b4.BASE for k in (8, 9))
        assert s0[r8] == 8 and s0[r9] == 9, hex(t)
        ops.append(op(t + REC * 8 + 1, s0[r8 + 1:r8 + REC], f"AF target limits table {t:#x} code 9 := code 8 (ar4-opus)"))
    return ops


def build(spec, s0, part):
    ops = b4.build(spec, part)
    return ops + gui_ops(s0) if part in (b4.LV, "all") else ops


def main(out, ar3=b4.AR3):
    spec = json.loads(Path(ar3).read_text())
    assert len(spec["ops"]) == 345
    stock = (b4.ROOT / "firmware" / spec["stock"]).read_bytes()
    s0 = unpack(stock)[0][0].code
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for part, name in (("all", "ar4-opus"), (b4.LV, "ar4a-opus")):
        sp, patched = b4.finish(spec, stock, build(spec, s0, part), f"e-p1-{name}")
        (out / f"e-p1-{name}-oplist.json").write_text(json.dumps(sp, indent=1))
        (out / f"p0-{name}.bin").write_bytes(unpack(patched)[0][0].code)
        res[name] = hashlib.sha256(patched).hexdigest()
        print(f"{name}: ops {len(sp['ops'])}; apply+verify OK; sha256 {res[name]}")
    return res


if __name__ == "__main__":
    main(*sys.argv[1:])
