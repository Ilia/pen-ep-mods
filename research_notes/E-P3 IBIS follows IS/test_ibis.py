"""Independent checks of the linked code, stock guards and MN10300 transfers."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ibis as ibis
from oe import unpack


class Stabiliser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = ibis.assemble()
        cls.stock = (ibis.ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN").read_bytes()

    def test_refuses_wrong_inputs_and_failed_verification(self):
        with self.assertRaisesRegex(ValueError, "stock E085"):
            ibis.build(self.stock[:-1], self.code)
        with self.assertRaisesRegex(ValueError, "linked stubs"):
            ibis.build(self.stock, self.code[:-1])
        with patch.object(ibis, "apply", return_value=(b"", {})), patch.object(ibis, "verify", return_value=["bad range"]):
            with self.assertRaisesRegex(ValueError, "bad range"):
                ibis.build(self.stock, self.code)

    def test_hook_targets_and_exact_footprint(self):
        spec = ibis.build(self.stock, self.code)
        self.assertEqual(spec["name"], "e-p3-v27-ibis")
        self.assertIn("#139", spec["description"])
        self.assertEqual(spec["stock"], "OLY_E_085_1600_0000_0000.BIN")
        self.assertEqual(spec["stock_sha256"], "1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13")
        self.assertEqual(len(spec["ops"]), 9)
        main = bytearray(unpack(self.stock)[0][0].code)
        edits = {}
        for op in spec["ops"]:
            self.assertEqual(op["block"], 0)
            off, data = int(op["offset"], 16), bytes.fromhex(op["new"])
            edits[off] = data
            main[off:off + len(data)] = data
        self.assertEqual({k: len(v) for k, v in edits.items()}, {
            0x8feda0: 10, 0xa56f06: 4, 0x2790f8: 5, 0x108086: 4, 0x266163: 7,
            0x137bae: 6, 0x279260: 29, 0x279280: 37, 0x2792b0: 29,
        })
        self.assertEqual(edits[0x8feda0].decode("utf-16le"), "%X.I\0")
        self.assertEqual(int.from_bytes(edits[0xa56f06], "little"), 0x6ef001c0)
        self.assertEqual(edits[0x2790f8], b"\xcb" * 5)
        for pc, opcode, dest, tail in [
            (0x6e7094a5, 0xdd, 0x6e87a680, b"\x00\x04"),
            (0x6e867583, 0xdc, 0x6e87a6a0, b"\xcb\xcb"),
            (0x6e738fce, 0xdc, 0x6e87a6d0, b"\xcb"),
            (0x6e87a686, 0xdd, 0x6e630d6b, b"\xc0\x0c"),
            (0x6e87a698, 0xdc, 0x6e738c37, b""),
            (0x6e87a6a0, 0xdd, 0x6e739389, b"\x00\x04"),
            (0x6e87a6ae, 0xdd, 0x6e630d6b, b"\xc0\x0c"),
            (0x6e87a6c0, 0xdc, 0x6e86758a, b""),
            (0x6e87a6dd, 0xdc, 0x6e738fd4, b""),
            (0x6e87a6e8, 0xdc, 0x6e738fd4, b""),
        ]:
            i = pc - 0x6e601420
            self.assertEqual(main[i], opcode)
            self.assertEqual(pc + int.from_bytes(main[i+1:i+5], "little", signed=True), dest)
            self.assertEqual(main[i+5:i+5+len(tail)], tail)
        # S1's nonzero branch must land on the jump, not its preceding operand.
        self.assertEqual(0x6e87a68f + main[0x279270], 0x6e87a698)


if __name__ == "__main__":
    unittest.main()
