"""Check the Custom Menu layout against the decoded stock E085 tables."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import custom_rows as rows
from build_overlay import ROOT, check_ranges
from make import part


class CustomRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = bytearray((ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes())
        cls.example = rows.Row(224, 114, 426, 104, 107, 114)

    def test_preserve_stock_rows(self):
        # Distinct fields reveal a label mixed up with a help or node ID.
        adds = {7: (0, 1, 2), 21: (3, 4), 24: (5,), 41: (6,)}
        extra = {at: [rows.Row(500+i, 7040+i, 1100+i, 107, 300+i, 65521) for i in ids]
                 for at, ids in adds.items()}
        ops = rows.relocate(self.main, extra)
        base = json.loads((ROOT / "builds/e-p3-v27-overlay.json").read_bytes())
        check_ranges(base["ops"] + ops)
        data = {}
        for op in ops:
            self.assertEqual(op["block"], 0)
            at = int(op["offset"], 16)
            new = bytes.fromhex(op["new"]) if "new" in op else b"".join(part(self.main, p) for p in op["parts"])
            old = self.main[at:at + len(new)]
            if "expect" in op:
                self.assertEqual(old.hex(), op["expect"])
            else:
                self.assertEqual(sha256(old).hexdigest(), op["expect_sha256"])
            data[at + 0x6E601420] = new
        self.assertEqual(len(data), 39)
        self.assertEqual(data[0x6EAF9908], pack("<10H", 14, 6, 2, 19, 10, 3, 10, 7, 3, 6))
        self.assertEqual(data[0x6EA75A00], bytes(160))
        self.assertEqual(data[0x6F0DF21B], b"\xa0\0")
        for offset in (0x2BC, 0x3EB, 0x441, 0x49C, 0x4F0):
            self.assertEqual(data[0x6F0DF000 + offset], b"\x4f")
        for offset in (0x2C9, 0x457, 0x4FD):
            self.assertEqual(data[0x6F0DF000 + offset], b"\x50")
        for old, new, count in [(0x6F1DAAAC, 0x6EA75100, 10), (0x6F1DBB3C, 0x6EA75700, 10),
                                (0x60716328, 0x6EA75A00, 6)]:
            sites = [a for a, value in data.items() if value == pack("<I", new)]
            self.assertEqual(len(sites), count)
            self.assertEqual(self.main.count(pack("<I", old)), count)
            for a in sites:
                self.assertEqual(unpack_from("<I", self.main, a - 0x6E601420)[0], old)
        self.check_records(data[0x6EA75100], data[0x6EA75700], adds)

    def check_records(self, items, children, adds):
        pos, local = 0, [0] * 10
        for i in range(73):
            tab, label, setting, _, help_id, value, flags = unpack_from("<HHI4H", self.main, 0xBD968C + 16*i)
            self.assertEqual(unpack_from("<HHI4H", items, 16*pos),
                             (tab, label, setting, local[tab], help_id, value, flags))
            self.assertEqual(unpack_from("<II", children, 8*pos), unpack_from("<II", self.main, 0xBDA71C + 8*i))
            pos += 1
            local[tab] += 1
            for j in adds.get(i, ()):
                self.assertEqual(unpack_from("<HHI4H", items, 16*pos),
                                 (tab, 500+j, 7040+j, local[tab], 1100+j, 107, 0))
                self.assertEqual(unpack_from("<II", children, 8*pos), (300+j, 65521))
                pos += 1
                local[tab] += 1
        self.assertEqual(items[16*pos:], b"\xff" * 16)
        self.assertEqual(children[8*pos:], bytes(8))

    def test_limits(self):
        for invalid in [{}, {-1: [self.example]}, {73: [self.example]}, {0: []}]:
            with self.assertRaisesRegex(ValueError, "anchors"):
                rows.relocate(self.main, invalid)
        # Fill the item table exactly, including the final sentinel.
        fit = {0: [self.example]*9, 11: [self.example]*13}
        rows.relocate(self.main, fit)
        for too_many in [fit | {72: [self.example]}, {24: [self.example]*5}]:
            with self.assertRaisesRegex(ValueError, "capacity"):
                rows.relocate(self.main, too_many)

    def test_guards(self):
        additions = {7: [self.example]}
        code = rows.link_store()
        with self.assertRaisesRegex(ValueError, "store image"):
            rows.store_ops(self.main, code[:-1])
        for addr, size in [(0x6F1DAAAC, 1168), (0x6F1DBB3C, 584), (0x6EA159D0, 8040), (0x6E6753AC, 28)]:
            for index in [addr - 0x6E601420, addr - 0x6E601420 + size - 1]:
                self.main[index] ^= 1
                try:
                    with self.assertRaisesRegex(ValueError, f"stock Custom Menu table at {addr:#x}"):
                        rows.relocate(self.main, additions)
                        rows.store_ops(self.main, code)
                finally:
                    self.main[index] ^= 1
        for op in rows.relocate(self.main, additions) + rows.store_ops(self.main, code):
            start = int(op["offset"], 16)
            length = {0x6EA75100: 1200, 0x6EA75700: 600}.get(start + 0x6E601420, len(op.get("new", "")) // 2)
            for index in {start, start + length - 1}:
                self.main[index] ^= 1
                try:
                    with self.assertRaisesRegex(ValueError, "Custom Menu"):
                        rows.relocate(self.main, additions)
                        rows.store_ops(self.main, code)
                finally:
                    self.main[index] ^= 1

    def test_store(self):
        code = rows.link_store()
        ops = rows.store_ops(self.main, code)
        check_ranges(ops + rows.relocate(self.main, {7: [self.example]}))
        data = {int(o["offset"], 16) + 0x6E601420: bytes.fromhex(o["new"]) for o in ops}
        self.assertEqual(len(data), 5)
        self.assertEqual(data[0x6EA71000], code)
        self.assertEqual(data[0x6EA75B00], bytes(48))
        for site, target, tail in [(0x6E85E1D8, 0x6EA71000, b""), (0x6E85E22A, 0x6EA71050, b"\xcb"),
                                   (0x6E8FA6B6, 0x6EA710A0, b"\xcb")]:
            jump = data[site]
            self.assertEqual(jump[0], 0xDC)
            self.assertEqual(unpack_from("<i", jump, 1)[0] + site, target)
            self.assertEqual(jump[5:], tail)


if __name__ == "__main__":
    unittest.main()
