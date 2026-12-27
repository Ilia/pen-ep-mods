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

    def test_settings_rebuild(self):
        spec = sd.build(True)
        self.assertEqual(spec, json.loads((sd.ROOT / "builds/e-p3-v27-params.json").read_bytes()))
        self.assertNotIn("sha256", spec)
        ops = spec["ops"]
        base = json.loads((sd.ROOT / "builds/e-p3-v27-sd.json").read_bytes())["ops"]
        self.assertEqual(len(ops), 516)
        self.assertEqual(ops[:8] + ops[9:508], base[:8] + base[9:508])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.T\0")
        self.assertEqual(ops[511:514], base[509:512])
        edits = {sd.E085 + int(o["offset"], 16): bytes.fromhex(o["new"]) for o in ops[508:]}
        self.assertEqual(edits[0x6E793CD4], bytes.fromhex("dc2c3b2e00cbcbcbcb"))
        self.assertEqual(edits[0x6E89C7F0], bytes.fromhex("dc5cb01d00cbcb"))
        self.assertEqual(edits[0x6EA78A10], b"\x80" * 24)
        self.assertEqual(edits[0x6EA77800], sd.link_params())
        self.assertNotEqual(edits[0x6EA77000], self.code)

    def test_settings_guards(self):
        params = sd.link_params()
        code = sd.link(True)
        with self.assertRaisesRegex(ValueError, "parameter hooks"):
            sd.combine(self.main, code, params[:-1])
        with self.assertRaisesRegex(ValueError, "unexpected E085 loader"):
            sd.combine(self.main, self.code, params)
        for site in (0x6E793CD4, 0x6E793CDC, 0x6E89C7F0, 0x6E89C7F6, 0x6EA78A27, 0x6EA77800):
            damaged = bytearray(self.main)
            damaged[site - sd.E085] ^= 1
            with self.assertRaisesRegex(ValueError, "parameter store" if site < 0x6EA00000 else "occupied"):
                sd.combine(damaged, code, params)

    def test_link_limit(self):
        with patch.object(link_loader, "run"):
            for settings, limit in [(False, 4096), (True, 2048)]:
                for n in (0, limit + 1):
                    with patch.object(Path, "read_bytes", return_value=bytes(n)):
                        with self.assertRaisesRegex(ValueError, "reserved space"):
                            link_loader.link(settings)
                with patch.object(Path, "read_bytes", return_value=bytes(limit)):
                    self.assertEqual(len(link_loader.link(settings)), limit)


if __name__ == "__main__":
    unittest.main()
