import json
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_colours as build
sys.path.insert(0, str(build.ROOT / "research_notes/E-P5 integration"))
from build_stills import check_ranges
sys.path.insert(0, str(build.ROOT / "tools"))
from make import stock_part


class Colours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = build.ROOT / "builds"
        cls.parent = (cls.directory / "e-p5-v27-residency.json").read_bytes()
        cls.main = (build.ROOT / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "MAIN"):
            build.spec(b"", self.parent)
        with self.assertRaisesRegex(ValueError, "1.R"):
            build.spec(self.main, self.parent + b"\n")

    def test_choices(self):
        result = build.spec(self.main, self.parent)
        self.assertEqual(result, json.loads((self.directory / "e-p5-v27-colours.json").read_bytes()))
        ops = result["ops"]
        combined = ops.copy()
        for name in ("selector", "stills"):
            combined.extend(json.loads((self.directory / f"e-p5-v27-{name}.json").read_bytes())["ops"][2:])
        check_ranges(combined)
        main = bytearray(self.main)
        for op in ops:
            self.assertEqual(op["block"], 0)
            off = int(op["offset"], 16)
            if "new" in op:
                data = bytes.fromhex(op["new"])
                self.assertEqual(main[off:off+len(data)].hex(), op["expect"])
            else:
                data = b"".join(stock_part([self.main], 0, p) for p in op["parts"])
                self.assertEqual(sha256(main[off:off+len(data)]).hexdigest(), op["expect_sha256"])
            main[off:off+len(data)] = data
        base = 0x7E101020
        self.assertEqual(main[0x26ff0:0x26ff8], "1.S\0".encode("utf-16le"))
        self.assertEqual(main[0x7e126a00-base:0x7e126a04-base], bytes([1, 2, 3, 4]))
        self.assertEqual(unpack_from("<I4xHH", main, 0x7e54a788-base), (0x7e126a00, 4, 1))
        self.assertEqual(unpack_from("<HH", main, 0x7eda19e4-base), (570, 4))
        self.assertEqual(unpack_from("<I", main, 0x7ede1e68-base), (4,))
        for field, labels in [(0x7eda1a14, (2105, 2106)), (0x7ede1e6c, (2105, 2106)), (0x7ede1e70, (2107, 2108))]:
            pointer, = unpack_from("<I", main, field-base)
            for i, label in enumerate((*labels, 122, 124)):
                self.assertEqual(unpack_from("<6I", main, pointer-base+24*i), (i+1, label, 0, 0, 0, 4 << 16))
        for address, size in [(0x7e54a798, 20), (0x7edd6d58, 60), (0x7e9fc177, 58), (0x7ea0752a, 60)]:
            self.assertEqual(main[address-base:address-base+size], self.main[address-base:address-base+size])


if __name__ == "__main__":
    unittest.main()
