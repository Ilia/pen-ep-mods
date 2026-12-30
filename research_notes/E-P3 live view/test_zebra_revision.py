"""Check the pinned 1.J to 1.K change and reject damaged inputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zebra_revision as trial


class Zebra(unittest.TestCase):
    def test_steady_rebuild(self):
        spec = trial.build(steady=True)
        builds = trial.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-steady.json").read_bytes()))
        old = json.loads((builds / "e-p3-v27-controls-zebra.json").read_bytes())
        self.assertEqual(len(spec["ops"]), len(old["ops"]))
        self.assertEqual([i for i, op in enumerate(spec["ops"]) if op != old["ops"][i]], [8, 515])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.N\0")
        self.assertEqual(sha256(bytes.fromhex(spec["ops"][515]["new"])).hexdigest(), trial.STEADY_OVERLAY)

    def test_steady_pins(self):
        for key, message in [("STEADY_PARENT", "unexpected source"), ("STEADY_OVERLAY", "LCD marks overlay")]:
            with patch.object(trial, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
                trial.build(steady=True)
        with patch.object(trial, "apply", return_value=(b"damaged", {})), \
                patch.object(trial, "verify", return_value=[]), \
                self.assertRaisesRegex(ValueError, "BODY 1.N differs"):
            trial.build(steady=True)

    def test_rebuild(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-zebra.json").read_bytes()))
        old = json.loads((builds / "e-p3-v27-controls-display.json").read_bytes())
        self.assertEqual(len(spec["ops"]), len(old["ops"]))
        self.assertEqual([i for i, op in enumerate(spec["ops"]) if op != old["ops"][i]], [8, 515])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.K\0")
        self.assertEqual(trial.link(marks=True, live=True, bus=True).hex(), old["ops"][515]["new"])
        code = bytes.fromhex(spec["ops"][515]["new"])
        self.assertEqual(len(code), 2988)
        self.assertEqual(sha256(code).hexdigest(), trial.OVERLAY)

    def test_pins(self):
        for key, message in [("PARENT", "unexpected source"), ("OVERLAY", "LCD marks overlay")]:
            with patch.object(trial, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
                trial.build()
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock 1.6"):
            trial.build()

    def test_repack(self):
        with patch.object(trial, "apply", return_value=(b"damaged", {})), \
                patch.object(trial, "verify", return_value=["trailer"]) as verify:
            with self.assertRaisesRegex(ValueError, "trailer"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "differs from the Zebra trial"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
