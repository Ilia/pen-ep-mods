"""The all-slot preview trial must preserve every 1.R edit except the label."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preview_revision as trial


class Preview(unittest.TestCase):
    def test_rebuild(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        saved = (builds / "e-p3-v27-controls-preview.json").read_bytes()
        self.assertEqual(sha256(saved).hexdigest(), "c15c7899e6546801d9b579e25d16facf8df345570e0aae5240f14c2e55a2b297")
        self.assertEqual(spec, json.loads(saved))
        parent = json.loads((builds / "e-p3-v27-controls-mist.json").read_bytes())["ops"]
        self.assertEqual([i for i, op in enumerate(parent) if op != spec["ops"][i]], [8])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.U\0")
        added = spec["ops"][len(parent):]
        self.assertEqual([(op["block"], int(op["offset"], 16), op["expect"], op["new"]) for op in added],
                         [(0, offset, old, "4b198a6e") for offset, old in (
                             (0x3E22C8, "eb188a6e"), (0x3E22C4, "fb188a6e"), (0x3E22F8, "1f198a6e"),
                             (0x3E22F4, "0e198a6e"), (0x3E230C, "26198a6e"), (0x3E2320, "39198a6e"))])

    def test_damaged_sources(self):
        with patch.object(trial, "PARENT", "0" * 64), self.assertRaisesRegex(ValueError, "unexpected source"):
            trial.build()
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock 1.6"):
            trial.build()

    def test_wrong_table_or_overlap_stops_before_repack(self):
        with patch.object(trial, "apply") as pack:
            with patch.object(trial, "TIMERS", [(74, 0x6E8A18FB)]), self.assertRaisesRegex(ValueError, "0x6e9e36e8"):
                trial.build()
            with patch.object(trial, "TIMERS", [(69, 0x6E8A18D8)]), self.assertRaisesRegex(ValueError, "overlap"):
                trial.build()
            pack.assert_not_called()

    def test_invalid_repack(self):
        with patch.object(trial, "apply", return_value=(b"bad", {})), \
                patch.object(trial, "verify", return_value=["trailer"]) as verify:
            with self.assertRaisesRegex(ValueError, "trailer"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "BODY 1.U differs"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
