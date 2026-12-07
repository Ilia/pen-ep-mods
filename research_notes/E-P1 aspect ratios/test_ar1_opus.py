"""Decode-back check of the Opus corrections: python3 -m pytest test_ar1_opus.py -q (needs ../ar/e-p1-ar1-oplist.json)."""
import struct, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_ar1_opus as O

B = O.BASE


def test_corrections(tmp_path):
    O.main(HERE.parent / "ar" / "e-p1-ar1-oplist.json", tmp_path)
    p = (tmp_path / "p0-opus.bin").read_bytes()
    u16 = lambda a, n=1: struct.unpack_from(f"<{n}H", p, a - B)
    # every class chain sends index 7 and 8 to the same branch as 1 and 2 (height-cut)
    assert p[0x6F5323A7 - B] == 0xC8 and 0x6F5323A9 + p[0x6F5323A8 - B] - 2 == 0x6F5323AB
    for code, (num, den) in ((8, (21, 9)), (9, (65, 24))):
        x0, x1, y0, y1 = u16(0x6F5AD33C + 8 * code, 4)              # AF area row (stage 1)
        assert abs(320 / (y1 - y0) - num / den) < 0.03
        el = struct.unpack_from("<I", p, struct.unpack_from("<I", p, 0x6F3ECA80 - B)[0] - B + 4 * (3198 + code))[0]
        bars = [u16(el + 24 * r, 6) for r in range(2)]
        assert bars == [(7, 0, 0, 0, 320, y0), (7, 0, 0, y1, 320, 240 - y1)]   # bars end where the AF area starts
        assert u16(0x6F5AD42C + 16 * code, 8) == (0, y0, 320, y1 - y0, 39, y0, 279, y1)
