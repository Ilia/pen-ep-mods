"""The Movie trial adds only the effect 83 dispatch and its standby guard."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten_movie as trial


class Movie(unittest.TestCase):
    def test_preserve_mount_trial(self):
        builds = trial.ROOT / "builds"
        parent = json.loads((builds / "e-p3-v27-ten-mount.json").read_bytes())
        spec = trial.build()
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-ten-movie.json").read_bytes()))
        self.assertEqual(spec["ops"][:-2], parent["ops"])
        table, code = spec["ops"][-2:]
        self.assertEqual((int(table["offset"], 16), table["expect"], table["new"]),
                         (0x3E22EC, "ed188a6e", "0077a76e"))
        self.assertEqual(int(code["offset"], 16), 0x4762E0)
        self.assertEqual(len(bytes.fromhex(code["new"])), 42)
        self.assertEqual(code["expect_sha256"], sha256(b"\xff" * 42).hexdigest())

    def test_scan_only_changes_the_counter_operand(self):
        builds = trial.ROOT / "builds"
        movie = json.loads((builds / "e-p3-v27-ten-movie.json").read_bytes())
        scan = trial.build(scan=True)
        self.assertEqual(scan, json.loads((builds / "e-p3-v27-ten-scan.json").read_bytes()))
        self.assertEqual([i for i, op in enumerate(movie["ops"]) if op != scan["ops"][i]], [655])
        old = bytearray.fromhex(movie["ops"][655]["new"])
        old[0x40B:0x40F] = bytes.fromhex("df220200")
        self.assertEqual(scan["ops"][655]["new"], old.hex())

    def test_reject_unrecognised_counter(self):
        ops = trial.source("e-p3-v27-ten-mount", trial.PARENT)
        trial.scan_budget(ops)
        self.assertEqual(bytes.fromhex(ops[655]["new"])[0x409:0x411], bytes.fromhex("fcc8df220200c503"))
        with self.assertRaisesRegex(ValueError, "reader deadline"):
            trial.scan_budget(ops)
        ops = trial.source("e-p3-v27-ten-mount", trial.PARENT)
        ops[655]["offset"] = "0x4723E1"
        with self.assertRaisesRegex(ValueError, "reader deadline"):
            trial.scan_budget(ops)

    def test_guards(self):
        with patch.object(trial, "PARENT", ""), self.assertRaisesRegex(ValueError, "unexpected source"):
            trial.combine(b"")
        with patch.object(trial, "standby", return_value=b""), self.assertRaisesRegex(ValueError, "standby code"):
            trial.combine(b"")
        with self.assertRaisesRegex(ValueError, "0x6e9e370c"):
            trial.combine(b"")
        main = bytearray(b"\xff" * (0x4762E0 + 41))
        main[0x3E22EC:0x3E22F0] = bytes.fromhex("ed188a6e")
        with self.assertRaisesRegex(ValueError, "0x6ea77700"):
            trial.combine(main)
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()
        with patch.object(trial, "apply", return_value=(b"bad", [])), \
                patch.object(trial, "verify", return_value=["bad pack"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad pack"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "Movie image"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
