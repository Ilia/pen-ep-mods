"""Keep the closing focus frame isolated from the camera-tested 1.U controls."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frame_revision as trial
import smooth_revision as smooth
import count_revision as count


class Frame(unittest.TestCase):
    def test_count(self):
        spec = count.build()
        builds = count.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-count.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-controls-smooth.json").read_bytes())["ops"]
        self.assertEqual([i for i, pair in enumerate(zip(parent, spec["ops"], strict=True))
                          if pair[0] != pair[1]], [8, 515])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.Q\0")
        self.assertLessEqual(len(bytes.fromhex(spec["ops"][515]["new"])), 4096)

    def test_count_inputs(self):
        for key, message in [("PARENT", "unexpected source"), ("OVERLAY", "count overlay")]:
            with patch.object(count, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
                count.build()
        with patch.dict(count.BODIES, {"e-p3": (0, count.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock 1.6"):
            count.build()
        with patch.object(count, "apply", return_value=(b"bad", {})), \
                patch.object(count, "verify", return_value=["trailer"]) as verify:
            with self.assertRaisesRegex(ValueError, "trailer"):
                count.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "BODY 1.Q differs"):
                count.build()

    def test_smooth(self):
        spec = smooth.build()
        builds = smooth.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-smooth.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-controls-frame.json").read_bytes())["ops"]
        ops = spec["ops"]
        self.assertEqual([i for i, pair in enumerate(zip(parent, ops[:-2], strict=True))
                          if pair[0] != pair[1]], [8, 515, 516])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.D\0")
        self.assertLessEqual(len(bytes.fromhex(ops[515]["new"])), 4096)
        self.assertEqual(bytes.fromhex(ops[516]["new"]), bytes(44))
        self.assertEqual(int(ops[-2]["offset"], 16) + 0x6e601420, 0x6f013471)
        self.assertEqual(ops[-2]["new"], "dd8fa9a5fff028")
        self.assertEqual(int(ops[-1]["offset"], 16) + 0x6e601420, 0x6e8904be)
        self.assertEqual(ops[-1]["new"], "dca2d91d00")

    def test_smooth_inputs(self):
        for key, message in [("PARENT", "unexpected source"), ("OVERLAY", "smooth overlay")]:
            with patch.object(smooth, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
                smooth.build()
        with patch.dict(smooth.BODIES, {"e-p3": (0, smooth.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock 1.6"):
            smooth.build()
        with patch.object(smooth, "apply", return_value=(b"bad", {})), \
                patch.object(smooth, "verify", return_value=["trailer"]) as verify:
            with self.assertRaisesRegex(ValueError, "trailer"):
                smooth.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "BODY 1.D differs"):
                smooth.build()

    def test_rebuild(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-frame.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-controls-preview.json").read_bytes())["ops"]
        self.assertEqual([i for i, pair in enumerate(zip(parent, spec["ops"], strict=True))
                          if pair[0] != pair[1]], [8, 515])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.X\0")
        code = bytes.fromhex(spec["ops"][515]["new"])
        self.assertEqual(sha256(code).hexdigest(), trial.OVERLAY)
        self.assertLessEqual(len(code), 4096)  # aspect badges start at 0x6EA6E000
        self.assertNotIn(b"REL\0", code)

    def test_bad_inputs(self):
        for key, message in [("PARENT", "unexpected source"), ("OVERLAY", "focus frame overlay")]:
            with patch.object(trial, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
                trial.build()
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock 1.6"):
            trial.build()

    def test_invalid_repack(self):
        with patch.object(trial, "apply", return_value=(b"bad", {})), \
                patch.object(trial, "verify", return_value=["trailer"]) as verify:
            with self.assertRaisesRegex(ValueError, "trailer"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "BODY 1.X differs"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
