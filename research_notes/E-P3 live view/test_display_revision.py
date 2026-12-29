"""Keep the 1.H controls and confine the display trial to four edits."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import display_revision as trial


def spec(suffix):
    return json.loads((trial.ROOT / "builds" / f"e-p3-v27-controls-{suffix}.json").read_bytes())


class Display(unittest.TestCase):
    def test_rebuild(self):
        result = trial.build()
        self.assertEqual(result, spec("display"))
        ops = result["ops"]
        self.assertEqual(len(ops), 596)
        self.assertEqual([i for i, old in enumerate(spec("live")["ops"]) if ops[i] != old], [8, 515])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.J\0")
        self.assertEqual(ops[-1]["new"], "dc11c99fffcb")
        self.assertEqual(len(bytes.fromhex(ops[-2]["new"])), 51)
        self.assertEqual(len(bytes.fromhex(ops[515]["new"])), 3040)

    def test_rejects_unexpected_code(self):
        for index, message in [(390, "Fn pending"), (515, "1.H overlay")]:
            ops = spec("live")["ops"]
            ops[index]["new"] = ops[index]["new"][:-2]
            with self.assertRaisesRegex(ValueError, message):
                trial.revise(b"", ops)
        with patch.object(trial, "transition", return_value=b""):
            with self.assertRaisesRegex(ValueError, "selector transition"):
                trial.revise(b"", spec("live")["ops"])
        with patch.object(trial, "link", side_effect=[trial.link(marks=True, live=True), b""]):
            with self.assertRaisesRegex(ValueError, "LCD overlay"):
                trial.revise(b"", spec("live")["ops"])

    def test_occupied_and_wrong_sites(self):
        main = bytearray(b"\xff" * 0xA6EFD5)
        main[-6:] = bytes.fromhex("f8b8263ef1e1")
        for offset, address in [(0x46BBE0 + 3039, "6ea6d000"), (0x46B8E0 + 50, "6ea6cd00"), (-1, "6f0703ef")]:
            main[offset] ^= 1
            with self.assertRaisesRegex(ValueError, address):
                trial.revise(main, spec("live")["ops"])
            main[offset] ^= 1
        ops = spec("live")["ops"]
        ops.append(dict(block=0, offset="0x46B8E0", new="00"))
        with self.assertRaisesRegex(ValueError, "overlap"):
            trial.revise(main, ops)

    def test_repack_errors(self):
        with patch.object(trial.controls_revision, "build", return_value=spec("live")), \
                patch.object(trial, "revise"), patch.object(trial, "apply", return_value=(b"", {})), \
                patch.object(trial, "verify", return_value=["checksum"]) as verify:
            with self.assertRaisesRegex(ValueError, "checksum"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "differs from the display trial"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
