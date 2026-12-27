"""Inspect the Live Control and shooting resources without building a card."""
from hashlib import sha256
from copy import deepcopy
import json
from pathlib import Path
from struct import unpack_from
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import strip
import strip_icons
from make import part


def decode(data, offset, length):
    header, = unpack_from("<I", data, offset)
    width, height = ((header >> 12) & 4095) + 1, (header & 4095) + 1
    assert header >> 24 == 11
    pixels = bytearray()
    for at in range(offset + 4, offset + length, 8):
        word, = unpack_from("<Q", data, at)
        assert word >> 60 == 0
        for _ in range(5):
            pixels.extend([word >> 4 & 255] * ((word & 15) + 1))
            word >>= 12
            if len(pixels) >= width * height:
                assert len(pixels) == width * height and word == 0 and at + 8 == offset + length
                return width, height, pixels
    raise AssertionError("short bitmap")


class Strip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / "build/OLY_E_085_1600_0000_0000"
        cls.stock = [(folder / f"b{i}.bin").read_bytes() for i in range(2)]
        cls.base = json.loads((ROOT / "builds/e-p3-v27-ar1.json").read_bytes())["ops"]
        cls.code = strip.assemble()

    def test_hook_targets(self):
        ops = deepcopy(self.base)
        strip.extend(ops, self.code)
        self.assertEqual(len(ops), 367)
        self.assertEqual(sha256(json.dumps(ops, sort_keys=True).encode()).hexdigest(),
                         "609d62c96fa64f152894c147de9ba0184cdcda3187e911eeb7043bf98b768eb6")
        main = bytearray(self.stock[0])
        for op in ops:
            if op["block"] == 0 and "new" in op:
                at = int(op["offset"], 16)
                data = bytes.fromhex(op["new"])
                main[at:at + len(data)] = data
        for pc, target in [(0x6F0B7357, 0x6EA7E900), (0x6F0B35CF, 0x6EA7E970), (0x6F0C0EBA, 0x6EA7E990),
                           (0x6EA7E3E2, 0x6EA7EA40), (0x6EFFBBE9, 0x6EA7EAB0), (0x6F0468A0, 0x6EA7EAE0)]:
            instruction, relative = unpack_from("<Bi", main, pc - strip.BASE)
            self.assertEqual((instruction, pc + relative), (0xDC, target))
        with self.assertRaisesRegex(ValueError, "getter"):
            strip.extend(ops, self.code)
        with self.assertRaisesRegex(ValueError, "strip code"):
            strip.extend(deepcopy(self.base), self.code[:-1])

    def test_bitmap_directory(self):
        main, resources = map(bytearray, self.stock)
        for op in strip.resources():
            block, at = op["block"], int(op["offset"], 16)
            data = bytes.fromhex(op["new"]) if "new" in op else b"".join(part(self.stock[block], p) for p in op["parts"])
            original = self.stock[block][at:at + len(data)]
            if "expect" in op:
                self.assertEqual(original.hex(), op["expect"])
            else:
                self.assertEqual(sha256(original).hexdigest(), op["expect_sha256"])
            (main, resources)[block][at:at + len(data)] = data
        # Compare every stock descriptor and its complete referenced data.
        # Only 709 may point somewhere new.
        for i in range(1, 2194):
            def bitmap(block):
                address, = unpack_from("<I", block, 0x22F8C + 4 * i)
                fields = unpack_from("<4H4I", block, address - 0xAF965820)
                start = fields[6] - 0xAF965820
                return address, fields[:6], fields[7], block[start:start + fields[5]], start
            before, after = bitmap(self.stock[1]), bitmap(resources)
            self.assertEqual(before[:-1], after[:-1], i)
            self.assertEqual(after[-1], 0x531880 if i == 709 else before[-1])
        pos = 0x6EA7C800
        for i in range(2194, 2202):
            address, = unpack_from("<I", resources, 0x22F8C + 4 * i)
            self.assertEqual(address, pos)
            kind, w, h, depth, flags, length, ptr, tail = unpack_from("<4H4I", main, address - strip.BASE)
            self.assertEqual((kind, depth, flags, ptr, tail), (14, 8, 0, address + 24, 0))
            self.assertEqual((w, h), (64, 48) if i % 2 else (50, 38))
            decoded = decode(main, ptr - strip.BASE, length)
            self.assertEqual(decoded, strip_icons.pixels(("5:4", "2:1", "21:9", "65:24")[(i - 2194) // 2], bool(i % 2)))
            pos = ptr + length
        self.assertEqual(pos, 0x6EA7D990)
        icons = main[0x6EA7C800 - strip.BASE:pos - strip.BASE]
        self.assertEqual(sha256(icons).hexdigest(), "d2572f8e1c0f8c0caa5650c7f7b7c89d3bc33b8c5225638ec6d14033af4484b9")
        with patch.object(strip_icons, "ADDRESS", 0x6EA7D000):
            with self.assertRaisesRegex(ValueError, "overlap"):
                strip_icons.icons()

    def test_grid_masks(self):
        data, directory = strip_icons.icons(grid=True)
        self.assertEqual(len(directory), 48)
        self.assertEqual(sha256(data).hexdigest(), "0306d952b550a85f18c7d6acde166035bb89376a42b8da02f104712c00535e02")
        pos = 4496
        for i, label in enumerate(("5:4", "2:1", "21:9", "65:24")):
            address, = unpack_from("<I", directory, 32 + 4 * i)
            self.assertEqual(address, 0x6EA7C800 + pos)
            length, ptr = unpack_from("<II", data, pos + 12)
            self.assertEqual(ptr, address + 24)
            w, h, mask = decode(data, pos + 24, length)
            self.assertEqual((w, h, set(mask)), (50, 38, {0, 4}))
            self.assertEqual([p != 0 for p in mask], [p == 4 for p in strip_icons.pixels(label, False)[2]])
            pos += 24 + length
        self.assertEqual(pos, len(data))

    def test_on_screen_order(self):
        stock = self.stock[0]
        main = bytearray(stock)
        for op in strip.tables():
            self.assertEqual(op["block"], 0)
            at = int(op["offset"], 16)
            if "parts" in op:
                data = b"".join(part(stock, p) for p in op["parts"])
                self.assertEqual(sha256(stock[at:at + len(data)]).hexdigest(), op["expect_sha256"])
            else:
                data = bytes.fromhex(op["new"])
                self.assertEqual(stock[at:at + len(data)].hex(), op["expect"])
            main[at:at + len(data)] = data
        self.assertNotIn(bytes.fromhex("2ef11c6f"), main)
        self.assertEqual(main.count(bytes.fromhex("00e8a76e")), 8)
        table = 0x6EA7E800 - strip.BASE
        self.assertEqual(main[table:table + 72], bytes(72))
        rows = [unpack_from("<7H", main, table + 80 + 14 * i) for i in range(9)]
        self.assertEqual([r[1] for r in rows], [1, 3, 2, 4, 9, 5, 6, 8, 7])
        self.assertEqual([r[2] for r in rows], [478, 477, 479, 480, 481, 2194, 2196, 2198, 2200])
        self.assertEqual([r[3] for r in rows], [473, 472, 474, 475, 476, 2195, 2197, 2199, 2201])
        self.assertEqual([r[4] for r in rows], [292, 291, 293, 294, 295, 1052, 1053, 1054, 1055])
        for address in (0x6F171E00, 0x6F176704, 0x6F17F004):
            pos = address - strip.BASE
            old, colours = unpack_from("<II", stock, pos)
            count, src, palette = unpack_from("<B2xII", main, pos - 3)
            self.assertEqual((count, src, palette), (9, 0x6EA7EB20, 0x6EA7EBB0))
            self.assertEqual(main[src - strip.BASE:src - strip.BASE + 80], stock[old - strip.BASE:old - strip.BASE + 80])
            self.assertEqual(stock[colours - strip.BASE:colours - strip.BASE + 10], bytes(10))
            self.assertEqual(main[palette - strip.BASE:palette - strip.BASE + 18], bytes(18))
            self.assertEqual([unpack_from("<4I", main, src - strip.BASE + 16 * i) for i in range(5, 9)],
                             [(65535, 7, 7, icon) for icon in (2194, 2196, 2200, 2198)])


if __name__ == "__main__":
    unittest.main()
