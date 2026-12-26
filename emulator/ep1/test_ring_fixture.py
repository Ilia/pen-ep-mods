"""Check bench selection and failure isolation without running a camera simulator."""
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ring_fixture as fixture


class RingFixture(unittest.TestCase):
    def test_profiles_use_matching_generations(self):
        modules = {
            "scenarios": SimpleNamespace(build=lambda *, v5: "poll" if v5 else "wrong"),
            "scenarios20": SimpleNamespace(timing=lambda t: ("timing", t)),
            "scenarios22": SimpleNamespace(Manual=22, restart=lambda t: ("restart", t),
                                           build=lambda: ("live", 22), faults=lambda: ("faults", 22)),
            "scenarios23": SimpleNamespace(Release=23, build=lambda: "shot", live=lambda: ("live", 23),
                                           faults=lambda: ("faults", 23)),
        }
        with patch.dict(sys.modules, modules):
            self.assertEqual(fixture.scenario("5", "poll"), "poll")
            self.assertEqual(fixture.scenario("23", "capture"), "shot")
            for variant in (22, 23):
                for case in ("live", "restart", "timing", "faults"):
                    self.assertEqual(fixture.scenario(str(variant), case), (case, variant))
            with self.assertRaises(KeyError):
                fixture.scenario("22", "capture")
            for variant in ("5", "24"):
                with self.assertRaises(ValueError):
                    fixture.scenario(variant, "live")

    def test_reference_runs_in_private_directory_and_failure_cannot_return_a_fixture(self):
        script = SimpleNamespace(ops=[1, 2, 3])
        scenarios = SimpleNamespace(header=lambda s: "script" if s is script else "wrong")
        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, "path", sys.path.copy()), \
                patch.dict(sys.modules, scenarios=scenarios), patch.object(fixture, "scenario", return_value=script), \
                patch.object(fixture, "sections", return_value=[(".h", 20, b"data")]) as sections:
            root = Path(tmp)
            for fail in (True, False):
                paths = []

                def run(cmd, *, cwd, env, stdout, check):
                    paths.append(cwd)
                    self.assertEqual(cmd, [root / "research_notes/E-P1 lens ring/test/run.sh", cwd])
                    self.assertEqual(env, {"PATH": os.defpath, "TOOLBIN": str(root / "build/toolchain/bin"), "VARIANT": "23"})
                    self.assertIs(stdout, sys.stderr)
                    self.assertIs(check, True)
                    self.assertEqual((cwd / "script.h").read_text(), "script")
                    self.assertEqual((cwd / "b0.bin").read_bytes(), b"candidate")
                    if fail:
                        raise subprocess.CalledProcessError(100, cmd)
                    (cwd / "test.elf").write_bytes(b"linked")

                stdin = SimpleNamespace(buffer=io.BytesIO(b"candidate"))
                with patch.object(sys, "stdin", stdin), patch.object(subprocess, "run", run), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    if fail:
                        with self.assertRaises(subprocess.CalledProcessError):
                            fixture.main(root, "23", "capture")
                        self.assertEqual(output.getvalue(), "")
                        sections.assert_not_called()
                    else:
                        fixture.main(root, "23", "capture")
                        sections.assert_called_once_with(b"linked")
                        self.assertEqual(json.loads(output.getvalue()), {
                            "operations": 3, "sections": [[".h", 20, base64.b64encode(b"data").decode()]]})
                self.assertEqual(len(paths), 1)
                self.assertFalse(paths[0].exists())


if __name__ == "__main__":
    unittest.main()
