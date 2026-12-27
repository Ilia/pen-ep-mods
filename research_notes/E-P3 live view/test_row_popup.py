"""Check the ABI between the relocated E085 rows, native popup and text getter."""
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import row_popup as popup


class Popup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = bytearray((popup.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        cls.code = popup.link_popup()
        cls.text = popup.link_text()
        cls.edits = popup.probe(cls.main)
        cls.data = {o["at"]: bytes.fromhex(o["new"]) for o in cls.edits}

    def test_sites(self):
        self.assertEqual(len(self.edits), 58)
        self.assertEqual(len(self.data), 58)
        for edit in self.edits:
            offset = edit["at"] - 0x6E601420
            self.assertEqual(self.main[offset:offset + len(self.data[edit["at"]])].hex(), edit["old"])
        self.assertEqual(self.data[0x6EA71200], self.code)
        self.assertEqual(self.data[0x6EA71700], self.text)
        for site, expected in [(0x6F0CB6BB, "dc455b9affcbcbcbcbcbcb"), (0x6F0CB71C, "dcb45b9aff"),
                               (0x6F0CB723, "dcbd5b9aff"), (0x6F0CB731, "dcbf5b9aff"),
                               (0x6EFE8CB7, "dc498aa8ffcb")]:
            self.assertEqual(self.data[site].hex(), expected)

    def test_native_entries(self):
        rows = self.data[0x6EA75100]
        children = self.data[0x6EA75700]
        self.assertEqual(len(rows), 80 * 16)
        self.assertEqual(self.data[0x6EAF9908], pack("<10H", 14, 6, 2, 19, 9, 3, 10, 7, 3, 6))
        for i, (pos, tab, local, value) in enumerate([(26, 3, 4, 107), (10, 0, 10, 107), (25, 3, 3, 107),
                                                      (8, 0, 8, 180), (9, 0, 9, 181), (30, 3, 8, 182)]):
            self.assertEqual(unpack_from("<HHI4H", rows, pos * 16),
                             (tab, 1341 + i, 7040 + i, local, 1350 + i, value, 0))
            self.assertEqual(unpack_from("<II", children, 8 * pos), (107, 0xFFFFFFF1))
        # Preserve the final Eye-Fi row, including its native availability.
        self.assertEqual(rows[78*16:79*16], self.main[0xBD9B0C:0xBD9B1C])
        self.assertEqual(children[78*8:79*8], self.main[0xBDA95C:0xBDA964])

    def test_choices(self):
        choices = [[(0, 191), (1, 1347), (2, 1348), (3, 1349)], [(1, 284), (0, 616), (2, 267)],
                   [(0, 191), (1, 284), (2, 616), (3, 267)]]
        for i, table in enumerate(choices):
            address = 0x6EA75C00 + 128 * i
            self.assertEqual(self.data[0x6F1E8C28 + i*4], pack("<I", address))
            data = self.data[address]
            for j, (v, label) in enumerate(table):
                self.assertEqual(unpack_from("<6i", data, 24*j), (v, 2, label, 0, 0, 0))
            self.assertEqual(data[24*len(table):], b"\xf1\xff\xff\xff" + bytes(20))

    def test_text(self):
        names = self.data[0x6EA75E00]
        self.assertEqual(len(names), 960)
        for i, name in enumerate(popup.NAMES):
            self.assertEqual(names[i*64:i*64+64], name.encode("utf-16le").ljust(64, b"\0"))
        self.assertEqual(len(popup.label_data(["a"*31]*15)), 960)
        with self.assertRaisesRegex(ValueError, "64 bytes"):
            popup.label_data(["a"*32]*15)
        with self.assertRaisesRegex(ValueError, "15 private"):
            popup.label_data(popup.NAMES[:-1])

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "popup code"):
            popup.menu_ops(self.main, self.code[:-1], self.text)
        with self.assertRaisesRegex(ValueError, "text code"):
            popup.menu_ops(self.main, self.code, self.text[:-1])
        with patch.object(popup, "link_store", return_value=popup.link_store()):
            for edit in self.edits[-14:]:
                start = edit["at"] - 0x6E601420
                for offset in [start, start + len(edit["new"]) // 2 - 1]:
                    self.main[offset] ^= 1
                    try:
                        with self.assertRaisesRegex(ValueError, "Custom Menu bytes"):
                            popup.menu_ops(self.main, self.code, self.text)
                    finally:
                        self.main[offset] ^= 1

    def test_overlap(self):
        with patch.object(popup, "LABELS", 0x6EA75C00):
            with self.assertRaisesRegex(ValueError, "overlap"):
                popup.menu_ops(self.main, self.code, self.text)
        with patch.object(popup, "LABELS", 0x6EA6D000):
            with self.assertRaisesRegex(ValueError, "overlap"):
                popup.probe(self.main)


if __name__ == "__main__":
    unittest.main()
