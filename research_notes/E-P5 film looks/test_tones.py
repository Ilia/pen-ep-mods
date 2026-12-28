"""Check the delta from 1.F, including the two shared Light Tone cases."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_tones import ROOT, STOCK, routes, spec


class Tones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (ROOT / "build" / STOCK / "b0.bin").read_bytes()

    def test_delta(self):
        result = spec(self.main)
        self.assertEqual(result, json.loads((ROOT / "builds/e-p5-v27-tones.json").read_bytes()))
        parent = json.loads((ROOT / "builds/e-p5-v27-films.json").read_bytes())
        self.assertEqual(result["ops"][1:36], parent["ops"][1:])
        self.assertEqual(result["ops"][0]["new"], "31002e0047000000")
        table = 0x7E47A140 - 0x7E101020
        original = self.main[table:table+256]
        changed = bytearray(original)
        for op in result["ops"][36:]:
            offset = int(op["offset"], 16) - table
            self.assertEqual(op["block"], 0)
            self.assertEqual(original[offset:offset+4].hex(), op["expect"])
            changed[offset:offset+4] = bytes.fromhex(op["new"])
        for i in range(32):
            offset = i * 8
            expected = original[offset:offset+8]
            if i in (1, 2, 10, 11):
                expected = expected[:4] + bytes.fromhex("b0f6227e")
            self.assertEqual(changed[offset:offset+8], expected)

    def test_damaged(self):
        with self.assertRaisesRegex(ValueError, r"^expected E108 1\.8 MAIN$"):
            spec(b"")
        main = bytearray(self.main)
        for mode, address in [(71, 0x7E47A14C), (72, 0x7E47A154), (80, 0x7E47A194), (81, 0x7E47A19C)]:
            for offset in (address - 4, address):
                main[offset - 0x7E101020] ^= 1
                with self.assertRaisesRegex(ValueError, f"mode {mode}"):
                    list(routes(main))
                main[offset - 0x7E101020] ^= 1


if __name__ == "__main__":
    unittest.main()
