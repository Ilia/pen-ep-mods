"""Check the compact meter against the stock E085 font and the 1.U parent."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact_revision as trial


def glyph(resources, at, width):
    """Decode the 32-row format-9 cell into two-bit coverage samples."""
    if resources[at:at + 4] != bytes((31, (width - 1) << 4, 0, 9)):
        raise ValueError("unexpected E085 glyph")
    pixels = []
    for run in resources[at + 4:at + 4 + 32 * width]:
        pixels.extend([run >> 6] * (1 + (run & 63)))
        if len(pixels) == 32 * width:
            return [pixels[i:i + width] for i in range(0, len(pixels), width)]
    raise ValueError("invalid E085 runs")


def caption(resources):
    # Sample the 19 ink rows into ten plane rows. Two blank columns
    # separate letters. Round half-covered pixels to white.
    rows = [0] * 10
    for at, width, shift in [(0x725393, 14, 17), (0x724DD1, 13, 8), (0x725061, 12, 0)]:
        cell = glyph(resources, at, width)
        for y in range(10):
            top = 7 + round(y * 17 / 9)
            for x in range(0, width, 2):
                ink = sum(cell[top][x:x + 2]) + sum(cell[top + 1][x:x + 2])
                if ink >= 6:
                    rows[y] |= 1 << (shift + (width - 1 - x) // 2)
    return pack("<10I", *rows)


class Compact(unittest.TestCase):
    def test_rebuild_and_letters(self):
        spec = trial.build()
        builds = trial.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-controls-compact.json").read_bytes()))
        parent = json.loads((builds / "e-p3-v27-controls-preview.json").read_bytes())["ops"]
        self.assertEqual([i for i, pair in enumerate(zip(parent, spec["ops"], strict=True))
                          if pair[0] != pair[1]], [8, 515])
        self.assertEqual(bytes.fromhex(spec["ops"][8]["new"]).decode("utf-16le"), "%X.Y\0")
        code = bytes.fromhex(spec["ops"][515]["new"])
        self.assertEqual(sha256(code).hexdigest(), trial.OVERLAY)
        self.assertLessEqual(len(code), 4096)  # aspect badges start at 0x6EA6E000
        resources = trial.unpack((trial.ROOT / "firmware" / spec["stock"]).read_bytes())[0][1].code
        self.assertIn(caption(resources), code)

    def test_bad_inputs(self):
        for key, message in [("PARENT", "unexpected source"), ("OVERLAY", "compact meter overlay")]:
            with patch.object(trial, key, "0" * 64), self.assertRaisesRegex(ValueError, message):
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
            with self.assertRaisesRegex(ValueError, "BODY 1.Y differs"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
