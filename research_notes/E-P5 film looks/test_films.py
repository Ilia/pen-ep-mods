"""Check the E108 name and table changes against the decoded stock blocks."""
import json
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_films
from build_films import ROOT, STOCK, labels, source, spec


class Films(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main, cls.text = [(ROOT / "build" / STOCK / f"b{i}.bin").read_bytes() for i in range(2)]
        cls.result = spec(cls.main, cls.text)
        cls.blocks = [bytearray(cls.main), bytearray(cls.text)]
        used = set()
        for op in cls.result["ops"]:
            offset, block, data = int(op["offset"], 16), op["block"], bytes.fromhex(op["new"])
            for i in range(offset, offset + len(data)):
                if (block, i) in used:
                    raise AssertionError("overlapping edit")
                used.add((block, i))
            cls.blocks[block][offset:offset+len(data)] = data

    def test_rebuild(self):
        self.assertEqual(self.result, json.loads((ROOT / "builds/e-p5-v27-films.json").read_bytes()))
        with self.assertRaisesRegex(ValueError, "MAIN"):
            spec(b"", self.text)
        with self.assertRaisesRegex(ValueError, "resources"):
            spec(self.main, b"")
        with self.assertRaisesRegex(ValueError, "unexpected source"):
            source("e-p5-v27-residency", "bad")
        damaged = bytearray(self.text)
        damaged[0x354404] ^= 1
        with self.assertRaisesRegex(ValueError, "label 597"):
            list(labels(damaged))
        with patch.object(build_films, "SLOTS", [("Pop Art", "TOO LONG", 67, "03F")]):
            with self.assertRaisesRegex(ValueError, "label 67"):
                list(labels(self.text))

    def test_language_scope(self):
        # The same virtual pointer can resolve to different text in each
        # language. Compare entries within their own loaded windows.
        for lang in range(1, 35):
            address, size = struct.unpack_from("<II", self.text, 16 * lang)
            start = address - 0x427C0020
            old = self.text[start:start+size]
            new = self.blocks[1][start:start+size]
            directory, end = struct.unpack_from("<II", old)
            self.assertEqual(end - directory, 2317 * 4)
            if lang != 8:
                self.assertEqual(new, old)
                continue
            self.assertEqual(directory, 0xBFF44784)
            offset = directory - 0xBFF2A200
            self.assertEqual(new[offset:], old[offset:])
            changed = []
            for i, ptr in enumerate(struct.unpack_from("<2317I", old, offset)):
                at = ptr - 0xBFF2A200
                self.assertTrue(8 <= at < offset and at % 2 == 0)
                stop = at
                while stop < offset and old[stop:stop+2] != b"\0\0":
                    stop += 2
                self.assertLess(stop, offset)
                if old[at:stop+2] != new[at:stop+2]:
                    changed.append(i)
            self.assertEqual(changed, [*range(64, 70), *range(597, 603)])

    def test_english(self):
        restored = self.blocks[1].copy()
        for name, plain, icon, code in [
            ("LEICA M", 0x34ECDC, 0x354404, "03F"), ("PRO-MIST", 0x34ECEC, 0x354420, "041"),
            ("ORANGE & TEAL", 0x34ECBA, 0x354442, "042"), ("EVERYTHING", 0x34ECA4, 0x354470, "043"),
            ("TRI-X 400", 0x34EC8C, 0x354492, "044"), ("CINE 800", 0x34ED02, 0x3544B6, "045"),
        ]:
            for pos, prefix in [(plain, ""), (icon, f"@A{code}@")]:
                old = self.text[pos:pos+60].decode("utf-16le").split("\0")[0]
                end = pos + 2 * (len(old) + 1)
                self.assertEqual(restored[pos:end].decode("utf-16le"), (prefix + name).ljust(len(old)+1, "\0"))
                restored[pos:end] = self.text[pos:end]
        self.assertEqual(restored, self.text)

    def test_selector_scope(self):
        main = self.blocks[0]
        self.assertEqual(main[:0xEFE0], self.main[:0xEFE0])
        for mode in range(8, 185):
            index = 0x7E47A8D0 - 0x7E101020 + 4 * (mode - 8)
            actual = struct.unpack_from("<I", main, index)[0]
            original = struct.unpack_from("<I", self.main, index)[0]
            self.assertEqual(actual, 0x7E232789 if mode in (72, 81) else original)
        for at, expected in [(0x7E232780, 0x7E12DC00), (0x7E232789, 0x7E12DA00)]:
            opcode, curve, jump, delta = struct.unpack_from("<HIBh", main, at - 0x7E101020)
            self.assertEqual((opcode, curve, jump, at+6+delta), (0xDCFC, expected, 0xCC, 0x7E232977))
        for address in (0x7E44BCC0, 0x7E4488C0, 0x7E448AC0, 0x7E44F2C0):
            start = address - 0x7E101020
            self.assertEqual(main[start:start+512], self.main[start:start+512])


if __name__ == "__main__":
    unittest.main()
