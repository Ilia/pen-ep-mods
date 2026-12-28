"""Check the packed GUI hook, its parent and the integration boundary."""
import json
from pathlib import Path
from struct import unpack
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_selector as fn


class Selector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (fn.ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        cls.parent = (fn.ROOT / "builds/e-p5-v27-actions.json").read_bytes()
        cls.code = fn.link_row()

    def test_hook(self):
        result = fn.spec(self.main, self.parent, self.code)
        directory = fn.ROOT / "builds"
        self.assertEqual(result, json.loads((directory / "e-p5-v27-selector.json").read_bytes()))
        ops = result["ops"]
        self.assertEqual(ops[0]["new"], "1.O\0".encode("utf-16le").hex())
        self.assertEqual(ops[1:-2], json.loads(self.parent)["ops"][1:])
        hook, row = ops[-2:]
        self.assertEqual(hook["expect"], "fc83ac062c60")
        self.assertEqual(int(hook["offset"], 16), 0x7eb032cd - 0x7e101020)
        self.assertEqual(unpack("<BiB", bytes.fromhex(hook["new"])), (0xdc, 0x7e126880 - 0x7eb032cd, 0xcb))
        self.assertEqual(int(row["offset"], 16), 0x7e126880 - 0x7e101020)
        self.assertEqual(row["expect"], "ff" * 68)
        self.assertEqual(bytes.fromhex(row["new"]), self.code)
        stills = json.loads((directory / "e-p5-v27-stills.json").read_bytes())
        fn.check_ranges(stills["ops"] + ops[2:])

    def test_refusals(self):
        for i, message in enumerate(["MAIN", "actions", "GUI row"]):
            args = [self.main, self.parent, self.code]
            args[i] = args[i][:-1]
            with self.assertRaisesRegex(ValueError, message):
                fn.spec(*args)
        with patch.object(fn, "SITE", 0x7eb032ce), self.assertRaisesRegex(ValueError, "selector bytes"):
            fn.spec(self.main, self.parent, self.code)
        with patch.object(fn, "ROW", 0x7e126800), self.assertRaisesRegex(ValueError, "overlapping"):
            fn.spec(self.main, self.parent, self.code)


if __name__ == "__main__":
    unittest.main()
