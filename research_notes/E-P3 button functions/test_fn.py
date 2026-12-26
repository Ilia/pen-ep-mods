"""Check the Fn combination, including stock bytes retained by a copy."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_fn as fn


class Buttons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = (fn.ROOT / "builds/e-p3-v27-ar1.json").read_bytes()
        cls.binary = fn.assemble()

    def test_inputs(self):
        with self.assertRaisesRegex(ValueError, "BODY 1.A"):
            fn.combine(self.base[:-1], self.binary)
        with self.assertRaisesRegex(ValueError, "constructor"):
            fn.combine(self.base, self.binary[:-1])
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                fn.build()
        with patch.object(fn, "apply", return_value=(b"", {})), patch.object(fn, "verify", return_value=["damage"]):
            with self.assertRaisesRegex(ValueError, "damage"):
                fn.build()

    def test_intersections(self):
        first = dict(block=0, offset="0x10", parts=[{"copy": "0x200", "length": 8}, {"hex": "0000"}])
        for offset in [16, 23, 24, 25]:
            final = dict(block=0, offset=hex(offset), new="00")
            with self.assertRaisesRegex(ValueError, f"overlap in block 0 at {offset:#x}"):
                fn.check_ranges([first, final])
            with self.assertRaisesRegex(ValueError, "overlap"):
                fn.check_ranges([final, first])
            fn.check_ranges([first, dict(final, block=1)])
        fn.check_ranges([first, dict(block=0, offset="0x1a", new="00")])
        with patch.object(fn.picker, "operations", return_value=[dict(block=0, offset="0x47dbe9", new="00")]):
            with self.assertRaisesRegex(ValueError, "overlap"):
                fn.build()

    def test_rebuild(self):
        spec = fn.build()
        self.assertEqual(spec, json.loads((fn.ROOT / "builds/e-p3-v27-fn1.json").read_bytes()))
        self.assertEqual(spec["name"], "e-p3-v27-fn1")
        self.assertIn("#144", spec["description"])
        self.assertNotIn("sha256", spec)
        ops = spec["ops"]
        self.assertEqual(len(ops), 392)
        old = json.loads(self.base)["ops"]
        self.assertEqual(ops[:8] + ops[9:343], old[:8] + old[9:])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.F\0")
        self.assertEqual(hashlib.sha256(json.dumps(ops[343:-2], sort_keys=True).encode()).hexdigest(),
                         "627582af2050c8cc987dcc69f398031b9994084a3aa60eabfede775470db128e")
        self.assertEqual(int(ops[-1]["offset"], 16), 0xBE7E64)
        self.assertEqual(ops[-1]["expect"], "6205066f")
        entry = int.from_bytes(bytes.fromhex(ops[-1]["new"]), "little")
        self.assertEqual(entry, 0x6EA6CA00)
        self.assertEqual(int(ops[-2]["offset"], 16) + 0x6E601420, entry)
        self.assertEqual(bytes.fromhex(ops[-2]["new"]), self.binary)


if __name__ == "__main__":
    unittest.main()
