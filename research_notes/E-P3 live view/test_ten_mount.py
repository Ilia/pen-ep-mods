"""The delayed-mount trial must preserve the tested display and all consumers."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten_mount as trial


class Mount(unittest.TestCase):
    def test_worker_only(self):
        builds = trial.ROOT / "builds"
        base = json.loads((builds / "e-p3-v27-ten-native.json").read_bytes())
        spec = trial.build()
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-ten-mount.json").read_bytes()))
        self.assertEqual(len(spec["ops"]), len(base["ops"]))
        self.assertEqual([i for i, op in enumerate(spec["ops"]) if op != base["ops"][i]], [656])
        reader = spec["ops"][656]
        self.assertEqual(int(reader["offset"], 16), 0x4731E0)
        code = bytes.fromhex(reader["new"])
        self.assertEqual(len(code), 131)
        self.assertEqual(reader["expect_sha256"], sha256(b"\xff" * 131).hexdigest())
        original = bytes.fromhex(base["ops"][656]["new"])
        self.assertEqual([i for i, b in enumerate(original) if b != code[i]], [29])

    def test_guards(self):
        with patch.object(trial, "PARENT", ""), self.assertRaisesRegex(ValueError, "unexpected source"):
            trial.combine(b"")
        with patch.object(trial, "worker", return_value=b""), self.assertRaisesRegex(ValueError, "mount worker"):
            trial.combine(b"")
        with self.assertRaisesRegex(ValueError, "0x6ea74600"):
            trial.combine(b"\xff" * (0x4731E0 + 130))
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()
        with patch.object(trial, "apply", return_value=(b"bad", [])), \
                patch.object(trial, "verify", return_value=["bad pack"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad pack"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "mount image"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
