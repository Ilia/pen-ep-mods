"""Guard the extra E085 ART routes against shared tables and occupied data."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v27
import build_ten
import private_bank as bank


class TenSlots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (bank.ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
        cls.ops = json.loads((bank.ROOT / "builds/e-p3-v27-sa.json").read_bytes())["ops"]
        build_v27.description(cls.main, cls.ops)
        cls.original = staticmethod(bank.inherited(cls.main, cls.ops))
        cls.linked = bank.assemble(cls.original, bank.EXTRA)

    def test_rebuild(self):
        spec = build_ten.build()
        builds = bank.ROOT / "builds"
        self.assertEqual(spec, json.loads((builds / "e-p3-v27-ten.json").read_bytes()))
        self.assertEqual(spec["sha256"], "60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0")
        self.assertIn("#211", spec["description"])
        trial = json.loads((builds / "e-p3-v27-controls-live.json").read_bytes())["ops"]
        ops = spec["ops"]
        read = bank.inherited(self.main, ops)
        self.assertEqual(sha256(read(bank.E085, len(self.main))).hexdigest(),
                         "ddf028349b0a66ea0baea3e379fe9209ad5d8431f7c16e13ff2a7be0b7b2b998")
        self.assertEqual(read(0x6EA7F000, 10), "2.7\0\0".encode("utf-16le"))
        self.assertEqual([o for o in ops if o["block"]], [o for o in trial if o["block"]])
        self.assertEqual(ops[390:411], trial[390:411])
        self.assertEqual(read(0x6EA75100, 0x10C0), bank.inherited(self.main, trial)(0x6EA75100, 0x10C0))
        self.assertEqual(read(0x6EA6D20A, 5), bytes.fromhex("cff0f8feb4"))

    def test_refuses_wrong_stock_or_repack(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                build_ten.build()
        with patch.object(build_v27, "unpack", return_value=([unittest.mock.Mock()] * 2, None)), \
                patch.object(build_ten, "combine", return_value=[]), \
                patch.object(build_v27, "apply", return_value=(b"wrong", {})), \
                patch.object(build_v27, "verify", return_value=["bad checksum"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad checksum"):
                build_ten.build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "differs from the ten-slot candidate"):
                build_ten.build()

    def test_refuses_overlap_with_extra_rows(self):
        resources = (bank.ROOT / "build/OLY_E_085_1600_0000_0000/b1.bin").read_bytes()
        install = bank.install

        def collide(main, ops, *, ten):
            install(main, ops, ten=ten)
            ops.append(dict(block=0, offset=hex(0x6EA76200 - bank.E085), new="00"))

        with patch.object(bank, "install", side_effect=collide):
            with self.assertRaisesRegex(ValueError, "overlap"):
                build_ten.combine(self.main, resources)

    def test_install(self):
        ops = deepcopy(self.ops)
        bank.install(self.main, ops, ten=True)
        build_v27.check_ranges(ops)
        read = bank.inherited(self.main, ops)
        default = unpack("<32I", read(0x6EA71C00, 128))
        private = unpack("<32I", read(0x6EA71B00, 128))
        self.assertEqual(default, unpack("<32I", read(0x6EA71A00, 128)))
        self.assertEqual(default[:24], tuple(bank.TABLES[:24]))
        self.assertEqual(default[24:27], (0x6E87A780, 0x6EA71C80, 0x6EA78A10))
        self.assertEqual(default[27:], (0x6E949664, 0x6E949864, 0x6E949A64, 0x6E946064, 0x6E945E64))
        self.assertEqual(private, default[:24] + (0xAEA73200, 0xAEA73300, 0xAEA73340) + default[27:])
        for directory, offset in [(default, 0), (private, bank.UNCACHED)]:
            self.assertEqual(read(directory[24] - offset, 160), self.original(0x6E87A780, 160))
            self.assertEqual(unpack("<10I", read(directory[25] - offset, 40)), (0,) * 5 + (0x6EA7F9C0,) + (0,) * 4)
            self.assertEqual(read(directory[26] - offset, 40), b"\x80" * 40)
        for address, length in [(0x6EA76200, 2944), (0x6EA73400, 440)]:
            self.assertEqual(read(address, length), bytes(length))
        # The next native instruction and the old CINE gain data stay in place.
        for address, length in [(0x6E87A840, 112), (0x6EA7F728, 792), *[(a, 512) for a in default[27:]]]:
            self.assertEqual(read(address, length), self.original(address, length))
        self.assertEqual(read(0x6E87A72D, 6), bytes.fromhex("fcdda81ca76e"))
        self.assertEqual(read(0x6EA71CA8, 40), read(0x6E87A840, 32) + pack("<4H", 14, 2304, 20, 2304))
        self.assertEqual(read(0x6E87A70F, 2), b"\xa0\x0a")
        for pc in [0x6EA7780C, 0x6EA77862, 0x6EA7F6A6, 0x6EA7F6D0]:
            self.assertEqual(read(pc, 2), b"\xa0\x0a" if pc < 0x6EA7F600 else b"\xa0\x09")
        for pc in [0x6EA7F607, 0x6E765744, 0x6E76574D, 0x6E765756, 0x6E7657AD, 0x6E7657B8]:
            opcode, delta, pad = unpack("<BiB", read(pc, 6))
            self.assertEqual((opcode, pad), (0xDC, 0xCB))
            self.assertTrue(bank.BANK <= pc + delta < bank.WORKER)

    def test_occupied(self):
        main = bytearray(self.main)
        for base, size in [(0x6EA71A00, 128), (0x6EA71B00, 128), (0x6EA71C00, 128), (0x6EA71C80, 40),
                           (0x6EA71CA8, 40), (0x6EA78A28, 16), (0x6EA73300, 40), (0x6EA73340, 40),
                           (0x6EA73400, 440), (0x6EA76200, 2944)]:
            for at in [base, base + size - 1]:
                main[at - bank.E085] ^= 1
                with self.assertRaisesRegex(ValueError, hex(base)):
                    bank.storage(main, self.original, True)
                main[at - bank.E085] ^= 1

    def test_inherited_guards(self):
        for pc, replacement in [(0x6E765744, "fcdc6498946e"), (0x6E7657B8, "fcdd645e946e"),
                                (0x6E7656ED, "fcdc6496946e")]:
            with self.assertRaisesRegex(ValueError, hex(pc)):
                bank.routes(lambda a, n: bytes.fromhex(replacement) if a == pc else self.original(a, n), bank.EXTRA)
        for pc in [0x6E87A70F, 0x6E87A72D, 0x6EA7F607, 0x6EA7F6A6, 0x6EA7F6D0, 0x6EA7780C, 0x6EA77862]:
            with self.assertRaisesRegex(ValueError, hex(pc)):
                bank.extend_consumers(self.main, deepcopy(self.ops),
                                      lambda a, n: bytes(n) if a == pc else self.original(a, n), self.linked[0])
        symbols, code, worker = self.linked
        with patch.object(bank, "link", return_value=b""):
            with self.assertRaisesRegex(ValueError, "bank overlay"):
                bank.install(self.main, deepcopy(self.ops), ten=True)
        for a, b in [(code[:-1], worker), (code, worker[:-1])]:
            with patch.object(bank, "assemble", return_value=(symbols, a, b)):
                with self.assertRaisesRegex(ValueError, "bank code|task 82 reader"):
                    bank.install(self.main, deepcopy(self.ops), ten=True)


if __name__ == "__main__":
    unittest.main()
