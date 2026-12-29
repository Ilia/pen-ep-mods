from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_e108 as gate


class Packed(unittest.TestCase):
    report = """TAP version 13
ok 1 - stock
ok 2 - candidate
1..2
# tests 2
# suites 0
# pass 2
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 9182
"""

    def test_complete_report(self):
        names = ["candidate", "stock"]
        gate.verify(self.report, names)
        with self.assertRaises(ValueError):
            gate.verify(self.report.replace("candidate", "stock"), ["stock", "stock"])
        with self.assertRaises(ValueError):
            gate.verify("1..0\n# tests 0\n# suites 0\n# pass 0\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n", [])
        for line in self.report.splitlines()[1:-1]:
            for replacement in ["", line + "\n" + line, line[:-1] + "1"]:
                with self.subTest(line=line, replacement=replacement), self.assertRaises(ValueError):
                    gate.verify(self.report.replace(line, replacement), names)
        for bad in ["not ok 1 - failure\n", "Bail out! stopped\n", self.report]:
            with self.assertRaises(ValueError):
                gate.verify(bad + self.report, names)
        for bad in ["ok 1 - candidate", "ok 2 - stock", "ok 2 - candidate # SKIP", "ok 2 - file.test.mjs"]:
            with self.assertRaises(ValueError):
                gate.verify(self.report.replace("ok 2 - candidate", bad), names)

    def test_isolation(self):
        overrides = dict(E108_EXTRA="allow", E085_STOCK="fake", E126_IMAGE="test", E101_IMG="1",
                         NODE_OPTIONS="--import probe", OM_EMU_MODEL="E101", PATH="/bin")
        with patch.dict(os.environ, overrides, clear=True):
            env = gate.packed_env(Path("/candidate"))
        self.assertEqual(env.pop("PATH"), "/bin")
        fields = "FILM TONE SOFT BLEND PREVIEW DRIVE ASPECT DESCRIPTION STILLS".split()
        self.assertEqual(env, {f"E108_{field}_IMAGE": "/candidate" for field in fields})

    def test_process_and_image(self):
        tests = {"pair": ("boot shutter", ["stock", "candidate"])}
        report = self.report.replace(" - ", " - E108: ")
        with tempfile.TemporaryDirectory() as root, patch.object(gate, "GROUPS", tests), \
                patch.object(gate.subprocess, "run") as run, patch("builtins.print"), \
                patch.object(gate, "STOCK", Path(root) / "stock"), \
                patch.object(gate, "STOCK_SHA256", sha256(b"stock").hexdigest()):
            gate.STOCK.write_bytes(b"stock")
            image = Path(root) / "candidate"
            image.write_bytes(b"first")
            run.return_value = subprocess.CompletedProcess([], 0, report)
            gate.replay(image)
            args = run.call_args.args[0]
            self.assertEqual([p.name for p in args[-2:]], ["boot.test.mjs", "shutter.test.mjs"])
            self.assertEqual(args[1:-2], ["--test", "--test-concurrency=1", "--test-reporter=tap",
                                          r"--test-name-pattern=^(E108:\ stock|E108:\ candidate)$"])
            self.assertEqual(run.call_args.kwargs["env"]["E108_STILLS_IMAGE"], str(image))
            run.return_value = subprocess.CompletedProcess([], 1, report)
            with self.assertRaises(subprocess.CalledProcessError):
                gate.replay(image)
            run.return_value = subprocess.CompletedProcess([], 0, report.replace("candidate", "stock"))
            with self.assertRaisesRegex(ValueError, "TAP"):
                gate.replay(image)

            def change(*args, **kwargs):
                image.write_bytes(b"other")
                return subprocess.CompletedProcess([], 0, report)

            run.side_effect = change
            with self.assertRaisesRegex(ValueError, "image changed"):
                gate.replay(image)
            with patch.object(gate, "STOCK", image), self.assertRaisesRegex(ValueError, "stock"):
                gate.replay(image)

    def test_shortcuts_are_additive(self):
        tests = {"prior": ("boot", ["stock", "candidate"])}
        report = self.report.replace(" - ", " - E108: ")
        titles = gate.BUTTONS[1]
        self.assertEqual(len(set(titles)), 12)
        self.assertEqual(len(titles), 12)
        with tempfile.TemporaryDirectory() as root, patch.object(gate, "GROUPS", tests), \
                patch.object(gate.subprocess, "run") as run, patch("builtins.print"), \
                patch.object(gate, "STOCK", Path(root) / "stock"), \
                patch.object(gate, "STOCK_SHA256", sha256(b"stock").hexdigest()):
            gate.STOCK.write_bytes(b"stock")
            image = Path(root) / "candidate"
            image.write_bytes(b"shortcuts")
            run.return_value = subprocess.CompletedProcess([], 0, report)
            # A correct stills report repeated for the buttons must fail.
            with self.assertRaisesRegex(ValueError, "TAP"):
                gate.replay(image, shortcuts=True)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(list(tests), ["prior"])
            first, second = run.call_args_list
            self.assertEqual(first.args[0][-1].name, "boot.test.mjs")
            self.assertEqual([p.stem for p in second.args[0][5:]], [
                "fn-picker.test", "fn-dispatch.test", "fn-row.test", "fn-default.test",
                "fn-assign.test", "fn-selector.test"])
            for call in (first, second):
                for name in ("PICKER", "ACTIONS", "SELECTOR", "DESCRIPTION", "STILLS"):
                    self.assertEqual(call.kwargs["env"][f"E108_{name}_IMAGE"], str(image))


if __name__ == "__main__":
    unittest.main()
