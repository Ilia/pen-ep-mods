"""Check BODY 1.N's routing and its boundaries with both neighbouring banks."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_actions as fn


class Actions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (fn.ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
        cls.parent = (fn.ROOT / "builds/e-p5-v27-picker.json").read_bytes()
        cls.code = fn.assemble()
        cls.result = fn.spec(cls.main, cls.parent, cls.code)

    def test_integrity(self):
        expected = json.loads((fn.ROOT / "builds/e-p5-v27-actions.json").read_bytes())
        self.assertEqual(self.result, expected)
        ops = self.result["ops"]
        self.assertEqual(ops[0]["new"], "1.N\0".encode("utf-16le").hex())
        self.assertEqual(ops[1:250], json.loads(self.parent)["ops"][1:])
        stills = json.loads((fn.ROOT / "builds/e-p5-v27-stills.json").read_bytes())
        fn.check_ranges(stills["ops"] + ops[2:])

    def test_direct_table(self):
        table, branch, code, pointer, head, preset = self.result["ops"][250:]
        self.assertEqual(table["offset"], hex(0x7e126700 - 0x7e101020))
        self.assertEqual(table["expect_sha256"], sha256(b"\xff" * 256).hexdigest())
        self.assertEqual(table["parts"][0], {"copy": hex(0x7ec499fc - 0x7e101020), "length": 224})
        self.assertEqual(bytes.fromhex(table["parts"][1]["hex"]),
                         pack("<8I", 111, 111, 2000, 0x5808, 2000, 2000, 2000, 2000))
        for op, address in [(branch, 0x7e9f9c9d), (code, 0x7e126800), (pointer, 0x7e9ff856),
                            (head, 0x7e9ff85c), (preset, 0x7e9ff932)]:
            at = address - 0x7e101020
            self.assertEqual(int(op["offset"], 0), at)
            self.assertEqual(self.main[at:at + len(op["new"]) // 2].hex(), op["expect"])
        self.assertEqual(unpack_from("<BiB", bytes.fromhex(branch["new"])), (0xdc, 0x7e126800 - 0x7e9f9c9d, 0xcb))
        self.assertEqual(bytes.fromhex(code["new"]), self.code)
        self.assertEqual(pointer["new"], head["new"])
        self.assertEqual(pointer["new"], "0067127e")
        self.assertEqual(preset["new"], "ca17")

    def test_refusals(self):
        for i, message in enumerate(["MAIN", "picker", "dispatch"]):
            args = [self.main, self.parent, self.code]
            args[i] = args[i][:-1]
            with self.assertRaisesRegex(ValueError, message):
                fn.spec(*args)
        with patch.object(fn, "SITE", 0x7e9f9c9e), self.assertRaisesRegex(ValueError, "dispatch bytes"):
            fn.spec(self.main, self.parent, self.code)
        with patch.object(fn, "TABLE", 0x7e126701), self.assertRaisesRegex(ValueError, "overlapping"):
            fn.spec(self.main, self.parent, self.code)


if __name__ == "__main__":
    unittest.main()
