"""Keep the preview trial limited to one timer entry and the BODY label."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mist_revision as trial


class Mist(unittest.TestCase):
    def test_rebuild(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        saved = (builds / "e-p3-v27-controls-mist.json").read_bytes()
        self.assertEqual(sha256(saved).hexdigest(), "ae87d3bf8c95cec17fa5bd231248755a554c36a59a5ad107c603afc0073140f3")
        self.assertEqual(spec, json.loads(saved))
        old = json.loads((builds / "e-p3-v27-controls-steady.json").read_bytes())["ops"]
        self.assertEqual(len(spec["ops"]), len(old) + 1)
        self.assertEqual([i for i, op in enumerate(old) if op != spec["ops"][i]], [8])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.R\0")
        timer = spec["ops"][-1]
        self.assertEqual((timer["block"], int(timer["offset"], 16), timer["expect"], timer["new"]),
                         (0, 0x3E22B4, "d8188a6e", "4b198a6e"))

    def test_damaged_sources(self):
        with patch.object(trial, "PARENT", "0" * 64), self.assertRaisesRegex(ValueError, "unexpected source"):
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
            with self.assertRaisesRegex(ValueError, "BODY 1.R differs"):
                trial.build()

    def test_overlap_rejected_before_packing(self):
        with patch.object(trial, "checked", return_value=trial.source("e-p3-v27-controls-steady", trial.PARENT)[8]), \
                patch.object(trial, "apply") as pack, self.assertRaisesRegex(ValueError, "overlap"):
            trial.build()
        pack.assert_not_called()


if __name__ == "__main__":
    unittest.main()
