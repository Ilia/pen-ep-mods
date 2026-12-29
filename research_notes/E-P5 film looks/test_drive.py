"""Check the Drive additions against the independent rule trial and stock."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_drive as drive


class Drive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (drive.ROOT / "build" / drive.STOCK / "b0.bin").read_bytes()

    def test_delta(self):
        result = drive.spec(self.main)
        builds = drive.ROOT / "builds"
        self.assertEqual(result, json.loads((builds / "e-p5-v27-drive.json").read_bytes()))
        parent = json.loads((builds / "e-p5-v27-preview.json").read_bytes())
        ops = result["ops"]
        self.assertEqual(ops[1:-6], parent["ops"][1:])
        self.assertEqual(ops[0]["new"], "31002e004b000000")
        self.assertEqual([op["new"] for op in ops[-6:-1]],
                         ["a0e8127e6d000000", "90ef127e", "90ef127e", "64", "64"])
        bank = bytes.fromhex(ops[-1]["new"])
        self.assertEqual(len(bank), 5184)
        self.assertEqual(sha256(bank).hexdigest(), "1ac36b3a04466006988f24bc8b746a8f50a2fe0832ddf4e694a62f7fcd4df86c")
        for op, address in zip(ops[-6:], (0x7E521B18, 0x7E3DE966, 0x7E3DE9FD, 0x7E3DE96E, 0x7E3DEA0D, 0x7E12E000)):
            pos = address - 0x7E101020
            self.assertEqual((op["block"], int(op["offset"], 16)), (0, pos))
            self.assertEqual(bytes.fromhex(op["expect"]), self.main[pos:pos+len(op["new"])//2])

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, r"^expected E108 1\.8 MAIN$"):
            drive.spec(self.main[1:])
        with patch.object(drive, "START", 0x7E110000), self.assertRaisesRegex(ValueError, "reserved reset space"):
            drive.spec(self.main)
        for n in (8192, 8193):
            with patch.object(drive, "drive_rules", side_effect=lambda _, b: b.extend(bytes(n)) or b""), \
                    patch.object(drive, "dependencies", return_value=b""), \
                    patch.object(drive, "read", side_effect=lambda _, at, size: b"\xff" * size):
                if n == 8192:
                    self.assertEqual(len(drive.spec(self.main)["ops"][-1]["new"]), n * 2)
                else:
                    with self.assertRaisesRegex(ValueError, "reserved reset space"):
                        drive.spec(self.main)


if __name__ == "__main__":
    unittest.main()
