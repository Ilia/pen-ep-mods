"""Check the independent E085 metadata build and its input guards."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_desc as desc


class Descriptions(unittest.TestCase):
    def test_slots(self):
        names = [""] * 10
        names[0] = "1234567890abcdef"
        names[-1] = "last"
        self.assertEqual(desc.table(names), b"1234567890abcdef" + bytes(128) + b"last" + bytes(12))
        for invalid in ["x" * 17, "café", "a\0b", "x\n"]:
            with self.assertRaisesRegex(ValueError, "printable"):
                desc.table([invalid] + names[1:])
        for size in [9, 11]:
            with self.assertRaisesRegex(ValueError, "Picture Modes"):
                desc.table([""] * size)

    def test_guards(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                desc.build()
        with patch.object(Path, "read_bytes", side_effect=[
                (desc.ROOT / "firmware" / desc.BODIES["e-p3"][1]).read_bytes(), b""]):
            with self.assertRaisesRegex(ValueError, "printer dispatch"):
                desc.build()
        with self.assertRaisesRegex(ValueError, "EXIF stub"):
            desc.operations(desc.assemble()[:-1])
        with patch.object(desc, "operations", return_value=[dict(block=0, offset="0x2790fc", new="00")]):
            with self.assertRaisesRegex(ValueError, "overlap"):
                desc.build()
        with patch.object(desc, "apply", return_value=(b"", {})), patch.object(desc, "verify", return_value=["bad"]):
            with self.assertRaisesRegex(ValueError, "bad"):
                desc.build()

    def test_rebuild(self):
        spec = desc.build()
        self.assertEqual(spec, json.loads((desc.ROOT / "builds/e-p3-v27-exif.json").read_bytes()))
        self.assertNotIn("sha256", spec)
        ops = spec["ops"]
        self.assertEqual(ops[1:9], json.loads((desc.ROOT / "builds/e-p3-v27-ibis.json").read_bytes())["ops"][1:])
        self.assertEqual(bytes.fromhex(ops[0]["new"]).decode("utf-16le"), "%X.E\0")
        self.assertEqual(len(ops), 12)
        for op, target in zip(ops[-3:-1], [0x6E87A700, 0x6E8D7B62]):
            data = bytes.fromhex(op["new"])
            pc = 0x6E601420 + int(op["offset"], 16) + len(data) - 5
            self.assertEqual(data[-5], 0xDC)
            self.assertEqual(pc + int.from_bytes(data[-4:], "little", signed=True), target)
        names = bytes.fromhex(ops[-1]["new"])
        self.assertEqual([names[i:i+16].rstrip(b"\0") for i in range(0, len(names), 16)],
                         [b"LEICA M", b"PRO-MIST", b"ORANGE & TEAL", b"EVERYTHING", b"TRI-X 400",
                          b"CINE 800", b"", b"Portra 400", b"", b""])


if __name__ == "__main__":
    unittest.main()
