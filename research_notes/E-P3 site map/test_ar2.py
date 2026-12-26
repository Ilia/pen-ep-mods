"""Guard the combined build against dropped features and accidental overlap."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ar2 as ar


class Combined(unittest.TestCase):
    def test_inputs(self):
        with self.assertRaisesRegex(ValueError, "BODY 1.F"):
            ar.combine((ar.ROOT / "builds/e-p3-v27-ar1.json").read_bytes())
        with patch.object(ar.build_fn, "assemble", return_value=b""):
            with self.assertRaisesRegex(ValueError, "Fn display"):
                ar.build()
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                ar.build()
        with patch.object(ar, "apply", return_value=(b"", {})), patch.object(ar, "verify", return_value=["damage"]):
            with self.assertRaisesRegex(ValueError, "damage"):
                ar.build()

    def test_collision_with_last_picker_byte(self):
        with patch.object(ar.strip, "extend", side_effect=lambda ops, _: ops.append(
                dict(block=0, offset=hex(0x6EA7C7DF - ar.strip.BASE), new="00"))):
            with self.assertRaisesRegex(ValueError, "overlap in block 0"):
                ar.build()

    def test_rebuild(self):
        spec = ar.build()
        self.assertEqual(spec, json.loads((ar.ROOT / "builds/e-p3-v27-ar2.json").read_bytes()))
        self.assertEqual(spec["name"], "e-p3-v27-ar2")
        self.assertIn("#145", spec["description"])
        self.assertNotIn("sha256", spec)
        ops = spec["ops"]
        base = json.loads((ar.ROOT / "builds/e-p3-v27-fn1.json").read_bytes())["ops"]
        self.assertEqual(len(ops), 416)
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.W\0")
        changed = {int(old["offset"], 16) + ar.strip.BASE for old, new in zip(base, ops) if old != new}
        self.assertEqual(changed, {0x6EA7F000, 0x6EA7E3D0, 0x6EA6CA00})
        self.assertEqual(ops[343:390], base[343:390])
        self.assertEqual(bytes.fromhex(ops[390]["new"]), ar.build_fn.assemble(refresh=True))


if __name__ == "__main__":
    unittest.main()
