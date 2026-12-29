"""Verify the installed call and the extent of the addition to 1.G."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_blend import ROOT, STOCK, assemble, spec


class Blend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (ROOT / "build" / STOCK / "b0.bin").read_bytes()
        cls.code = assemble()

    def test_delta(self):
        result = spec(self.main, self.code)
        self.assertEqual(result, json.loads((ROOT / "builds/e-p5-v27-blend.json").read_bytes()))
        parent = json.loads((ROOT / "builds/e-p5-v27-tones.json").read_bytes())
        ops = result["ops"]
        self.assertEqual(ops[1:-2], parent["ops"][1:])
        self.assertEqual(ops[0]["new"], "31002e0048000000")
        self.assertEqual(ops[-2]["new"], "dddcb4d2ff0000")
        self.assertEqual(bytes.fromhex(ops[-1]["new"]), self.code)
        self.assertEqual(len(self.code), 30)
        for op, address in zip(ops[-2:], (0x7E402924, 0x7E12DE00)):
            pos = address - 0x7E101020
            self.assertEqual((op["block"], int(op["offset"], 16)), (0, pos))
            self.assertEqual(bytes.fromhex(op["expect"]), self.main[pos:pos+len(op["new"])//2])

    def test_refuse_changes(self):
        with self.assertRaisesRegex(ValueError, r"^expected E108 1\.8 MAIN$"):
            spec(self.main[:-1], self.code)
        with self.assertRaisesRegex(ValueError, "^unexpected blend code$"):
            spec(self.main, self.code[:-1])


if __name__ == "__main__":
    unittest.main()
