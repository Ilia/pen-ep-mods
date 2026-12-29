"""Check the menu candidate against the previously replayed virtual flash edits."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_menu as menu
from make import part
from row_popup import probe


class Menu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = menu.link(menu=True)
        cls.main = bytearray((menu.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        cls.rows = menu.menu_ops(cls.main, menu.link_popup(), menu.link_text())

    def test_rebuild(self):
        result = menu.build()
        builds = menu.ROOT / "builds"
        self.assertEqual(result, json.loads((builds / "e-p3-v27-menu.json").read_bytes()))
        ops = result["ops"]
        base = json.loads((builds / "e-p3-v27-meter.json").read_bytes())["ops"]
        self.assertEqual([i for i, edit in enumerate(base) if ops[i] != edit], [8, 517, 518])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.B\0")
        self.assertEqual(bytes.fromhex(ops[517]["new"]), self.code)
        self.assertEqual(bytes.fromhex(ops[518]["new"]), bytes(32))
        expected = {0x6E733DDE: "dca2923300", 0x6E734370: "dc408d3300cb", 0x6EBC88C3: "dc1d48eaffcbcbcb"}
        expected.update({o["at"]: o["new"] for o in probe(self.main)})
        self.assertEqual(len(ops), 580)
        for edit in ops[len(base):]:
            self.assertEqual(edit["block"], 0)
            data = edit.get("new") or b"".join(part(self.main, p) for p in edit["parts"]).hex()
            self.assertEqual(data, expected.pop(0x6E601420 + int(edit["offset"], 16)))
        self.assertFalse(expected)

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "switched overlay"):
            menu.combine(self.main, self.code[:-1], self.rows)
        for at, length in [(0x6EA6D000, 2410), (0x6EA75000, 32), (0x6E733DDE, 5),
                           (0x6E734370, 6), (0x6EBC88C3, 8)]:
            for offset in [at - 0x6E601420, at - 0x6E601420 + length - 1]:
                self.main[offset] ^= 1
                try:
                    with self.assertRaisesRegex(ValueError, "Custom Menu bytes"):
                        menu.combine(self.main, self.code, self.rows)
                finally:
                    self.main[offset] ^= 1
        with self.assertRaisesRegex(ValueError, "overlap"):
            menu.combine(self.main, self.code, [dict(block=0, offset="0x473bff", new="00")])
        with patch.object(Path, "read_bytes", return_value=b""), self.assertRaisesRegex(ValueError, "stock E085"):
            menu.build()
        with patch.object(menu, "apply", return_value=(b"", {})), patch.object(menu, "verify", return_value=["bad pack"]):
            with self.assertRaisesRegex(ValueError, "bad pack"):
                menu.build()


if __name__ == "__main__":
    unittest.main()
