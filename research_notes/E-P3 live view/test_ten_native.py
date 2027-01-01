"""The custom font must preserve every pixel in each shots-left digit."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack_into, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_font as font
import ten_native as trial


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stock = (trial.ROOT / "firmware" / trial.BODIES["e-p3"][1]).read_bytes()
        main, resources = trial.unpack(stock)[0][:2]
        cls.main, cls.resources = main.code, resources.code

    def test_rebuild(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-ten-native.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-ten-position.json").read_bytes())["ops"]
        ops = spec["ops"]
        self.assertEqual([i for i, (a, b) in enumerate(zip(parent, ops)) if a != b], [517, 671])
        self.assertEqual(len(ops), len(parent) + 5)
        self.assertEqual(ops[-1]["expect"], "fca4e8cb3460")
        self.assertEqual(ops[-1]["new"], "dc93691e00cb")

    def test_full_length_runs(self):
        # The stock capitals use short runs. Exercise the sixth count
        # bit with a four-column cell, half clear and half solid.
        base = 0x7D3DE0
        resource = bytearray(base + 0x2900)
        pack_into("<HHI", resource, base + 0x28F4, 4, 32, 0xAFF21000)
        pack_into("<IBB", resource, base, 0x0900301F, 0x3F, 0xFF)
        self.assertEqual(font.font_cell(resource, " "), [[0] * 4] * 16 + [[3] * 4] * 16)

    def test_shapes(self):
        index, tables = font.glyphs(self.resources)
        self.assertEqual(len(index), 50 * 4)
        self.assertEqual(sha256(tables[font.CAPITALS]).hexdigest(),
                         "f028e9d9439f1d0b2e70d9a34059e9220ff22963ca71ec7cb92bae72f59121fe")
        widths = [unpack_from("<HH", index, i * 4)[1] for i in range(50)]
        self.assertLessEqual(8 * max(widths), 172)
        self.assertLessEqual(sum(widths[i] for i in (1, 0, 0, 10)), 72)
        data = tables[font.NUMBERS]
        for i, bitmap in enumerate([700, 701, 702, 703, 704, 705, 706, 707, 726, 728]):
            offset, w = unpack_from("<HH", index, 4 * i)
            self.assertEqual(w, 17)
            expected = font.bitmap(self.resources, bitmap)
            for x in range(w):
                col = unpack_from("<III", data, offset + x * 12)
                actual = [(13, 14, 15, 16, 17, 18, None, 0)[col[y // 10] >> (3 * (y % 10)) & 7]
                          for y in range(28)]
                self.assertEqual(actual, [row[x] for row in expected])

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "language block"):
            font.glyphs(b"")
        damaged = bytearray(self.resources)
        damaged[0x7D3DE0 + 0x7C] ^= 1
        with self.assertRaisesRegex(ValueError, "font cell"):
            font.font_cell(damaged, " ")
        with patch.object(font, "NUMBERS", 0x6EA74731), self.assertRaisesRegex(ValueError, "reset gaps"):
            font.glyphs(self.resources)
        with patch.object(trial, "PARENT", ""), self.assertRaisesRegex(ValueError, "unexpected source"):
            trial.combine(self.main, self.resources)
        with patch.object(trial, "COMMIT", trial.COMMIT + 1), self.assertRaisesRegex(ValueError, "unexpected Custom"):
            trial.combine(self.main, self.resources)
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()
        with patch.object(trial, "apply", return_value=(b"damaged", [])), \
                patch.object(trial, "verify", return_value=["bad pack"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad pack"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "unexpected native"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
