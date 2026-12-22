"""Builder and placement checks for the E068 INFO/key diagnostic probe."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_clean as b


class CleanProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=json.loads((b.ROOT/"builds/e-p1-v26-s0.json").read_text())
        stock=(b.ROOT/"firmware"/cls.base["stock"]).read_bytes()
        cls.stock_code=b.make.unpack(stock)[0][0].code
        cls.tmp=TemporaryDirectory()
        cls.elf,cls.symbols=b.assemble(Path(cls.tmp.name))
        cls.ops=b.operations(cls.base,cls.stock_code,cls.elf,cls.symbols)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_operations_match_pinned_candidate(self):
        spec=json.loads((b.ROOT/"builds/e-p1-v27-cleanp.json").read_text())
        self.assertEqual(spec["name"],b.NAME)
        self.assertEqual(b.NAME,"e-p1-v27-cleanp")
        self.assertEqual(b.CONTROL,"ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f")
        self.assertEqual(spec["sha256"],"163a0cee9bc4bf8fab9903f1d31dd59bf25c1d6da74e2a252e7295c88f080cd4")
        self.assertIn("#51",spec["description"])
        self.assertEqual(self.ops,spec["ops"])
        self.assertEqual(len(self.ops),196)
        added=[op for op in self.ops if op["note"].startswith("#51")]
        self.assertEqual({int(op["offset"],16) for op in added},
                         {0x205e0,0x39e72e,0x30bff,0x1a2de0,0x1a89e0})

    def test_hook_and_initial_data(self):
        sections={name:(a,d) for name,a,d in b.elf_ops.sections(self.elf)}
        data=sections[".data"][1]
        self.assertEqual(len(data),28)
        self.assertEqual(data,b"\x00\xa5\x00\x00"+b"\x00"*24)
        hook=sections[".keyhook"][1]
        target=0x6f1c201f+struct.unpack_from("<i",hook,1)[0]
        self.assertEqual(target,self.symbols["clean_key"])
        self.assertIn(bytes.fromhex("3e5298fccc61d8d70a"),sections[".text"][1])
        source=(b.HERE/"src/clean.c").read_text()
        self.assertIn("#define CLEAN_KEY 0u",source)
        self.assertIn("#define SYNC_ENABLED 0u",source)
        self.assertNotIn("ov_user",source)
        self.assertNotIn("ov_set",source)

    def test_reject_bad_layout(self):
        original={name:(a,d) for name,a,d in b.elf_ops.sections(self.elf)}
        cases=[]
        missing=dict(original);del missing[".keyhook"];cases.append(missing)
        for name,data in [(".text",b"x"*0x1201),(".data",b"x"*27),
                          (".startup",b"x"*22),(".lvhook",b"x"*8),(".keyhook",b"\0"*5)]:
            changed=dict(original);changed[name]=(original[name][0],data);cases.append(changed)
        replay=original[".text"][1].replace(bytes.fromhex("3e5298fccc61d8d70a"),b"\0"*9)
        changed=dict(original);changed[".text"]=(original[".text"][0],replay);cases.append(changed)
        for sections in cases:
            with patch.object(b.elf_ops,"sections",return_value=[(name,a,d) for name,(a,d) in sections.items()]):
                with self.assertRaises(SystemExit):
                    b.operations(self.base,self.stock_code,self.elf,self.symbols)
        with self.assertRaises(SystemExit):
            b.operations(self.base,self.stock_code,self.elf,{**self.symbols,"clean_key":self.symbols["clean_key"]+1})
        # Keep the replay present so the size check, not a later check, decides.
        for size,valid in [(0x1200,True),(0x1201,False)]:
            changed=dict(original)
            text=original[".text"][1]+b"\xff"*(size-len(original[".text"][1]))
            changed[".text"]=(original[".text"][0],text)
            with patch.object(b.elf_ops,"sections",return_value=[(name,a,d) for name,(a,d) in changed.items()]):
                if valid:
                    self.assertEqual(len(b.operations(self.base,self.stock_code,self.elf,self.symbols)),196)
                else:
                    with self.assertRaisesRegex(SystemExit,"reserved run"):
                        b.operations(self.base,self.stock_code,self.elf,self.symbols)
        with self.assertRaises(SystemExit):
            b.operations({**self.base,"ops":[]},self.stock_code,self.elf,self.symbols)

    def test_reject_bad_inputs_and_failed_verification(self):
        with patch.object(b.make,"apply",return_value=(b"wrong",{})):
            with self.assertRaisesRegex(SystemExit,"stage-0 control"):
                b.build()
        with patch.object(b.hashlib,"sha256") as digest:
            digest.return_value.hexdigest.return_value="wrong"
            with self.assertRaisesRegex(SystemExit,"stock"):
                b.build()
        with patch.object(b,"CONTROL",hashlib.sha256(b"control").hexdigest()), \
                patch.object(b.make,"apply",side_effect=[(b"control",{}),(b"candidate",{})]*2), \
                patch.object(b.make,"unpack",return_value=([SimpleNamespace(code=self.stock_code)],)), \
                patch.object(b,"assemble",return_value=(self.elf,self.symbols)), \
                patch.object(b,"operations",return_value=self.ops), \
                patch.object(b.make,"verify",return_value=["bad image"]) as verify:
            with self.assertRaisesRegex(SystemExit,"bad image"):
                b.build()
            verify.return_value=[]
            spec=b.build()
            self.assertEqual(spec["name"],b.NAME)
            self.assertEqual(spec["sha256"],hashlib.sha256(b"candidate").hexdigest())
            self.assertEqual(len(spec["ops"]),196)


if __name__=="__main__":
    unittest.main()
