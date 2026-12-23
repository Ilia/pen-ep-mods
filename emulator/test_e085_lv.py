"""Fast tests for emulator/e085/broken.py (#175): the broken images change exactly the bytes they name.

    python3 -I emulator/test_e085_lv.py
"""
import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "e085"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import broken as bk  # noqa: E402
from oe import Block, repack, unpack  # noqa: E402


def container(code: bytes) -> bytes:
    """A one-block OE file whose block 0 holds code (the header's model 0850, address 0x402C0000)."""
    h = bytearray(32)
    h[0:2], h[2:4] = b"OE", bytes.fromhex("0850")
    h[8:12] = (0x402C0000).to_bytes(4, "little")
    h[12:16] = len(code).to_bytes(4, "little")
    h[20:22] = (0x100).to_bytes(2, "little")
    return repack([Block(bytes(h), code, bytes(h[:28]) + b"\0" * 4)], b"OMtail")


class Broken(unittest.TestCase):
    def test_changes_exactly_the_named_bytes(self):
        code = bytearray(64)
        code[0x10:0x12] = bytes.fromhex("a04b")
        out = bk.broken(unpack(container(bytes(code))), bk.BASE + 0x10, "a04b", "a04c")
        blocks, tail = unpack(out)                        # checksums valid
        want = bytearray(code); want[0x11] = 0x4C
        self.assertEqual(blocks[0].code, bytes(want))
        self.assertEqual(tail, b"OMtail")

    def test_refuses_bytes_that_are_not_stock(self):
        with self.assertRaises(SystemExit) as e:
            bk.broken(unpack(container(bytes(64))), bk.BASE + 0x10, "a04b", "a04c")
        self.assertIn("is not the stock a04b", str(e.exception))

    def test_every_entry_is_one_change_of_equal_length(self):
        self.assertEqual(len(bk.BROKEN), 4)
        for name, (addr, old, new, check) in bk.BROKEN.items():
            self.assertEqual(len(old), len(new), name)
            self.assertNotEqual(old, new, name)
            self.assertTrue(bk.BASE <= addr < bk.BASE + 0xD7FFC0, name)
            self.assertTrue(check, name)

    @unittest.skipUnless(bk.STOCK.exists(), "stock firmware not fetched")
    def test_main_writes_one_image_per_entry_from_stock(self):
        stock = unpack(bk.STOCK.read_bytes())[0][0].code
        for addr, old, _, _ in bk.BROKEN.values():
            self.assertEqual(stock[addr - bk.BASE:addr - bk.BASE + len(old) // 2].hex(), old)
        with tempfile.TemporaryDirectory() as d:
            made = bk.main(Path(d) / "out")
            self.assertEqual([p.name for p in made], [f"{n}.BIN" for n in bk.BROKEN])
            for p, (addr, old, new, _) in zip(made, bk.BROKEN.values()):
                code = unpack(p.read_bytes())[0][0].code
                o = addr - bk.BASE
                self.assertEqual(code[o:o + len(new) // 2].hex(), new)
                self.assertEqual(code[:o] + code[o + len(new) // 2:], stock[:o] + stock[o + len(new) // 2:])


if __name__ == "__main__":
    unittest.main()
