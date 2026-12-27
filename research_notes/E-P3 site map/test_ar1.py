"""Checks specific to the combined image. test_aspect.py covers the patch generator."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ar1 as ar


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads((ar.ROOT / "builds/e-p3-v27-ibis.json").read_text())
        cls.ops = ar.aspect_ops.build(ar.body("e085")).ops + ar.aspect_ops.texts(ar.block1())

    def test_refuse_conflicts_and_incomplete_edits(self):
        with self.assertRaisesRegex(ValueError, "stabiliser"):
            ar.combine({"ops": self.base["ops"][:-1]}, self.ops)
        with self.assertRaisesRegex(ValueError, "incomplete aspect"):
            ar.combine(self.base, self.ops[:-1])
        # Overlap the last byte of a base op, including a no-op write.
        for addr in (0x2790fc, 0x4ef, 0x47dbe9, 0xa56f09):
            bad = dict(self.ops[0], offset=hex(addr), new="00", expect="00")
            with self.assertRaisesRegex(ValueError, f"overlap in block 0 at {addr:#x}"):
                ar.combine(self.base, [bad, *self.ops[1:]])

    def test_base_marker_replaced_and_guards_preserved(self):
        merged = ar.combine(self.base, self.ops)
        self.assertEqual(len(merged), 343)
        self.assertEqual(merged[:7], self.base["ops"][2:])
        patches = {(op["block"], int(op["offset"], 16)): bytes.fromhex(op["new"]) for op in merged}
        self.assertNotIn((0, 0x8feda0), patches)
        self.assertEqual(patches[0, 0x4ea], bytes.fromhex("fccd0000a86e"))
        addr = int.from_bytes(patches[0, 0xa56f06], "little")
        self.assertEqual(addr, 0x6ea7f000)
        self.assertEqual(patches[0, addr - 0x6e601420].decode("utf-16le"), "%X.A\0")
        for old, new in zip(self.ops, merged[10:], strict=True):
            self.assertNotIn("part", new)
            self.assertNotIn("address", new)
            self.assertEqual(patches[old["block"], int(old["offset"], 16)], bytes.fromhex(old["new"]))
            data = bytes.fromhex(old["expect"])
            if len(data) > 16:
                self.assertNotIn("expect", new)
                self.assertEqual(new["expect_sha256"], hashlib.sha256(data).hexdigest())
            else:
                self.assertEqual(new["expect"], old["expect"])

    def test_bad_stock_and_verification_failure(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                ar.build()
        main = ar.body("e085")
        stale = bytes([main.b0[0] ^ 1]) + main.b0[1:]
        with patch.object(ar, "body", return_value=type(main)(main.name, stale, main.base)):
            with self.assertRaisesRegex(ValueError, "block 0"):
                ar.build()
        texts = ar.block1()
        with patch.object(ar, "block1", return_value=bytes([texts[0] ^ 1]) + texts[1:]):
            with self.assertRaisesRegex(ValueError, "block 1"):
                ar.build()
        with patch.object(ar, "apply", return_value=(b"", {})), patch.object(ar, "verify", return_value=["bad"]):
            with self.assertRaisesRegex(ValueError, "bad"):
                ar.build()

    def test_rebuild(self):
        spec = ar.build()
        self.assertEqual(spec, json.loads((ar.ROOT / "builds/e-p3-v27-ar1.json").read_text()))
        self.assertIn("#145", spec["description"])
        self.assertEqual(spec["name"], "e-p3-v27-ar1")
        self.assertEqual(spec["stock"], self.base["stock"])
        self.assertEqual(spec["stock_sha256"], self.base["stock_sha256"])


if __name__ == "__main__":
    unittest.main()
