"""Check the complete face patch against stock and the packed menu base."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face


class Face(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = face.link()
        cls.main = bytearray((face.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        cls.base = json.loads((face.ROOT / "builds/e-p3-v27-menu.json").read_bytes())["ops"]

    def test_install(self):
        edits = face.face_ops(self.main, self.base, self.code)
        self.assertEqual(len(edits), 5)
        self.assertEqual(sha256(self.code).hexdigest(), "5096f5ef70d3f4c248c3d6b29f24ccb124e17dd17cef2849da8330568677b8a1")
        self.assertEqual({(e["block"], 0x6E601420 + int(e["offset"], 16)): e["new"] for e in edits}, {
            (0, 0x6E87A900): self.code.hex(), (0, 0x6E788639): "ddc7220f00c00c",
            (0, 0x6E78865D): "dda3220f00c00c", (0, 0x6EE88388): "23a9876e", (0, 0x6EE8881D): "39",
        })

    def test_reject_damage(self):
        for at, length in [(0x6E87A900, 73), (0x6E87A518, 5), (0x6E788630, 16), (0x6E788654, 16),
                           (0x6EE88388, 4), (0x6EE89354, 12), (0x6EE88817, 7)]:
            for i in range(at - 0x6E601420, at - 0x6E601420 + length):
                self.main[i] ^= 1
                try:
                    with self.assertRaisesRegex(ValueError, "unexpected"):
                        face.face_ops(self.main, self.base, self.code)
                finally:
                    self.main[i] ^= 1
        for change in [dict(block=1), dict(offset="0x2790f9"), dict(new="cbcbcbcb00")]:
            with self.assertRaisesRegex(ValueError, "printer must"):
                face.face_ops(self.main, [self.base[0] | change], self.code)
        with self.assertRaisesRegex(ValueError, "face code"):
            face.face_ops(self.main, self.base, self.code[:-1])
        with self.assertRaisesRegex(ValueError, "overlap"):
            face.face_ops(self.main, self.base + [dict(block=0, offset="0x279528", new="01")], self.code)


if __name__ == "__main__":
    unittest.main()
