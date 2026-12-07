"""Opus corrections to the E-P1 2.6 aspect stage 2 op list (independent verification, 2026-12-07).

    python3 -I build_ar2_opus.py <ar2-oplist.json> <out-dir>

Takes the stage 2 list (338 ops) and appends 2 ops (stock bytes asserted, no overlap with earlier ops):
  element 4703 (aspect icon in the right-hand icon column 4695, x 292 y 154; op 51 on setting 396) still has the stock
  4-entry list {1,3,2,4} at 0x6F45A13C, so 5:4 / 21:9 / 65:24 draw nothing there. Point it at the 7-entry list stage 1
  built for elements 2756 / 3312 (0x6F33A148) and set its count 4 -> 7, as stage 1 did for those two.
Writes <out-dir>/e-p1-ar2-opus-oplist.json and p0-ar2-opus.bin; make.apply + make.verify.
"""
import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE = 0x6F191420
REC_4703 = 0x6F45A14C                      # element 4703 row: {8,194,0,0,0,396,51,n,511,767,list lo,list hi}
LIST7 = 0x6F33A148                         # stage 1 list {1,1389 3,1172 2,1173 4,1177 5,1175 8,591 9,590}
H = lambda *v: b"".join(struct.pack("<H", x) for x in v)

FIXES = [
    (REC_4703 + 14, H(4), H(7), "element 4703 icon count 4 -> 7 (codes 5, 8, 9 added)"),
    (REC_4703 + 20, struct.pack("<I", 0x6F45A13C), struct.pack("<I", LIST7), "element 4703 icon list -> stage 1 7-entry list 0x6F33A148"),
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
    sp = dict(spec, name="e-p1-ar2-opus", ops=full)
    sp.pop("sha256", None)
    (out / "e-p1-ar2-opus-oplist.json").write_text(json.dumps(sp, indent=1))
    (out / "p0-ar2-opus.bin").write_bytes(unpack(patched)[0][0].code)
    print(f"ops {len(spec['ops'])} + {len(new_ops)} = {len(full)}; apply+verify OK; sha256 {hashlib.sha256(patched).hexdigest()}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
