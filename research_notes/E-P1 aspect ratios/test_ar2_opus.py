"""Decode-back check of the stage 2 Opus corrections: python3 -m pytest test_ar2_opus.py -q (needs ../ar2/e-p1-ar2-oplist.json)."""
import struct, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_ar2_opus as O

B = O.BASE


def test_element_4703(tmp_path):
    O.main(HERE.parent / "ar2" / "e-p1-ar2-oplist.json", tmp_path)
    p = (tmp_path / "p0-ar2-opus.bin").read_bytes()
    u16 = lambda a, n=1: struct.unpack_from(f"<{n}H", p, a - B)
    pairs = lambda rec: dict(zip(*[iter(u16(struct.unpack_from("<I", p, rec + 20 - B)[0], 2 * u16(rec + 14)[0]))] * 2))
    got = pairs(O.REC_4703)
    assert u16(O.REC_4703, 8) == (8, 194, 0, 0, 0, 396, 51, 7)
    assert sorted(got) == [1, 2, 3, 4, 5, 8, 9]
    assert got == pairs(0x6F40EC60) == pairs(0x6F4476C0)          # same icons as elements 3312 and 2756
    assert (got[8], got[9]) == (591, 590)                           # text GUIs 21:9 / 65:24
    assert len((tmp_path / "e-p1-ar2-opus-oplist.json").read_text()) > 0


def test_refuses_overlap(tmp_path):
    import json, pytest
    spec = json.loads((HERE.parent / "ar2" / "e-p1-ar2-oplist.json").read_text())
    spec["ops"].append({"block": 0, "offset": f"{O.REC_4703 + 14 - B:#x}", "expect": "0400", "new": "0500", "note": "clash"})
    (tmp_path / "s.json").write_text(json.dumps(spec))
    with pytest.raises(AssertionError):
        O.main(tmp_path / "s.json", tmp_path / "out")
