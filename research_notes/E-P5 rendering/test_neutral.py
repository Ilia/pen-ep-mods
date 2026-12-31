"""Check the build against the reviewed manifest and real stock preimages."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "builds/e-p5-v27-neutral-effects.json").is_file())
sys.path.insert(0, str(HERE))
import build_neutral as builder


class Neutral(unittest.TestCase):
    def setUp(self):
        self.main = (ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        self.expected = json.loads((ROOT / "builds/e-p5-v27-neutral-effects.json").read_text())
        self.code = bytes.fromhex(self.expected["ops"][2]["new"])

    def test_rebuild(self):
        result = builder.spec(self.main, self.code)
        self.assertEqual(result, self.expected)
        for op in result["ops"]:
            at = int(op["offset"], 16)
            size = len(bytes.fromhex(op["new"]))
            self.assertEqual(self.main[at:at+size].hex(), op["expect"])

    def test_reject_changes(self):
        with self.assertRaisesRegex(ValueError, "^expected E108 1.8 MAIN$"):
            builder.spec(self.main[:-1], self.code)
        with self.assertRaisesRegex(ValueError, "^unexpected routing code$"):
            builder.spec(self.main, self.code[:-1] + bytes([self.code[-1] ^ 1]))

    def test_toolchain(self):
        # Check the actual directory entries even on a case-insensitive Mac.
        read = Path.read_bytes

        def exact(path):
            self.assertIn(path, path.parent.iterdir())
            return read(path)

        def checked(args, *, cwd, check):
            self.assertIs(check, True)
            self.assertEqual(Path(cwd).parent, ROOT / "build")
            self.assertEqual(Path(args[0]).parent, ROOT / "build/toolchain/bin")
            self.assertIn(Path(args[0]), Path(args[0]).parent.iterdir())
            source = Path(cwd) / (args[-2] if args[0].endswith("-objcopy") else args[-1])
            self.assertIn(source, source.parent.iterdir())
            if args[0].endswith("-ld"):
                self.assertIn("--no-relax", args)
                self.assertEqual(args[args.index("-e")+1], "preview")
            return subprocess.run(args, cwd=cwd, check=check)

        with patch.object(builder, "ROOT", ROOT), patch.object(builder, "run", checked), \
                patch.object(Path, "read_bytes", exact):
            self.assertEqual(builder.assemble(), self.code)


if __name__ == "__main__":
    unittest.main()
