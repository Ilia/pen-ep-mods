"""Self-checks for oe.py and no_ibis_sites.py on synthetic data.  python3 -I tools/test_tools.py"""
import contextlib, io, os, struct, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import oe
from no_ibis_sites import call_counts, find
import make_no_ibis as mk


def header(length: int, model=b"\x08\x50") -> bytes:
    h = b"OE" + model + b"\0" * 4 + struct.pack("<II", 0x402C0000, length) + struct.pack("<H", 0x1600) + b"\0\0"
    h += struct.pack("<H", 0x100)
    return h + b"\0" * (32 - len(h))


def image(code: bytes, tail=b"OM\x08\x50tail") -> bytes:
    return oe.repack([oe.Block(header(len(code)), code, header(len(code))[:28] + b"\0" * 4)], tail)


class Container(unittest.TestCase):
    def test_decode_follows_lanes(self):
        enc = bytes(range(16))
        self.assertEqual(oe.decode(enc), bytes(LANE ^ 0xFF for LANE in oe.LANES))

    def test_encode_inverts_decode(self):
        data = os.urandom(64)
        self.assertEqual(oe.decode(oe.encode(data)), data)
        self.assertEqual(oe.encode(oe.decode(data)), data)

    def test_round_trip_and_fields(self):
        code = os.urandom(48)
        data = image(code)
        blocks, tail = oe.unpack(data)
        self.assertEqual((len(blocks), blocks[0].code, tail), (1, code, b"OM\x08\x50tail"))
        self.assertEqual((blocks[0].addr, blocks[0].kind, blocks[0].model), (0x402C0000, 0x100, "0850"))
        self.assertEqual(oe.repack(blocks, tail), data)

    def test_two_blocks(self):
        a, b = os.urandom(32), os.urandom(16)
        data = image(a, tail=b"") + image(b, tail=b"T")
        blocks, tail = oe.unpack(data)
        self.assertEqual([x.code for x in blocks], [a, b])
        self.assertEqual(tail, b"T")

    def test_repack_keeps_every_block(self):
        a, b = os.urandom(32), os.urandom(16)
        blocks = [oe.unpack(image(x, tail=b""))[0][0] for x in (a, b)]
        self.assertEqual([x.code for x in oe.unpack(oe.repack(blocks, b"T"))[0]], [a, b])

    def test_patch_gets_valid_checksum(self):
        blocks, tail = oe.unpack(image(bytes(32)))
        blocks[0].code = b"\x01" + bytes(31)
        patched = oe.repack(blocks, tail)
        self.assertEqual(oe.unpack(patched)[0][0].code[0], 1)

    def test_rejects_bad_checksum(self):
        data = bytearray(image(os.urandom(32)))
        data[40] ^= 0x01
        with self.assertRaisesRegex(ValueError, "block 0 at 0x0"):
            oe.unpack(bytes(data))

    def test_rejects_trailer_not_matching_header(self):
        data = bytearray(image(bytes(32)))
        data[32 + 32 + 8] ^= 0x01            # trailer copy of the address
        data[32 + 32 + 28] ^= 0x01           # keep the sum at 0
        with self.assertRaises(ValueError):
            oe.unpack(bytes(data))


class Cli(unittest.TestCase):
    def test_check_and_unpack(self):
        code = os.urandom(32)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "X.BIN"
            f.write_bytes(image(code))
            out, root = io.StringIO(), oe.ROOT
            oe.ROOT = Path(d)
            try:
                with contextlib.redirect_stdout(out):
                    oe.main("check", [str(f)])
                    oe.main("unpack", [str(f)])
                    oe.main("unpack", [str(f)])      # again: the folder already exists
            finally:
                oe.ROOT = root
            self.assertIn("X.BIN: 1 blocks, model 0850, round-trip OK", out.getvalue())
            self.assertIn(f"{Path(d) / 'build' / 'X' / 'b0.bin'}  kind 0x100 addr 0x402c0000 32 bytes", out.getvalue())
            self.assertEqual((Path(d) / "build" / "X" / "b0.bin").read_bytes(), code)


def call16(at: int, target: int) -> bytes:
    return b"\xcd" + struct.pack("<h", target - at) + b"\0\0"


def call32(at: int, target: int) -> bytes:
    return b"\xdd" + struct.pack("<i", target - at) + b"\0\0"


SETTER = b"\x80\x01\xfc\x83\x64\x34\x4f\x60\xde\x00\x00\xfc\xac\x64\x34\x4f\x60\xde"
REQ30 = (b"\xfc\xa8\xd1\x3a\x50\x60\xf8\x24\x0c\xa0\x02\xc9\x16\x91\x51\x71\xa0\x00\xc8\x0c\xf0\x05"
         b"\xfc\xcc\x02\x82\x00\x00")


def firmware(getter_calls: int, setter_calls=1) -> tuple[bytes, int]:
    code = bytearray(0x400)
    s = 0x100
    code[s:s + len(SETTER)] = SETTER
    at = 0x200
    for i in range(setter_calls):
        code[at:at + 5] = call16(at, s); at += 8
    for i in range(getter_calls):
        c = call32(at, s + 11) if i % 2 else call16(at, s + 11)
        code[at:at + len(c)] = c; at += 8
    return bytes(code), s


class Finder(unittest.TestCase):
    def test_call_counts_backward_and_both_forms(self):
        code = bytearray(64)
        code[40:45] = call16(40, 8)
        code[50:57] = call32(50, 8)
        code[20:25] = call16(20, 30)
        self.assertEqual(call_counts(bytes(code), {8, 30, 9}), {8: 2, 30: 1, 9: 0})

    def test_call_counts_reads_calls_ending_at_the_last_byte(self):
        code = bytearray(32)
        code[32 - 3:] = call16(32 - 3, 4)[:3]
        self.assertEqual(call_counts(bytes(code), {4}), {4: 1})
        code = bytearray(32)
        code[32 - 5:] = call32(32 - 5, 4)[:5]
        self.assertEqual(call_counts(bytes(code), {4}), {4: 1})
        code[32 - 4] = 0xDD                  # a DD with only 3 bytes after it is not a call
        self.assertEqual(call_counts(bytes(code[:30]), {4}), {4: 0})

    def test_edit1_needs_one_setter_call_and_eight_getter_calls(self):
        code, s = firmware(8)
        self.assertEqual(find(code)["edit1"], [s + 1])
        self.assertEqual(find(firmware(7)[0])["edit1"], [])
        self.assertEqual(find(firmware(8, setter_calls=2)[0])["edit1"], [])

    def test_edit1_needs_getter_on_same_variable(self):
        code = bytearray(firmware(8)[0])
        code[0x100 + 13] ^= 1
        self.assertEqual(find(bytes(code))["edit1"], [])

    def test_edit2_points_at_branch(self):
        code = bytes(16) + REQ30 + bytes(16)
        self.assertEqual(find(code)["edit2"], [16 + 11])
        self.assertEqual(find(code.replace(b"\x02\x82", b"\x03\x82"))["edit2"], [])


def two_blocks(code: bytes, other=b"\x11" * 32) -> bytes:
    """A firmware file: main block `code`, a second block, an OM tail."""
    b0 = oe.Block(header(len(code)), code, header(len(code))[:28] + b"\0" * 4)
    b1 = oe.Block(header(len(other)), other, header(len(other))[:28] + b"\0" * 4)
    return oe.repack([b0, b1], b"OM\x08\x50tail")


def patchable(getter_calls=8, req30=1) -> bytes:
    code = bytearray(firmware(getter_calls)[0])
    for k in range(req30):
        code[0x300 + 0x30 * k:0x300 + 0x30 * k + len(REQ30)] = REQ30
    return two_blocks(bytes(code))


class MakeNoIbis(unittest.TestCase):
    def test_patch_changes_exactly_the_two_sites(self):
        stock = patchable()
        patched, edits = mk.patch(stock)
        self.assertEqual(edits, {0x101: 0x00, 0x30B: 0xCB, 0x30C: 0xCB})
        self.assertEqual(mk.verify(stock, patched, edits), [])
        code = oe.unpack(patched)[0][0].code
        self.assertEqual((code[0x101], code[0x30B:0x30D]), (0x00, b"\xcb\xcb"))

    def test_patch_refuses_missing_or_ambiguous_sites(self):
        for bad in (patchable(getter_calls=7), patchable(req30=0), patchable(req30=2)):
            with self.assertRaises(SystemExit):
                mk.patch(bad)

    def test_patch_refuses_unexpected_stock_bytes(self):
        code = bytearray(firmware(8)[0]); code[0x300:0x300 + len(REQ30)] = REQ30
        code[0x101] = 0x01
        stock = two_blocks(bytes(code))
        real = mk.find
        try:
            mk.find = lambda c: {"edit1": [0x100], "edit2": [0x30B]}   # a site whose byte is not 01
            with self.assertRaises(SystemExit):
                mk.patch(stock)
        finally:
            mk.find = real

    def tampered(self, change) -> list[str]:
        stock = patchable()
        patched, edits = mk.patch(stock)
        blocks, tail = oe.unpack(patched)
        out = change(blocks, tail, patched)
        return mk.verify(stock, out, edits)

    def test_verify_catches_each_kind_of_unintended_change(self):
        def extra_code(b, t, p): b[0].code = b[0].code[:0x10] + b"\x55" + b[0].code[0x11:]; return oe.repack(b, t)
        def other_block(b, t, p): b[1].code = b"\x22" + b[1].code[1:]; return oe.repack(b, t)
        def tail(b, t, p): return oe.repack(b, b"OM\x08\x50TAIL")
        def header0(b, t, p):
            h = bytearray(b[0].header); h[16] ^= 1; b[0].header = bytes(h)
            tr = bytearray(b[0].trailer); tr[16] ^= 1; b[0].trailer = bytes(tr); return oe.repack(b, t)
        def missing_edit(b, t, p): b[0].code = b[0].code[:0x101] + b"\x01" + b[0].code[0x102:]; return oe.repack(b, t)
        def longer(b, t, p): return p + b"\0"
        def one_block(b, t, p): return oe.repack(b[:1], t)
        def model(b, t, p):
            for blk in b:
                h = bytearray(blk.header); h[2] ^= 1; blk.header = bytes(h)
                tr = bytearray(blk.trailer); tr[2] ^= 1; blk.trailer = bytes(tr)
            return oe.repack(b, t)
        hexes = lambda offs: sorted(map(hex, offs))
        expect = {
            extra_code: [f"block 0 changes {hexes([0x10, 0x101, 0x30B, 0x30C])} != intended {hexes([0x101, 0x30B, 0x30C])}",
                         f"file bytes changed outside the edits and the checksum: ['{hex(32 + 0x10 + oe.LANES[0])}']"],
            missing_edit: [f"block 0 changes {hexes([0x30B, 0x30C])} != intended {hexes([0x101, 0x30B, 0x30C])}"],
            longer: [f"size {len(patchable()) + 1} != stock {len(patchable())}", "tail differs"],
        }
        for change, failures in expect.items():
            self.assertEqual(self.tampered(change), failures, change.__name__)
        got = self.tampered(one_block)
        self.assertEqual(got[:2], [f"size {len(patchable()) - 96} != stock {len(patchable())}", "block count differs"])
        self.assertTrue(got[2].startswith("file bytes changed outside the edits and the checksum: ") and len(got) == 3)
        def many(b, t, p): b[1].code = bytes(x ^ 0xFF for x in b[1].code); return oe.repack(b, t)
        listed = self.tampered(many)[1].split(": ", 1)[1]
        self.assertEqual(listed.count("0x"), 8)                   # at most 8 offsets in the message
        # block 1 starts after block 0 (64 + 0x400 bytes); its byte 0 is scrambled to LANES[0]
        got = self.tampered(other_block)
        self.assertEqual(got[0], "block 1 code differs")
        self.assertIn(hex(64 + 0x400 + 32 + oe.LANES[0]), got[1])
        self.assertTrue(got[1].startswith("file bytes changed outside the edits and the checksum: "))
        got = self.tampered(tail)
        self.assertEqual(got[0], "tail differs")
        self.assertIn(hex(2 * 64 + 0x400 + 32 + 4), got[1])           # "tail" -> "TAIL": its first changed byte
        got = self.tampered(header0)
        self.assertEqual(got[0], "block 0 header differs")
        self.assertEqual(got[1], "block 0 trailer differs")
        got = self.tampered(model)
        self.assertEqual(got[:2], ["block 0 header differs", "block 0 trailer differs"])
        self.assertEqual(got[-1], "model bytes differ")

    def test_refusal_messages(self):
        with self.assertRaises(SystemExit) as c:
            mk.patch(patchable(req30=0))
        self.assertEqual(str(c.exception), "refusing: edits found {'edit1': [257], 'edit2': []}, need exactly one of each")
        real = mk.find
        try:
            mk.find = lambda c: {"edit1": [0x100], "edit2": [0x30B]}
            with self.assertRaises(SystemExit) as c:
                mk.patch(patchable())
            self.assertEqual(str(c.exception), "refusing: stock bytes at the sites are not 01 / C9")
        finally:
            mk.find = real

    def test_only_the_scrambled_edit_places_and_the_checksum_change_in_the_file(self):
        stock = patchable()
        patched, edits = mk.patch(stock)
        changed = {i for i, (a, b) in enumerate(zip(stock, patched)) if a != b}
        L = len(oe.unpack(stock)[0][0].code)
        self.assertTrue(changed <= {32 + o - o % 16 + oe.LANES[o % 16] for o in edits} | set(range(60 + L, 64 + L)))
        self.assertTrue({32 + 0x100 + oe.LANES[1], 32 + 0x300 + oe.LANES[11], 32 + 0x300 + oe.LANES[12]} <= changed)


if __name__ == "__main__":
    unittest.main(verbosity=1)
