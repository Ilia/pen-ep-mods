from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_stills import ROOT, SOURCES, check_ranges, spec


class Stills(unittest.TestCase):
    def test_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name in SOURCES:
                path = directory / f"e-p5-v27-{name}.json"
                data = (ROOT / "builds" / path.name).read_bytes()
                path.write_bytes(data + b" ")
                with self.assertRaisesRegex(ValueError, name):
                    spec(directory)
                path.write_bytes(data)
            result = spec(directory)
            self.assertEqual(result["name"], "e-p5-v27-stills")
            self.assertIn("BODY 1.L", result["description"])
            self.assertEqual(result["ops"][0]["note"], "BODY 1.L")
            self.assertEqual(result["ops"][0]["new"], "31002e004c000000")
            self.assertEqual(len(result["ops"]), 224)
            self.assertEqual(result["ops"][-1]["offset"], "0x2e460")

    def test_conflicting_parents(self):
        # The first proposed EXIF address collided with the Drive bank.
        # Even after reviewing a new parent digest, reject such a pair.
        def parent(_, name):
            at = {"aspects": "0x27000", "drive": "0x2d000", "description": "0x2e3e0"}[name]
            data = "ff" * (5184 if name == "drive" else 1)
            return dict(ops=[dict(block=0, offset="0", new="ff"), dict(block=0, offset="8", new="ff"),
                             dict(block=0, offset=at, new=data)])

        with patch("build_stills.source", parent), self.assertRaisesRegex(ValueError, "destinations"):
            spec(ROOT)

    def test_multipart_boundaries(self):
        move = dict(block=0, offset="0x10", parts=[
            dict(copy="0x10", length=3, source_block=1), dict(hex="0102"), dict(copy="0x20", length=2)])
        for block, address, error in [(0, 0x10, "destinations"), (0, 0x16, "destinations"),
                                      (1, 0x12, "copy source"), (0, 0x21, "copy source")]:
            with self.assertRaisesRegex(ValueError, error):
                check_ranges([dict(block=block, offset=hex(address), new="ff"), move])
        check_ranges([move, dict(block=0, offset="0x17", new="ff"), dict(block=1, offset="0x13", new="ff")])


if __name__ == "__main__":
    unittest.main()
