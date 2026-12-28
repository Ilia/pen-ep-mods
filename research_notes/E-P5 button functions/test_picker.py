"""Check all native Fn rows, forced results and the independent Movie picker."""
import json
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_picker as fn

BASE = 0x7E101020


def word(data, p):
    return unpack_from("<I", data, p - BASE)[0]


def half(data, p):
    return unpack_from("<H", data, p - BASE)[0]


class Picker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (fn.ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        cls.parent = (fn.ROOT / "builds/e-p5-v27-residency.json").read_bytes()
        cls.result = fn.spec(cls.main, cls.parent)
        cls.image = bytearray(cls.main)
        occupied = set()
        for op in cls.result["ops"]:
            assert op["block"] == 0
            a = int(op["offset"], 16)
            if "new" in op:
                data = bytes.fromhex(op["new"])
                assert cls.main[a:a + len(data)].hex() == op["expect"]
            else:
                copy, extra = op["parts"]
                src = int(copy["copy"], 16)
                data = cls.main[src:src + copy["length"]] + bytes.fromhex(extra["hex"])
                assert sha256(cls.main[a:a + len(data)]).hexdigest() == op["expect_sha256"]
            assert occupied.isdisjoint(range(a, a + len(data)))
            occupied.update(range(a, a + len(data)))
            cls.image[a:a + len(data)] = data

    def test_identity(self):
        self.assertEqual(self.result, json.loads((fn.ROOT / "builds/e-p5-v27-picker.json").read_bytes()))
        self.assertEqual(self.image[0x26ff0:0x26ff8], "1.M\0".encode("utf-16le"))
        self.assertEqual(word(self.image, 0x7eac86fe), 0x7e128010)
        for addr, n in [(0x7e5488e4, 20), (0x7eddea2c, 28), (0x7edd5624, 60),
                        (0x7e514b88, 1280), (0x7e521ba0, 60)]:
            p = addr - BASE
            self.assertEqual(self.main[p:p+n], self.image[p:p+n])

    def extended(self, pointer, size):
        a, b = (word(data, pointer) for data in (self.main, self.image))
        self.assertGreaterEqual(b, 0x7e124000)
        self.assertLess(b + size, 0x7e128000)
        self.assertEqual(self.main[a-BASE:a-BASE+size], self.image[b-BASE:b-BASE+size])
        return b + size

    def test_lists(self):
        for desc, row, menu, n, m in [(0x7e5488d0, 0x7edde9f4, 0x7edd55c4, 20, 21),
                                      (0x7e5488f8, 0x7eddea10, 0x7edd5600, 26, 28)]:
            p = self.extended(desc + 4, n * 2)
            self.assertEqual(half(self.image, desc + 12), n * 2 + 4)
            self.assertEqual(unpack_from("<2H", self.image, p - BASE), (111, 271))
            self.assertEqual(half(self.main, row + 4), half(self.image, row + 4))
            self.assertEqual(word(self.main, row + 16), word(self.image, row + 16))
            for ptr, length, count in [(row+12, row+2, n), (row+20, row+6, n), (menu, menu+4, m)]:
                self.assertEqual(half(self.image, length), count + 2)
                p = self.extended(ptr, count * 24)
                self.assertEqual(unpack_from("<12I", self.image, p - BASE),
                                 (111, 203, 0, 0, 0, 4 << 16, 271, 70, 0, 0, 0, 4 << 16))
        for addr, labels in [(0x7eacee1a, (111, 203, 271, 70)), (0x7eacee2c, (111, 1, 271, 1))]:
            p = self.extended(addr, 240)
            self.assertEqual(unpack_from("<4I", self.image, p - BASE), labels)
            self.assertEqual(self.image[addr - BASE + 5], 32)

    def test_maps(self):
        for rules, n, forced in [(0x7e513bac, 22, 2338), (0x7e515be8, 28, 2344)]:
            results = set()
            for i in range(83):
                p = rules + 16 * i
                self.assertEqual(self.main[p-BASE:p-BASE+8], self.image[p-BASE:p-BASE+8])
                self.assertEqual(word(self.image, p + 12), n + 2)
                end = self.extended(p + 8, 4 * n)
                native = half(self.main, word(self.main, p + 8) + 2)
                results.add(native)
                expected = (111, 111, 271, 271) if native == 106 else (111, native, 271, native)
                self.assertEqual(unpack_from("<4H", self.image, end - BASE), expected)
            self.assertEqual(results, {106, 2000, forced})

    def test_guards(self):
        for a, b in [(b"", self.parent), (self.main, b"")]:
            with self.assertRaises(ValueError):
                fn.spec(a, b)
        t = fn.Tables(self.main, [])
        self.assertEqual(t.extend(BASE, 0x3ffc, bytes(4), "boundary"), 0x7e124000)
        with self.assertRaisesRegex(ValueError, "exceed"):
            t.extend(BASE, 1, b"", "overflow")


if __name__ == "__main__":
    unittest.main()
