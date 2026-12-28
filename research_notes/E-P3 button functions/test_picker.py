"""Inspect the relocated menus using the references in a patched MAIN."""
import hashlib
import sys
import unittest
from pathlib import Path
from struct import pack, unpack_from

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import picker
from make import part

BASE = 0x6E601420


class Picker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()

    def test_picker(self):
        data = bytearray(self.stock)
        used = set()
        for op in picker.operations():
            self.assertEqual(op["block"], 0)
            start = int(op["offset"], 16)
            new = bytes.fromhex(op["new"]) if "new" in op else b"".join(part(self.stock, p) for p in op["parts"])
            end = start + len(new)
            self.assertTrue(used.isdisjoint(range(start, end)))
            used.update(range(start, end))
            if "expect" in op:
                self.assertEqual(data[start:end].hex(), op["expect"])
            else:
                self.assertEqual(hashlib.sha256(data[start:end]).hexdigest(), op["expect_sha256"])
                self.assertTrue(0x6EA78000 <= BASE + start < BASE + end <= 0x6EA7E000)
            data[start:end] = new
        for setting, record, pointer, n, up, down in [
            (72, 0x6EA16204, 0x6F0CCEC8, 16, 0x6F0CD11B, 0x6F0CD147),
            (74, 0x6EA1622C, 0x6F0CD3DA, 11, 0x6F0CD7EE, 0x6F0CD81A),
        ]:
            cells, count = unpack_from("<I4xH", data, record - BASE + 4)
            rows = unpack_from("<I", data, pointer - BASE)[0]
            old = unpack_from("<I", self.stock, pointer - BASE)[0]
            self.assertEqual(count, 2 * (n + 2))
            self.assertEqual([data[up - BASE], data[down - BASE]], [n + 1] * 2)
            # Initial search, fallback, both skip loops and the grey check.
            bounds = ([0xCEDD, 0xCF0C, 0xD22B, 0xD2F2, 0xD334] if setting == 72 else
                      [0xD3F0, 0xD407, 0xD6C8, 0xD7BE, 0xD85E, 0xD92E, 0xD9F5])
            for offset in bounds:
                self.assertEqual(data[0x6F0C0000 - BASE + offset], n + 2)
            self.assertNotIn(pack("<I", old), data)
            self.assertEqual(data.count(pack("<I", rows)), 8 if setting == 72 else 10)
            for i in range(n + 2):
                row = unpack_from("<IHHI", data, rows - BASE + i * 12)
                if i < n:
                    self.assertEqual(row, unpack_from("<IHHI", self.stock, old - BASE + i * 12))
                else:
                    self.assertEqual(row, [(169, 203, 0, 203), (392, 70, 0, 70)][i - n])
                self.assertEqual(unpack_from("<H", data, cells - BASE + 2 * i)[0], row[0])
        # The Movie button's mode-controller record is between the Fn records.
        movie = 0x6EA16218 - BASE
        self.assertEqual(data[movie:movie + 20], self.stock[movie:movie + 20])
        table = unpack_from("<I", data, 0x6F0C41EF - BASE)[0]
        self.assertEqual(data.count(pack("<I", table)), 4)
        table -= BASE
        self.assertEqual(data[table:table + 0x3740], self.stock[0x6F1D1EC8 - BASE:0x6F1D5608 - BASE])
        rows = [unpack_from("<8I", data, table + 0x3740 + i * 32) for i in range(5)]
        self.assertEqual(rows[:4], [(k, c, 2, label, 0, 0, 0, 0)
                                    for k in (72, 74) for c, label in ((169, 203), (392, 70))])
        self.assertEqual(rows[4][0], 0xFFFFFFF1)

    def test_wrong_size(self):
        with self.assertRaisesRegex(ValueError, "wrong size"):
            picker.replacement(BASE, b"\0", b"\0\0", "short guard")


if __name__ == "__main__":
    unittest.main()
