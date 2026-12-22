"""Check the camera trial's provenance and reject misplaced or overlapping code."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_crop as crop


class Crop(unittest.TestCase):
    def test_only_the_screen_aid_body_changes(self):
        def load(suffix):
            return json.loads((crop.ROOT / f"builds/e-p1-v{suffix}.json").read_text())

        trial = load("27-crop")
        self.assertEqual(trial["name"], crop.NAME)
        self.assertEqual(trial["stock_sha256"], load("26")["stock_sha256"])
        # Use the real parts, without needing firmware in source-only tests.
        with patch.object(crop.make, "apply", return_value=(b"wrong base", {})):
            with self.assertRaisesRegex(SystemExit, "control"):
                crop.control(b"")
            with patch.object(crop, "CONTROL", hashlib.sha256(b"wrong base").hexdigest()):
                before = crop.control(b"")
        self.assertEqual(len(before), 493)
        self.assertEqual(len(before), len(trial["ops"]))
        changes = [(a,b) for a,b in zip(before, trial["ops"]) if a != b]
        self.assertEqual(len(changes), 1)
        for op in changes[0]:
            self.assertEqual(crop.merge_specs.span(op)[:2], (0, 0x24ae0))
        self.assertEqual(len(bytes.fromhex(changes[0][0]["new"])), 561)

    def test_conflicting_parts_never_reach_the_builder(self):
        with patch.object(crop.merge_specs,"merge",return_value=([],{"conflicts":["overlap"]})):
            with self.assertRaisesRegex(SystemExit, "overlap"):
                crop.control(b"")

    def test_only_erased_code_in_the_screen_aids_slot(self):
        with patch.object(crop.subprocess, "run"), patch.object(Path, "read_bytes", return_value=b"elf"), \
                patch.object(crop.make, "unpack", return_value=([SimpleNamespace(code=b"stock")],)), \
                patch.object(crop.elf_ops, "to_ops") as to_ops:
            def assemble(n, **overrides):
                op = dict(block=0, offset="0x24ae0", expect="ff"*n, new="00"*n)
                to_ops.return_value = [op | overrides]
                return crop.assemble(b"")

            for n in (562, 0xc00):
                self.assertEqual(len(assemble(n)["new"]), 2*n)
            for n in (561,0xc01):
                with self.assertRaises(SystemExit):
                    assemble(n)
            for edit in ({"block":1},{"offset":"0x24ae1"},{"expect":"00"+"ff"*753}):
                with self.assertRaises(SystemExit):
                    assemble(754, **edit)

    def test_wrong_stock_overlaps_and_failed_verification(self):
        with TemporaryDirectory() as tmp, patch.object(crop, "ROOT", Path(tmp)):
            builds, firmware = Path(tmp,"builds"), Path(tmp,"firmware")
            builds.mkdir()
            firmware.mkdir()
            (builds/"e-p1-v26.json").write_text(json.dumps({
                "stock":"stock", "stock_sha256":hashlib.sha256(b"original").hexdigest()}))
            (firmware/"stock").write_bytes(b"incorrect")
            with self.assertRaisesRegex(SystemExit, "stock"):
                crop.build()
            (firmware/"stock").write_bytes(b"original")
            op = dict(block=0,offset="0x24ae0",new="00")
            with patch.object(crop,"control") as parts, patch.object(crop,"assemble",return_value=op), \
                    patch.object(crop.make,"apply",return_value=(b"candidate",{})), \
                    patch.object(crop.make,"verify",return_value=["mismatch"]) as verify:
                for ops in ([],[op,op]):
                    parts.return_value = ops
                    with self.assertRaises(ValueError):
                        crop.build()
                parts.return_value = [op | {"new":"ff"}]
                with self.assertRaisesRegex(SystemExit,"mismatch"):
                    crop.build()
                verify.return_value = []
                self.assertEqual(crop.build()["sha256"],hashlib.sha256(b"candidate").hexdigest())


if __name__ == "__main__":
    unittest.main()
