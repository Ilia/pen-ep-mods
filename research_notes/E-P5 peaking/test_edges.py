from pathlib import Path
from struct import unpack
from subprocess import check_output
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_edges as edges

ROOT = next(p for p in HERE.parents if (p / "builds/e-p5-v27-edges.json").exists())
LAB = ROOT / "build/lab"
PARENT = (LAB / "builds/e-p5-v27-residency.json").read_bytes()
STOCK = (LAB / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()


class Build(TestCase):
    def test_manifest(self):
        read_bytes = Path.read_bytes

        def portable(path):
            self.assertIn(path, path.parent.iterdir())
            return read_bytes(path)

        def tool(args, *, cwd):
            self.assertEqual(Path(cwd).parent, LAB / "build")
            # Dropping an assembler argument can turn its source into
            # the output path, corrupting subsequent mutation trials.
            if args[0].endswith("-as"):
                self.assertEqual(args[1:], ["-o", "edges.o", HERE / "edges.S"])
            for arg in args[1:]:
                if str(arg).lower().startswith("edges."):
                    self.assertEqual(arg, arg.lower(), "inconsistent scratch file case")
            for item in [args[0], *(p for p in args if isinstance(p, Path))]:
                path = Path(item)
                while path not in (ROOT, path.parent):
                    self.assertIn(path, path.parent.iterdir())
                    path = path.parent
            return check_output(args, cwd=cwd)

        def temporary(*, dir):
            self.assertEqual(dir, LAB / "build")
            return TemporaryDirectory(dir=dir)

        with patch.object(edges, "check_output", tool), patch.object(edges, "TemporaryDirectory", temporary), \
                patch.object(Path, "read_bytes", portable):
            image = edges.spec(STOCK, PARENT)
        self.assertEqual(image, json.loads((ROOT / "builds/e-p5-v27-edges.json").read_bytes()))
        self.assertEqual(image["name"], "e-p5-v27-edges")
        for op in image["ops"]:
            if op["note"] == "Peaking mask response":
                curve = unpack("<512H", bytes.fromhex(op["new"]))
                self.assertEqual(curve[:256], curve[:255:-1])
                addr = int(op["offset"], 16) + edges.BASE
                self.assertEqual(next(i for i, v in enumerate(curve) if v), {0x7e127800: 45, 0x7e127c00: 17}[addr])

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "^expected E108 1.8 MAIN$"):
            edges.spec(STOCK[:-1], PARENT)
        with self.assertRaisesRegex(ValueError, "^expected BODY 1.R$"):
            edges.spec(STOCK, PARENT + b" ")
        with patch.object(edges, "assemble", return_value=(bytes(1281), {})):
            with self.assertRaisesRegex(ValueError, "^peaking code overlaps labels$"):
                edges.spec(STOCK, PARENT)
        with patch.object(edges, "assemble", return_value=(bytes(1280), {})):
            with self.assertRaisesRegex(KeyError, "button"):
                edges.spec(STOCK, PARENT)


if __name__ == "__main__":
    main()
