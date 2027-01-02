"""Rebuild the pinned image and bound the differences from the failed camera trial."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten_retest as trial


class Retest(unittest.TestCase):
    def test_rebuild(self):
        spec = trial.build()
        self.assertEqual(spec, json.loads((trial.ROOT / "builds/e-p3-v27-ten-retest.json").read_bytes()))
        previous = trial.source("e-p3-v27-ten-scan", trial.PARENT)
        ops = spec["ops"]
        self.assertEqual([i for i, op in enumerate(ops[:-4]) if op != previous[i]], [568, 655, 656])
        self.assertEqual([int(o["offset"], 16) for o in ops[-4:]], [0x4704ec, 0x472fe0, 0x18856a, 0x2a0499])
        self.assertEqual(ops[-4]["new"], "00000000")
        labels = bytearray.fromhex(previous[568]["new"])
        labels[704:768] = "Show film name. SD 000".encode("utf-16le").ljust(64, b"\0")
        self.assertEqual(ops[568]["new"], labels.hex())
        bank = bytearray.fromhex(previous[655]["new"])
        bank[22:28] = bytes.fromhex("dc6a0c0000cb")
        bank[1035:1039] = (239999).to_bytes(4, "little")
        self.assertEqual(ops[655]["new"], bank.hex())
        self.assertEqual([o["new"] for o in ops[-2:]], ["dc76aa2e00cb", "dc072c1d00"])
        self.assertEqual(sha256(bytes.fromhex(ops[-3]["new"])).hexdigest(),
                         "93d107bd7de5b44f7c29ce81678acb12346978a6313043a34c9f8bc02083f6a7")

    def test_guards(self):
        with patch.object(trial, "PARENT", ""), self.assertRaisesRegex(ValueError, "unexpected source"):
            trial.combine(b"")
        with patch.dict(trial.BODIES, {"e-p3": (0, trial.BODIES["e-p3"][1], "")}), \
                self.assertRaisesRegex(ValueError, "stock E085"):
            trial.build()
        with patch.object(trial, "apply", return_value=(b"bad", [])), \
                patch.object(trial, "verify", return_value=["bad pack"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad pack"):
                trial.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "retest image"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
