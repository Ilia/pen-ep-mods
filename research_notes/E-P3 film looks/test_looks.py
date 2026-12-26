"""E085 ART port: check the real tables, including data shared by non-film modes."""
import json
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import port_ep1_looks as port


class Looks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (port.ROOT / "firmware" / port.BODIES["e-p3"][1]).read_bytes()
        blocks, _ = port.unpack(cls.stock)
        cls.main, cls.text = blocks[0].code, blocks[1].code

    def test_sources(self):
        with self.assertRaisesRegex(ValueError, "unexpected source"):
            port.source("e-p3-v27-ar2", "0" * 64)
        load = port.source
        base = load("e-p3-v27-ar2", "9669e63b17cced2b0fd6554239141437b07cac2c3ae9a1c3fd72c2987097c511")
        base.append(dict(block=0, offset="0x47dde0", new="ff"))
        with patch.object(port, "source", side_effect=lambda name, digest: base if name.endswith("ar2") else load(name, digest)):
            with self.assertRaisesRegex(ValueError, "overlap"):
                port.combine(self.main, self.text)
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                port.build()
        with patch.object(port, "verify", return_value=["damaged"]), patch.object(port, "apply", return_value=(b"", {})):
            with self.assertRaisesRegex(ValueError, "damaged"):
                port.build()

    def test_label_boundaries(self):
        def read(name, block=self.text):
            return list(port.labels(block, "Pop Art", 67, 597, "03F", name))
        for bad in ("", "12345678"):
            with self.assertRaisesRegex(ValueError, "does not fit"):
                read(bad)
        self.assertEqual([bytes.fromhex(o["new"]).decode("utf-16le") for o in read("LEICA M")], ["LEICA M"] * 2)
        for addr in (0x58F6DC, 0x594D94, 0x594DA0, 0x59CE60):
            broken = bytearray(self.text)
            broken[addr] ^= 1
            with self.assertRaisesRegex(ValueError, "English text"):
                read("LEICA M", broken)

    def test_curve_guards(self):
        valid = pack("<256H", *([0] * 255), 1023)
        self.assertEqual(len(list(port.curve(self.main, 69, valid))), 1)
        for bad in [valid[:-1], valid + b"xx", valid[:-2] + b"\x00\x04", b"\x01\x00" + valid[2:]]:
            with self.assertRaisesRegex(ValueError, "invalid luminance"):
                list(port.curve(self.main, 69, bad))
        shared = self.main + pack("<II", 0x6E948A64, 0x6E93CF30)
        with self.assertRaisesRegex(ValueError, "shared luminance"):
            list(port.curve(shared, 69, valid))
        with self.assertRaisesRegex(ValueError, "shared tone"):
            list(port.natural(shared, 0x6E9677D4))

    def test_rebuild(self):
        spec = port.build()
        self.assertEqual(spec, json.loads((port.ROOT / "builds/e-p3-v27-films.json").read_bytes()))
        self.assertNotIn("sha256", spec)
        ops = spec["ops"]
        self.assertEqual(len(ops), 494)
        # These original E-P1 patches were retained in the 2.7 reference.
        reference = json.loads((port.ROOT / "builds/e-p1-v27-overlays14.json").read_bytes())
        ep1 = {int(o["offset"], 16): o["new"] for o in reference["ops"] if o["note"].startswith("ep1-film-mod") and "new" in o}
        new = {int(o["offset"], 16) + port.E085: o["new"] for o in ops if o["block"] == 0 and "new" in o}
        for i, addr in enumerate([0x6E948A64, 0x6E948C64, 0x6E948E64, 0x6E949064, 0x6E949264, 0x6EA7F200]):
            self.assertEqual(new[addr], ep1[0x16CF54 + i * 512])
        self.assertEqual(new[0x6EA7F200], ep1[0x16DF54])
        for at in (0x6E765724, 0x6E765732, 0x6E76573D):
            self.assertEqual(new[at], "00f2a76e")
        for addr in (0x6E945E64, 0x6E946064, 0x6E94A864):
            self.assertNotIn(addr, new)
        for index, op in enumerate(ops[-16:]):
            target = unpack_from("<I", self.main, 0x6E9677D4 - port.E085 + index * 4)[0]
            source = unpack_from("<I", self.main, 0x6E967794 - port.E085 + index % 8 * 4)[0]
            self.assertEqual(port.E085 + int(op["offset"], 16), target)
            self.assertEqual(op["parts"], [{"copy": hex(source - port.E085), "length": 512}])


if __name__ == "__main__":
    unittest.main()
