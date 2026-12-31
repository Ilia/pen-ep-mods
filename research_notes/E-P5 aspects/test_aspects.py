"""Decode the generated choices independently of the menu builder."""
import json
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
from build_aspects import Edits, spec
from make import apply
from oe import unpack


class Aspects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        cls.build = spec(cls.stock)
        packed = (ROOT / "firmware" / cls.build["stock"]).read_bytes()
        changed, _ = apply(packed, cls.build["ops"])
        blocks, _ = unpack(changed)
        cls.main = blocks[0].code
        cls.resources = blocks[1].code

    def test_rebuild(self):
        self.assertEqual(self.build, json.loads((ROOT / "builds/e-p5-v27-aspects-scp.json").read_bytes()))
        with self.assertRaisesRegex(ValueError, "1.8 MAIN"):
            spec(self.stock[:-1] + bytes([self.stock[-1] ^ 1]))
        for address in (0x7E10101F, 0x7E101020 + len(self.stock) - 1):
            with self.assertRaisesRegex(ValueError, f"^outside MAIN: {address:#x}$"):
                Edits(self.stock).at(address, b"ab", "bad span")
        with self.assertRaisesRegex(ValueError, "outside MAIN"):
            Edits(self.stock).at(0x7E10101F, b"", "invalid starting address")

        edits = Edits(self.stock)
        for size in (48, 49):
            data = bytes(b ^ 1 for b in self.stock[:size])
            edits.at(0x7E101020, data, "first byte")
        self.assertEqual(edits.ops[0]["expect"], self.stock[:48].hex())
        self.assertIn("expect_sha256", edits.ops[1])

    def test_badges(self):
        directory = struct.unpack_from("<I", self.resources, 0x7F0)[0] - 0xBE101020
        self.assertEqual(directory, 0x7E129000 - 0x7E101020)
        self.assertEqual(self.main[directory:directory+0x3400], self.resources[0x28D9C4:0x290DC4])
        for state in (0, 1):
            pointer = 0x7EDB4914 - 0x7E101020 + state*4
            rows = struct.unpack_from("<I", self.main, pointer)[0] - 0x7E101020
            for i, value in enumerate((5, 6, 8, 7)):
                icon = 3328 + 2*i + state
                record = struct.unpack_from("<IH16xH", self.main, rows + 120 + i*24)
                self.assertEqual(record, (value, icon, 3))
                ptr = struct.unpack_from("<I", self.main, directory + icon*4)[0]
                desc = struct.unpack_from("<4H4I", self.main, ptr - 0xBE101020)
                self.assertEqual(desc[:5], (14, 64 if state else 50, 48 if state else 38, 8, 0))
                self.assertEqual(desc[6:], (ptr + 24, 0))
                self.assertLessEqual(ptr + 24 + desc[5], 0xBE130000)
        for pointer in (0x7ECEBCA4, 0x7ECF7078, 0x7ED1D024):
            position = pointer - 0x7E101020
            count, rows, colours = struct.unpack_from("<B2xII", self.main, position-3)
            self.assertEqual((count, colours-rows), (9, 144))
            self.assertEqual(self.main[colours-0x7E101020:colours-0x7E101020+18], bytes(18))
            icons = [struct.unpack_from("<I", self.main, rows - 0x7E101020 + i*16 + 12)[0] for i in range(9)]
            self.assertEqual(icons, [477, 478, 479, 2504, 476, 3328, 3330, 3332, 3334])

    def test_strip_and_sidebar(self):
        for start in (0x7EDABB40, 0x7EDB4914):
            for active in range(2):
                pointer = start + 4*active - 0x7E101020
                before, after = (struct.unpack_from("<I", data, pointer)[0] - 0x7E101020
                                 for data in (self.stock, self.main))
                self.assertEqual(self.main[after:after+120], self.stock[before:before+120])
                added = [struct.unpack_from("<IH16xH", self.main, after + i*24) for i in range(5, 9)]
                self.assertEqual(added, [(5, 3328+active, 3), (6, 3330+active, 3),
                                         (8, 3332+active, 3), (7, 3334+active, 3)])

    def test_panel_paths(self):
        def read(address, fmt):
            return struct.unpack_from("<" + fmt, self.main, address - 0x7E101020)

        grid, move, count = read(0x7EACE780, "IBB")
        self.assertEqual((move, count), (0x85, 9))
        count, direct = read(0x7EDB15FC, "II")
        self.assertEqual(count, 9)
        for pointer, table, stride, start, expected in [
                (0x7ED2F37C, grid, 8, 2, [2399, 2398, 2400, 2713, 2401, 3336, 3337, 3338, 3339]),
                (0x7ED60DA0, direct, 16, 1, [477, 476, 478, 2504, 479, 3328, 3330, 3332, 3334])]:
            count, icons, colours = read(pointer - 3, "B2xII")
            self.assertEqual((count, colours, read(colours, "9H")), (9, icons + 144, (0,) * 9))
            for i, code in enumerate((1, 3, 2, 4, 9, 5, 6, 8, 7)):
                key, index = read(table + i * stride, "II")
                self.assertEqual(key, code)
                self.assertEqual(read(icons + (index-start)*16, "4I"), (65535, 7, 7, expected[i]))
        for i in range(3336, 3340):
            address, = read(0x7E129000 + 4*i, "I")
            header = read(address - 0x40000000, "4H4I")
            self.assertEqual(header[:5], (14, 50, 38, 8, 0))
            self.assertEqual(header[6:], (address + 24, 0))
            self.assertLessEqual(address + 24 + header[5], 0xBE130000)

    def test_control_sizes(self):
        def pointer(address):
            return struct.unpack_from("<I", self.main, address - 0x7E101020)[0] - 0x7E101020

        ids = struct.unpack_from("<9H", self.main, pointer(0x7EB22DB5))
        self.assertEqual(ids, (1, 3, 2, 4, 9, 5, 6, 8, 7))
        for i in range(8):
            row = struct.unpack_from("<19H", self.main, pointer(0x7EB22DA6) + i*38)
            original = struct.unpack_from("<11H", self.stock, 0x7EDF71CA - 0x7E101020 + i*22)
            self.assertEqual(row[:6] + row[10:15], original)
            for axis, table in enumerate((0x7E552D88, 0x7E552EF0)):
                for j, value in enumerate(ids[5:], 6):
                    offset = table - 0x7E101020 + (value-1)*40 + row[0]*2
                    self.assertEqual(row[j + axis*9], struct.unpack_from("<H", self.main, offset)[0])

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
