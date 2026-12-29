"""Check the three switch entries against stock and preserve all 1.H operations."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_preview import ROOT, STOCK, preview, spec


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (ROOT / "build" / STOCK / "b0.bin").read_bytes()
        cls.code = preview()

    def test_delta(self):
        result = spec(self.main, self.code)
        self.assertEqual(result, json.loads((ROOT / "builds/e-p5-v27-preview.json").read_bytes()))
        parent = json.loads((ROOT / "builds/e-p5-v27-blend.json").read_bytes())
        ops = result["ops"]
        self.assertEqual(ops[1:-4], parent["ops"][1:])
        self.assertEqual(ops[0]["new"], "31002e004a000000")
        self.assertEqual(len(self.code), 166)
        offsets = [0x3F2BA0, 0x3F2BB0, 0x3F2BB4, 0x2CE00]
        for op, pos, new in zip(ops[-4:], offsets, ["20de127e"] * 3 + [self.code.hex()]):
            self.assertEqual((op["block"], int(op["offset"], 16), op["new"]), (0, pos, new))
            self.assertEqual(bytes.fromhex(op["expect"]), self.main[pos:pos+len(new)//2])

    def test_guard(self):
        with self.assertRaisesRegex(ValueError, r"^expected E108 1\.8 MAIN$"):
            spec(self.main[1:], self.code)
        with self.assertRaisesRegex(ValueError, "^unexpected preview code$"):
            spec(self.main, self.code[:-1])


if __name__ == "__main__":
    unittest.main()
