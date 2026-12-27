"""Guard the E085 mark overlay and its additional reset state."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_aids as aids


class Aids(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = aids.link(marks=True)
        cls.main = bytearray((aids.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())

    def test_rebuild(self):
        builds = aids.ROOT / "builds"
        result = aids.build()
        self.assertEqual(result, json.loads((builds / "e-p3-v27-sa.json").read_bytes()))
        ops = result["ops"]
        base = json.loads((builds / "e-p3-v27-menu.json").read_bytes())["ops"]
        self.assertEqual(len(ops), len(base))
        self.assertEqual([i for i, old in enumerate(base) if ops[i] != old], [8, 517, 518])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.Z\0")
        for i, addr, data in [(517, 0x6EA6D000, self.code), (518, 0x6EA75000, bytes(40))]:
            self.assertEqual((ops[i]["block"], int(ops[i]["offset"], 16)), (0, addr - 0x6E601420))
            self.assertEqual(bytes.fromhex(ops[i]["new"]), data)
            self.assertEqual(ops[i]["expect_sha256"], sha256(b"\xff" * len(data)).hexdigest())

    def test_reject_damaged_inputs(self):
        with self.assertRaisesRegex(ValueError, "screen aid"):
            aids.combine(self.main, self.code[:-1])
        ops = json.loads((aids.ROOT / "builds/e-p3-v27-menu.json").read_bytes())["ops"]
        ops.append(dict(block=0, offset="0x473c07", new="00"))
        with patch.object(aids, "source", return_value=ops):
            with self.assertRaisesRegex(ValueError, "overlap"):
                aids.combine(self.main, self.code)
        for at, length in [(0x6EA6D000, len(self.code)), (0x6EA75000, 40)]:
            for i in [at - 0x6E601420, at - 0x6E601420 + length - 1]:
                self.main[i] ^= 1
                try:
                    with self.assertRaisesRegex(ValueError, "Custom Menu bytes"):
                        aids.combine(self.main, self.code)
                finally:
                    self.main[i] ^= 1
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                aids.build()
            with self.assertRaisesRegex(ValueError, "unexpected source"):
                aids.combine(self.main, self.code)
        with patch.object(aids, "apply", return_value=(b"", {})), patch.object(aids, "verify", return_value=["pack"]):
            with self.assertRaisesRegex(ValueError, "pack"):
                aids.build()


if __name__ == "__main__":
    unittest.main()
