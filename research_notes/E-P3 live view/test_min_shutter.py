"""Compare all E085 menu records before and after moving SLOW LIMIT."""
import json
from pathlib import Path
from struct import unpack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import min_shutter as shutter
from custom_rows import relocate


class MinShutter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = shutter.ROOT / "build/OLY_E_085_1600_0000_0000"
        cls.main = (folder / "b0.bin").read_bytes()
        cls.resources = bytearray((folder / "b1.bin").read_bytes())

    def test_move(self):
        edits = shutter.probe(self.main, self.resources)
        self.assertEqual(len(edits), 5)
        data = {(e["block"], e["offset"]): (bytes.fromhex(e["old"]), bytes.fromhex(e["new"])) for e in edits}
        sizes, new_sizes = data[0, 0x4F84E8]
        self.assertEqual(unpack("<10H", sizes), (14, 6, 2, 19, 9, 3, 10, 7, 3, 6))
        self.assertEqual(unpack("<10H", new_sizes), (14, 6, 2, 19, 10, 2, 10, 7, 3, 6))
        items, moved = data[0, 0x473CE0]
        children, nodes = data[0, 0x4742E0]
        indices = list(range(80))
        indices.insert(48, indices.pop(51))
        self.assertEqual(len(moved), 80 * 16)
        self.assertEqual(len(nodes), 80 * 8)
        for i, old in enumerate(indices):
            row = list(unpack_from("<HHI4H", items, 16 * old))
            if 48 <= i <= 52:
                row[0], row[3] = (4, i - 41) if i < 51 else (5, i - 51)
            self.assertEqual(unpack_from("<HHI4H", moved, 16 * i), tuple(row))
            self.assertEqual(nodes[8*i:8*i+8], children[8*old:8*old+8])
        self.assertEqual(unpack_from("<HHI4H", moved, 16 * 48), (4, 136, 269, 7, 458, 146, 0))
        self.assertEqual(unpack_from("<II", nodes, 8 * 48), (146, 269))
        # The next UTF-16 resource starts immediately after each terminator.
        # Use the stock boundaries, not the length reported by the edit.
        for at, size, label in [
            (0x58FE28, 36, "MIN SHUTTER"),
            (0x592F2E, 136, "P/A Auto ISO and flash.\r\nFocal length and X-Sync\r\nlimit Auto ISO."),
        ]:
            old, new = data[1, at]
            self.assertEqual(old, self.resources[at:at+size])
            self.assertEqual(new, (label + "\0").encode("utf-16le").ljust(size, b"\0"))

    def test_reject_damage(self):
        for at in [0x59CF74, 0x59D47F, 0x58FE28, 0x58FE4B, 0x592F2E, 0x592FB5]:
            self.resources[at] ^= 1
            try:
                with self.assertRaisesRegex(ValueError, "SLOW LIMIT"):
                    list(shutter.english(self.resources))
            finally:
                self.resources[at] ^= 1
        with self.assertRaisesRegex(ValueError, "moved"):
            relocate(self.main, {45: [None]}, min_shutter=True)
        base = json.loads((shutter.ROOT / "builds/e-p3-v27-menu.json").read_bytes())["ops"]
        with self.assertRaisesRegex(ValueError, "six-row"):
            shutter.move(self.main, self.resources, base[:-1])
        with self.assertRaisesRegex(ValueError, "overlap"):
            shutter.move(self.main, self.resources, [dict(block=1, offset="0x58fe28", new="00")] + base)


if __name__ == "__main__":
    unittest.main()
