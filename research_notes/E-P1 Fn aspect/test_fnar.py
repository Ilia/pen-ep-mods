"""Source and table checks for the E068 Fn trial. Needs stock and binutils."""
import json
from pathlib import Path
import struct
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from hashlib import sha256

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_fnar as f


def load(name):
    return json.loads((f.ROOT / "builds" / f"e-p1-v27-{name}.json").read_text())


class FnAspect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.control, cls.trial = load("crop"), load("fnar")
        stock = (f.ROOT / "firmware" / cls.control["stock"]).read_bytes()
        cls.stock = f.make.unpack(stock)[0][0].code
        image = f.make.apply(stock, cls.control["ops"])[0]
        from hashlib import sha256
        assert sha256(image).hexdigest() == f.CONTROL
        cls.before = f.make.unpack(image)[0][0].code

    def test_only_declared_sites(self):
        self.assertEqual(self.trial["name"],"e-p1-v27-fnar")
        self.assertEqual(f.NAME,self.trial["name"])
        self.assertIn("#66",self.trial["description"])
        self.assertEqual(self.trial["sha256"],"f059e2c7ea0a10d623f4189636a654e9a2d00a32369dbb47e1530c542741b475")
        ops = f.operations(self.control["ops"], self.before, self.stock)
        self.assertEqual(ops, self.trial["ops"])
        keep = [op for op in ops if op in self.control["ops"]]
        self.assertEqual(len(keep), 484)
        self.assertEqual({int(op["offset"],16)+f.BASE for op in self.control["ops"] if op not in keep},
                         {0x6f330f60,0x6f4a480c,0x6f3341d0,0x6f460fcc,0x6f332b00,
                          0x6f429ad0,0x6f429ad8,0x6f429ae8,0x6f429af0})
        sites = {int(op["offset"],16)+f.BASE: bytes.fromhex(op["new"]) for op in ops if op not in keep}
        self.assertEqual(set(sites), {
            0x6f330f60,0x6f4a480c,0x6f460fcc,0x6f332b00,0x6f333000,0x6f3f51a0,
            0x6f333040,0x6f333070,0x6f3330a0,0x6f3330d0,0x6f45b36c,0x6f45b370,
            0x6f429ad0,0x6f429ad8,0x6f429ae8,0x6f429af0})
        self.assertEqual(struct.unpack("<12H",sites[0x6f330f60]),
                         (362,162,121,2123,129,33,2097,178,418,174,396,2000))
        self.assertEqual(sites[0x6f332b00][0x82:0x170],self.before[0x1a1762:0x1a1850])
        self.assertEqual(self.before[0x6f477c54-f.BASE:0x6f477c64-f.BASE],
                         struct.pack("<4I",13,0x6f4775bc,0x6f4772a4,0x6f4775f0))
        for addr,data in sites.items():
            if 0x6f332b00 <= addr < 0x6f333200:
                self.assertEqual(self.stock[addr-f.BASE:addr-f.BASE+len(data)], b"\xff"*len(data))

    def test_picker_and_key_ownership(self):
        def fields(fmt, addr):
            return struct.unpack_from("<"+fmt,self.before,addr-f.BASE)

        self.assertNotIn(396,[fields("I",0x6f3e94b0+12*i)[0] for i in range(52)])
        self.assertEqual(fields("4I",0x6f460fc0),(71,0x6f330f78,17,0x6f3341d0))
        self.assertEqual(self.before.count(struct.pack("<I",0x6f3341d0)),1)
        self.assertEqual(fields("3I",0x6f330f78+12*12),(1,150,712))
        self.assertEqual(fields("2I",0x6f45b36c),(0x6f3fea38,0x6f3fea68))
        self.assertEqual(fields("3I",0x6f4612c0),(266,0x6f4604e8,2))
        self.assertEqual(fields("6I",0x6f4604e8),(1,0,600,1,1,601))
        # D6: scan the full table, not just the bytes near the two slots.
        hits = []
        pointers = [a for a in fields("4800I",0x6f45aa0c) if f.BASE <= a < f.BASE+len(self.before)]
        self.assertEqual(len(pointers),4708)
        for addr in pointers:
            while (record := fields("12H",addr))[0]:
                if 600 in record or 601 in record:
                    hits.append((addr,record[:6]))
                addr += 24
        self.assertEqual(hits,[(0x6f44cf78,(8,20,84,136,51,600)),
                               (0x6f44cfa8,(8,20,84,136,51,601))])

    def test_reject_wrong_layout(self):
        for code in ({}, {f.GATE:b"bad", f.KEY:b"key"}):
            with patch.object(f,"assemble",return_value=code), self.assertRaisesRegex(SystemExit,"layout"):
                list(f.changes(self.before))
        with self.assertRaisesRegex(SystemExit,"operations"):
            f.operations([],self.before,self.stock)

    def test_reject_bad_inputs_and_failed_verify(self):
        with patch.object(f.make,"apply",return_value=(b"wrong",{})):
            with self.assertRaisesRegex(SystemExit,"crop control"):
                f.build()
        with patch.object(f,"sha256") as digest:
            digest.return_value.hexdigest.return_value = "wrong"
            with self.assertRaisesRegex(SystemExit,"stock"):
                f.build()
        with patch.object(f,"CONTROL",sha256(b"control").hexdigest()), \
                patch.object(f.make,"apply",side_effect=[(b"control",{}),(b"candidate",{})]*2), \
                patch.object(f.make,"unpack",return_value=([SimpleNamespace(code=self.before)],)), \
                patch.object(f,"operations",return_value=self.trial["ops"]), \
                patch.object(f.make,"verify",return_value=["bad output"]) as verify:
            with self.assertRaisesRegex(SystemExit,"bad output"):
                f.build()
            verify.return_value = []
            spec = f.build()
            self.assertEqual(spec["name"],f.NAME)
            self.assertEqual(spec["sha256"],sha256(b"candidate").hexdigest())
            self.assertEqual(len(spec["ops"]),500)


if __name__ == "__main__":
    unittest.main()
