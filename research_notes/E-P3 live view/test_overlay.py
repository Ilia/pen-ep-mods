"""E085 overlay build: guard the two hook sites and both new regions."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_overlay as overlay


class Overlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = overlay.link()
        stock = (overlay.ROOT / "firmware" / overlay.BODIES["e-p3"][1]).read_bytes()
        cls.main = bytearray(overlay.unpack(stock)[0][0].code)

    def test_rebuild(self):
        result = overlay.build()
        builds = overlay.ROOT / "builds"
        self.assertEqual(result, json.loads((builds / "e-p3-v27-overlay.json").read_bytes()))
        base = json.loads((builds / "e-p3-v27-params.json").read_bytes())["ops"]
        ops = result["ops"]
        self.assertEqual(len(ops), len(base) + 3)
        self.assertEqual([i for i, (a, b) in enumerate(zip(base, ops)) if a != b], [8, 507])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.O\0")
        self.assertEqual(ops[507]["new"], "dc99201d00cbcbcbcb")
        changes = {int(o["offset"], 16) + overlay.E085: bytes.fromhex(o["new"]) for o in ops[-3:]}
        self.assertEqual(changes, {0x6E8904C3: bytes.fromhex("dc51cb1d00cb"),
                                   0x6EA6D000: self.code, 0x6EA75000: bytes(8)})

    def test_guard_addresses(self):
        with self.assertRaisesRegex(ValueError, "overlay image"):
            overlay.combine(self.main, self.code[:-1])
        for address in (0x6E8904C3, 0x6E8904C8, 0x6EA6D000, 0x6EA6D000 + len(self.code) - 1,
                        0x6EA75000, 0x6EA75007):
            i = address - overlay.E085
            self.main[i] ^= 1
            try:
                with self.assertRaisesRegex(ValueError, "img3" if address < 0x6EA60000 else "occupied"):
                    overlay.combine(self.main, self.code)
            finally:
                self.main[i] ^= 1

    def test_reject_partial_base(self):
        ops = json.loads((overlay.ROOT / "builds/e-p3-v27-params.json").read_bytes())["ops"]
        with patch.object(overlay, "source", return_value=ops):
            ops.append(dict(block=0, offset="0x473BE7", new="00"))
            with self.assertRaisesRegex(ValueError, "overlap"):
                overlay.combine(self.main, self.code)
            ops[507]["new"] = "004208fca4705e6060"
            with self.assertRaisesRegex(ValueError, "loader jump"):
                overlay.combine(self.main, self.code)
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                overlay.build()
        with patch.object(overlay, "apply", return_value=(b"", {})), patch.object(overlay, "verify", return_value=["bad pack"]):
            with self.assertRaisesRegex(ValueError, "bad pack"):
                overlay.build()


if __name__ == "__main__":
    unittest.main()
