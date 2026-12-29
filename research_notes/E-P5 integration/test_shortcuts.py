import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_shortcuts as build


class Shortcuts(unittest.TestCase):
    def test_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            sources = []
            for name in ("stills", "selector"):
                path = directory / f"e-p5-v27-{name}.json"
                data = (build.ROOT / "builds" / path.name).read_bytes()
                sources.append(json.loads(data)["ops"])
                path.write_bytes(data + b"\n")
                with self.assertRaisesRegex(ValueError, name):
                    build.spec(directory)
                path.write_bytes(data)
            result = build.spec(directory)
        self.assertEqual(result["name"], "e-p5-v27-shortcuts")
        self.assertIn("BODY 1.Q", result["description"])
        ops = result["ops"]
        self.assertEqual(ops[0]["new"], "31002e0051000000")
        self.assertEqual(ops[0]["note"], "BODY 1.Q")
        self.assertEqual(ops[1:224], sources[0][1:])
        self.assertEqual(ops[224:], sources[1][2:])
        self.assertEqual(len(ops), 480)

    def test_conflicts(self):
        for addr, reason in [("0x30", "destinations"), ("0x41", "copy source")]:
            first = dict(ops=[dict(block=0, offset="0x30", parts=[dict(copy="0x40", length=2)])])
            second = dict(ops=[{}, {}, dict(block=0, offset=addr, new="00")])
            with patch.object(build, "source", side_effect=[first, second]), self.assertRaisesRegex(ValueError, reason):
                build.spec(None)


if __name__ == "__main__":
    unittest.main()
