"""Keep the reader immutable and verify the controls upgrade independently."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten_count as trial


def spec(name):
    return json.loads((trial.ROOT / "builds" / f"e-p3-v27-{name}.json").read_bytes())


class Combined(unittest.TestCase):
    def test_rebuild(self):
        result = trial.build()
        self.assertEqual(result, spec("ten-count"))
        old = spec("ten")["ops"]
        controls = spec("controls-count")["ops"]
        base = spec("controls-live")["ops"]
        ops = result["ops"]
        self.assertEqual([op["offset"] for op, parent in zip(ops, old) if op != parent],
                         ["0x46BBE0", "0x473BE0"])
        self.assertEqual(ops[len(old):], [op for op in controls if op not in base][3:])
        self.assertEqual(bytes.fromhex(ops[518]["new"]), bytes(44))
        self.assertLessEqual(len(bytes.fromhex(ops[517]["new"])), 4096)
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "2.7\0\0")

    def test_dependencies(self):
        for key, reason in [("TEN", "unexpected source"), ("COUNT", "unexpected source"),
                            ("OVERLAY", "unexpected ten-slot")]:
            with patch.object(trial, key, "0" * 64), self.assertRaisesRegex(ValueError, reason):
                trial.combine((trial.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()

    def test_repack_guards(self):
        with patch.object(trial, "apply", return_value=(b"damaged", [])), \
                patch.object(trial, "verify", return_value=["unexpected bytes"]) as verify:
            with self.assertRaisesRegex(ValueError, "unexpected bytes"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "unexpected combined"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
