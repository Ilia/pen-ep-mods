"""Verify the boundaries of the two Face Priority display calls and their data."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face_display as display


class Display(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = bytearray((display.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        cls.base = json.loads((display.ROOT / "builds/e-p3-v27-menu.json").read_bytes())["ops"]
        cls.code = display.link()

    def test_calls(self):
        edits = display.display_ops(self.main, self.base, self.code)
        self.assertEqual(len(edits), 8)
        self.assertEqual(len(self.code), 49)
        self.assertEqual([(o["block"], int(o["offset"], 16), o["new"]) for o in edits[5:]], [
            (0, 0x279529, self.code.hex()),
            (0, 0x2CC41B, "dd0ed1faff8008"),
            (0, 0x2CC662, "ddc7cefaff8008cbcb"),
        ])

    def test_conflicts(self):
        with self.assertRaisesRegex(ValueError, "display code"):
            display.display_ops(self.main, self.base, self.code[:-1])
        with self.assertRaisesRegex(ValueError, "overlap"):
            display.display_ops(self.main, self.base + [dict(block=0, offset="0x279559", new="00")], self.code)
        with patch.object(display.face, "link", return_value=display.face.link()):
            for address, length in [(0x6E87A949, 49), (0x6E8CD83B, 7), (0x6E8CDA82, 9),
                                    (0x6EA18020, 8), (0x6EA15E30, 20), (0x6EA14DD8, 320), (0x6EA0E908, 20)]:
                for i in range(address - 0x6E601420, address - 0x6E601420 + length):
                    self.main[i] ^= 1
                    try:
                        with self.assertRaisesRegex(ValueError, "unexpected"):
                            display.display_ops(self.main, self.base, self.code)
                    finally:
                        self.main[i] ^= 1


if __name__ == "__main__":
    unittest.main()
