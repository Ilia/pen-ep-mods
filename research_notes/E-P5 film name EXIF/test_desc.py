"""Check the BODY delta, linked branch and every 32-byte string."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_desc import ROOT, STOCK, PARENT, assemble, spec


class Description(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (ROOT / "build" / STOCK / "b0.bin").read_bytes()
        cls.parent = PARENT.read_bytes()
        cls.code = assemble()

    def test_delta(self):
        result = spec(self.main, self.parent, self.code)
        self.assertEqual(result, json.loads((ROOT / "builds/e-p5-v27-description.json").read_bytes()))
        version, pointer, branch, code = result["ops"]
        self.assertEqual(version["new"], "31002e0045000000")
        self.assertEqual(pointer, json.loads(self.parent)["ops"][1])
        self.assertEqual(branch["new"], "dc0f80d4ffcbcbcb")
        self.assertEqual(bytes.fromhex(code["new"]), self.code)
        for op, address in [(branch, 0x7E3E7471), (code, 0x7E12F480)]:
            pos = address - 0x7E101020
            self.assertEqual((op["block"], int(op["offset"], 16)), (0, pos))
            self.assertEqual(bytes.fromhex(op["expect"]), self.main[pos:pos + len(op["new"]) // 2])
        names = ["OLYMPUS DIGITAL CAMERA", "LEICA M", "PRO-MIST", "ORANGE & TEAL",
                 "EVERYTHING", "TRI-X 400", "CINE 800"]
        self.assertEqual(self.code[-224:], b"".join(n.encode().ljust(31) + b"\0" for n in names))

    def test_refuse_changes(self):
        with self.assertRaisesRegex(ValueError, "E108 1.8 MAIN"):
            spec(self.main[:-1], self.parent, self.code)
        with self.assertRaisesRegex(ValueError, "BODY 1.R"):
            spec(self.main, self.parent + b" ", self.code)
        with self.assertRaisesRegex(ValueError, "EXIF code"):
            spec(self.main, self.parent, self.code[:-1])


if __name__ == "__main__":
    unittest.main()
