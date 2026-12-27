"""Decode the generated choices independently of the menu builder."""
import json
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
from build_aspects import spec
from make import apply
from oe import unpack


class Aspects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        cls.build = spec(cls.stock)
        packed = (ROOT / "firmware" / cls.build["stock"]).read_bytes()
        changed, _ = apply(packed, cls.build["ops"])
        cls.main = unpack(changed)[0][0].code

    def test_rebuild(self):
        self.assertEqual(self.build, json.loads((ROOT / "builds/e-p5-v27-aspects.json").read_bytes()))
        with self.assertRaisesRegex(ValueError, "1.8 MAIN"):
            spec(self.stock[:-1] + bytes([self.stock[-1] ^ 1]))

    def test_dimensions(self):
        for code, size in enumerate([(4608, 3456), (4608, 3072), (4608, 2592), (3456, 3456),
                                     (4320, 3456), (4608, 2304), (4608, 1704), (4608, 1976), (2592, 3456)]):
            for source in (0x7E5531F4, 0x7E552D88):
                stride, delta = (2, 36) if source == 0x7E5531F4 else (40, 360)
                offset = source - 0x7E101020 + code * stride
                self.assertEqual(tuple(struct.unpack_from("<H", self.main, offset + i)[0]
                                       for i in (0, delta)), size)
        # Class 16 has two initial ID 1 rows. A one-row shift corrupts
        # native 5:4 and leaves ID 8 pointing at the old 7:5 size.
        for table, fmt in [(0x7E931DB8, "<IHH"), (0x7E98B9DC, "<III")]:
            at = table - 0x7E101020
            for i, height in enumerate((2016, 1488, 1728), 6):
                self.assertEqual(struct.unpack_from(fmt, self.main, at + i * struct.calcsize(fmt)),
                                 (i, 4032, height))

    def test_recording_geometry(self):
        for address, wide in [
            (0x7E5531AC, (82, 82, 82)), (0x7E5531BE, (42, 31, 36)),
            (0x7E5531D0, (640, 640, 640)), (0x7E5531E2, (320, 236, 274)),
            (0x7E5531F4, (4608, 4608, 4608)), (0x7E553218, (2304, 1704, 1976)),
        ]:
            offset = address - 0x7E101020
            before, after = (struct.unpack_from("<11H", data, offset - 2)
                             for data in (self.stock, self.main))
            self.assertEqual(after, before[:6] + wide + before[9:])

    def test_labels_and_sizes(self):
        expected = {
            0x7EDDB330: ["5:4", "2:1", "21:9", "65:24"],
            0x7EDDB334: ["4608x3456"] * 4,
            0x7EDDB338: ["4320x3456", "4608x2304", "4608x1976", "4608x1704"],
            0x7EDDB2EC: ["2400x1920", "2560x1280", "2560x1096", "2560x944"],
            0x7EDDB304: ["1200x960", "1280x640", "1280x552", "1280x472"],
        }
        for address, labels in expected.items():
            old, new = (struct.unpack_from("<I", data, address - 0x7E101020)[0] - 0x7E101020
                        for data in (self.stock, self.main))
            self.assertEqual(self.main[new:new+120], self.stock[old:old+120])
            for i, (value, text) in enumerate(zip((5, 6, 8, 7), labels)):
                record = struct.unpack_from("<IH16sH", self.main, new + 120 + i*24)
                self.assertEqual(record, (value, 0, text.encode().ljust(16, b"\0"), 5))


if __name__ == "__main__":
    unittest.main()
