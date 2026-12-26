"""Build the E085 guest and verify its startup hook and RAM reservation."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_sd as sd
import link_loader


class StartupLoader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = sd.link()
        cls.stock = (sd.ROOT / "firmware" / sd.BODIES["e-p3"][1]).read_bytes()
        cls.main = sd.unpack(cls.stock)[0][0].code

    def test_rebuild(self):
        spec = sd.build()
        self.assertEqual(spec, json.loads((sd.ROOT / "builds/e-p3-v27-sd.json").read_bytes()))
        self.assertNotIn("sha256", spec)
        previous = json.loads((sd.ROOT / "builds/e-p3-v27-vignette.json").read_bytes())["ops"]
        ops = spec["ops"]
        self.assertEqual(len(ops), 512)
        self.assertEqual(ops[:8] + ops[9:507], previous[:8] + previous[9:])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.S\0")
        installed = {sd.E085 + int(o["offset"], 16): bytes.fromhex(o["new"]) for o in ops[507:]}
        self.assertEqual(installed, {
            0x6E89AF67: bytes.fromhex("dc99c01d00cbcbcbcb"),
            0x6EA77000: self.code, 0x6EA78400: bytes(1028),
            0x6EA78810: bytes(3), 0x6EA78900: bytes(264),
        })

    def test_guards(self):
        with self.assertRaisesRegex(ValueError, "unexpected E085 loader"):
            sd.combine(self.main, self.code[:-1])
        for at in (0x6E89AF67, 0x6E89AF6F, 0x6EA77000, 0x6EA78400, 0x6EA78802, 0x6EA78812, 0x6EA78A07):
            damaged = bytearray(self.main)
            damaged[at - sd.E085] ^= 1
            with self.assertRaisesRegex(ValueError, "wait entry" if at < 0x6EA77000 else "occupied"):
                sd.combine(damaged, self.code)
        source = sd.source

        def overlap(*args):
            return source(*args) + [dict(block=0, offset="0x4773f1", new="ff")]

        with patch.object(sd, "source", side_effect=overlap):
            with self.assertRaisesRegex(ValueError, "overlap"):
                sd.combine(self.main, self.code)
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                sd.build()
        with patch.object(sd, "verify", return_value=["bad pack"]), patch.object(sd, "apply", return_value=(b"", {})):
            with self.assertRaisesRegex(ValueError, "bad pack"):
                sd.build()

    def test_link_limit(self):
        with patch.object(link_loader, "run"):
            for n in (0, 4097):
                with patch.object(Path, "read_bytes", return_value=bytes(n)):
                    with self.assertRaisesRegex(ValueError, "reserved space"):
                        link_loader.link()
            with patch.object(Path, "read_bytes", return_value=bytes(4096)):
                self.assertEqual(len(link_loader.link()), 4096)


if __name__ == "__main__":
    unittest.main()
