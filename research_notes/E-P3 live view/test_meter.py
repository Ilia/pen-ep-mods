"""Guard both ends of the enlarged E085 code and state regions."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_meter as meter


class Meter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = meter.link(meter=True)
        stock = (meter.ROOT / "firmware" / meter.BODIES["e-p3"][1]).read_bytes()
        cls.main = bytearray(meter.unpack(stock)[0][0].code)

    def test_rebuild(self):
        result = meter.build()
        builds = meter.ROOT / "builds"
        self.assertEqual(result, json.loads((builds / "e-p3-v27-meter.json").read_bytes()))
        base = json.loads((builds / "e-p3-v27-overlay.json").read_bytes())["ops"]
        ops = result["ops"]
        self.assertEqual([i for i, (a, b) in enumerate(zip(base, ops, strict=True)) if a != b], [8, 517, 518])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.M\0")
        self.assertEqual(bytes.fromhex(ops[517]["new"]), self.code)
        self.assertEqual(bytes.fromhex(ops[518]["new"]), bytes(12))

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "meter image"):
            meter.combine(self.main, self.code[:-1])
        for i in (0x46BBE0, 0x46BBE0 + 1775, 0x473BE0, 0x473BEB):
            self.main[i] ^= 1
            try:
                with self.assertRaisesRegex(ValueError, "occupied"):
                    meter.combine(self.main, self.code)
            finally:
                self.main[i] ^= 1
        ops = json.loads((meter.ROOT / "builds/e-p3-v27-overlay.json").read_bytes())["ops"]
        ops.append(dict(block=0, offset="0x473BE8", new="00"))
        with patch.object(meter, "source", return_value=ops), self.assertRaisesRegex(ValueError, "overlap"):
            meter.combine(self.main, self.code)
        with patch.object(Path, "read_bytes", return_value=b""), self.assertRaisesRegex(ValueError, "stock E085"):
            meter.build()
        with patch.object(meter, "apply", return_value=(b"", {})), patch.object(meter, "verify", return_value=["bad pack"]):
            with self.assertRaisesRegex(ValueError, "bad pack"):
                meter.build()


if __name__ == "__main__":
    unittest.main()
