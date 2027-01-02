"""Check the camera correction against the installed 2.7 spec."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten_position as trial


class Positioned(unittest.TestCase):
    def test_rebuild(self):
        result = trial.build()
        builds = trial.ROOT / "builds"
        self.assertEqual(result, json.loads((builds / "e-p3-v27-ten-position.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-ten-count.json").read_bytes())["ops"]
        ops = result["ops"]
        self.assertEqual(len(ops), len(parent) + 2)
        self.assertEqual([i for i, pair in enumerate(zip(ops, parent)) if pair[0] != pair[1]], [517])
        self.assertEqual([int(ops[i]["offset"], 16) for i in [517, -2, -1]], [0x46bbe0, 0x46b960, 0x29be12])
        self.assertEqual([len(bytes.fromhex(ops[i]["new"])) for i in [517, -2, -1]], [4044, 640, 23])
        self.assertIn(bytes.fromhex(ops[-2]["new"])[:612], bytes.fromhex(parent[517]["new"]))

    def test_reject_changed_sources(self):
        main = (trial.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
        for name, error in [("PARENT", "unexpected source"), ("LINKED", "unexpected positioned")]:
            with patch.object(trial, name, ""), self.assertRaisesRegex(ValueError, error):
                trial.combine(main)
        for at in [0x46b960, 0x46bbe0 + 4043, 0x29be12]:
            bad = bytearray(main)
            bad[at] ^= 1
            with self.assertRaisesRegex(ValueError, "unexpected Custom Menu bytes"):
                trial.combine(bad)

    def test_repack_guards(self):
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()
        with patch.object(trial, "apply", return_value=(b"broken", [])), \
                patch.object(trial, "verify", return_value=["bad edits"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad edits"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "unexpected positioned BODY"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
