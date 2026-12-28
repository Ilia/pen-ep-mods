"""Check the entire difference from the camera-tested 1.7 base."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_loadprobe as probe


class LoadProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (probe.ROOT / "builds/e-p3-no-ibis-v17.json").read_bytes()
        cls.stock = (probe.ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN").read_bytes()

    def test_only_three_changes(self):
        spec = probe.build(self.stock, self.source)
        self.assertEqual(spec, json.loads((probe.ROOT / "builds/e-p3-v27-loadprobe.json").read_bytes()))
        self.assertEqual(spec["sha256"], "16cdbe3847e32df0dcfb70d1e4f1634b67fa42cfc2b25b386c62cc3cf6f4b60c")
        self.assertEqual(spec["name"], "e-p3-v27-loadprobe")
        base = json.loads(self.source)["ops"]
        self.assertEqual(spec["ops"][:3], base[:3])
        pointer, bound, marker = spec["ops"][3:]
        self.assertEqual([int(o["offset"], 16) + 0x6E601420 for o in (pointer, bound, marker)],
                         [0x6F058326, 0x6E60190A, 0x6EA7F000])
        self.assertEqual(bytes.fromhex(pointer["new"]), (0x6EA7F000).to_bytes(4, "little"))
        self.assertEqual(bytes.fromhex(bound["new"]), b"\xfc\xcd" + (0x6EA80000).to_bytes(4, "little"))
        self.assertEqual(bytes.fromhex(marker["new"]).decode("utf-16le"), "%X.P\0")

    def test_reject_bad_inputs_and_pack(self):
        with self.assertRaisesRegex(ValueError, "spec"):
            probe.build(self.stock, b"{}")
        with self.assertRaisesRegex(ValueError, "stock"):
            probe.build(b"", self.source)
        with patch.object(probe, "apply", return_value=(b"", {})):
            with self.assertRaisesRegex(ValueError, "reproduce"):
                probe.build(self.stock, self.source)
        with patch.object(probe, "verify", return_value=["bad pack"]):
            with self.assertRaisesRegex(ValueError, "bad pack"):
                probe.build(self.stock, self.source)
        with patch.object(probe, "CAMERA_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "BODY 1.P did not reproduce"):
                probe.build(self.stock, self.source)


if __name__ == "__main__":
    unittest.main()
