"""Keep Group 2 separate from both generations of the LUT reader."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_controls as trial


def spec(name):
    return json.loads((trial.ROOT / "builds" / f"e-p3-v27{name}.json").read_bytes())


class Controls(unittest.TestCase):
    def test_group_two(self):
        result = trial.build()
        self.assertEqual(result, spec("-controls"))
        ops = result["ops"]
        camera = spec("-vignette-font")["ops"]
        self.assertEqual([i for i, old in enumerate(camera) if ops[i] != old],
                         [8, 268, 270, 274, 276, 280, 282, 390, 392, 395, 405, 410, 416, 417])
        self.assertTrue(ops[392]["parts"][0]["hex"].startswith(camera[392]["parts"][0]["hex"]))
        self.assertTrue(ops[395]["new"].startswith(camera[395]["new"]))
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.G\0")
        self.assertEqual(ops[510], spec("")["ops"][510])
        self.assertEqual(len(ops), 594)
        main = {int(o["offset"], 16): o for o in ops if not o["block"]}
        self.assertEqual(main[0x4773F0]["new"], "000000")
        for at in (0x108C93, 0x299D33, 0x193366, 0x476FE0, 0x4774E0, 0x4704E0, 0x4723E0, 0x4731E0):
            self.assertNotIn(at, main)

    def test_refuses_wrong_inputs_and_drift(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                trial.build()
        with patch.object(trial, "combine", return_value=[]), patch.object(trial, "apply", return_value=(b"", {})):
            with patch.object(trial, "verify", return_value=["checksum"]):
                with self.assertRaisesRegex(ValueError, "checksum"):
                    trial.build()
            with patch.object(trial, "verify", return_value=[]):
                with self.assertRaisesRegex(ValueError, "differs from the controls trial"):
                    trial.build()

    def test_overlap_and_occupied_resume(self):
        ops = spec("-sa")["ops"]
        main = bytearray(b"\xff" * 0x475BEE)
        with patch.object(trial, "before_bank", return_value=ops), patch.object(trial.aspect_badges, "install"):
            main[-1] = 0
            with self.assertRaisesRegex(ValueError, "0x6ea77000"):
                trial.combine(main, b"")
            main[-1] = 255
            ops.append(ops[8].copy())
            with self.assertRaisesRegex(ValueError, "overlap"):
                trial.combine(main, b"")


if __name__ == "__main__":
    unittest.main()
