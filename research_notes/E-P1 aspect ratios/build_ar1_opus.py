"""Opus corrections to the E-P1 2.6 aspect stage 1 op list (independent verification, 2026-12-07).

    python3 -I build_ar1_opus.py <ar1-oplist.json> <out-dir>

Takes the reviewed op list (v25 193 + 40) and appends 7 ops (every stock byte asserted):
  1. LV chain in 0x6F5322A7 (6th reader of the ratio table, missed): `cmp 8,a3; beq` -> height-cut (1 byte).
  2. LCD bar overlay elements 3206 (code 8) and 3207 (code 9): 7:5 / 3:4 bars -> 21:9 / 65:24 letterbox bars.
  3. Face-frame area table 0x6F5AD42C rows 8 and 9: 7:5 / 3:4 geometry -> 21:9 / 65:24 letterbox.
Writes <out-dir>/e-p1-ar1-opus-oplist.json; make.apply + make.verify.
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
H = lambda *v: b"".join(struct.pack("<H", x) for x in v)

FIXES = [
    # (address, expected stock bytes, new bytes, note)
    (0x6F5323A8, b"\x29", b"\x04", "LV 0x6F5322A7 chain: index 8 (code 9) beq width-cut 0x6F5323D0 -> height-cut 0x6F5323AB"),
    (0x6F410CCC + 10, H(6), H(51), "element 3206 (code 8 LCD bars) top bar h 6 -> 51 (21:9: y 0-51)"),
    (0x6F410CE4 + 6, H(234, 320, 6), H(189, 320, 51), "element 3206 bottom bar y 234 h 6 -> y 189 h 51"),
    (0x6F410D14 + 8, H(70, 240), H(320, 61), "element 3207 (code 9 LCD bars) left pillar 70x240 -> top bar 320x61 (65:24)"),
    (0x6F410D2C + 4, H(250, 0, 70, 240), H(0, 179, 320, 61), "element 3207 right pillar -> bottom bar y 179 320x61"),
    (0x6F5AD42C + 16 * 8, H(0, 5, 320, 229, 39, 5, 279, 234), H(0, 51, 320, 138, 39, 51, 279, 189),
     "face-frame area row code 8: 7:5 -> 21:9 (y 51-189)"),
    (0x6F5AD42C + 16 * 9, H(69, 0, 180, 240, 87, 0, 231, 239), H(0, 61, 320, 118, 39, 61, 279, 179),
     "face-frame area row code 9: 3:4 -> 65:24 (y 61-179)"),
]


def main(src: Path, out: Path) -> None:
    spec = json.loads(src.read_text())
    st = (ROOT / "firmware" / spec["stock"]).read_bytes()
    s0 = unpack(st)[0][0].code
    taken = []
    for o in spec["ops"]:
        off = int(o["offset"], 16)
        n = len(o["new"]) // 2 if "new" in o else sum(len(p["hex"]) // 2 if "hex" in p else p["length"] for p in o["parts"])
        taken.append((o["block"], off, off + n))
    new_ops = []
    for addr, exp, new, note in FIXES:
        off = addr - BASE
        assert s0[off:off + len(exp)] == exp and len(exp) == len(new), (hex(addr), s0[off:off + len(exp)].hex())
        assert not any(b == 0 and off < hi and lo < off + len(new) for b, lo, hi in taken), hex(addr)
        new_ops.append({"block": 0, "offset": f"{off:#x}", "expect": exp.hex(), "new": new.hex(), "note": note})
    full = spec["ops"] + new_ops
    patched, edits = make.apply(st, full)
    bad = make.verify(st, patched, edits)
    assert not bad, bad
    out.mkdir(parents=True, exist_ok=True)
    sp = dict(spec, name="e-p1-ar1-opus", ops=full)
    sp.pop("sha256", None)
    (out / "e-p1-ar1-opus-oplist.json").write_text(json.dumps(sp, indent=1))
    p0 = unpack(patched)[0][0].code
    (out / "p0-opus.bin").write_bytes(p0)
    print(f"ops {len(spec['ops'])} + {len(new_ops)} = {len(full)}; apply+verify OK; sha256 {hashlib.sha256(patched).hexdigest()}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
