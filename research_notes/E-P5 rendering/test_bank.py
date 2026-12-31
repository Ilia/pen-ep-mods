"""Verify the packed layout, source guards, native string boundaries and rebuild."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import subprocess
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"builds/e-p5-v27-bank.json").exists())
sys.path.insert(0, str(HERE))
import build_bank as bank

EXPECTED = json.loads((ROOT/"builds/e-p5-v27-bank-pasm.json").read_text())
STOCK = ROOT/"build/OLY_E_108_1800_0000_0000"
TEXT = (STOCK/"b1.bin").read_bytes()


class Bank(unittest.TestCase):
    def test_rebuild(self):
        def checked(path, digest):
            for part in path.parents:
                if part == ROOT:
                    break
                self.assertIn(part,part.parent.iterdir())
            self.assertIn(path,path.parent.iterdir())
            return verify(path, digest)

        verify = bank.checked
        with patch.object(bank, "ROOT", ROOT), patch.object(bank, "checked", checked):
            result = bank.spec()
        self.assertEqual(result, EXPECTED)
        self.assertEqual(result["sha256"], "798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2")
        payload = {op["note"]: bytes.fromhex(op["new"]) for op in result["ops"]}
        data = payload["Twelve recipes"]
        self.assertEqual(len(data), 6912)
        self.assertEqual(sha256(data).hexdigest()[:16], "c8ce1d1f33506366")
        main = (STOCK/"b0.bin").read_bytes()
        for op in result["ops"]:
            if op["note"] in ("Film routing","Twelve recipes","Single Drive for films"):
                at = int(op["offset"],16)
                n = len(payload[op["note"]])
                self.assertTrue(0x7e120100 <= bank.BASE+at < bank.BASE+at+n <= 0x7e128000)
                self.assertEqual(main[at:at+n], b"\xff"*n)

    def test_guards(self):
        path = HERE/"bank.S"
        with self.assertRaises(ValueError) as error:
            bank.checked(path,"0"*64)
        self.assertEqual(error.exception.args,(path,))
        with patch.object(bank,"NAMES",("L"*500,)*12):
            with self.assertRaisesRegex(ValueError,"^English ART group exceeds original space$"):
                list(bank.labels(TEXT))

    def test_assembly(self):
        def tool(args,cwd):
            self.assertEqual(Path(cwd).parent,ROOT/"build")
            self.assertIn(Path(args[0]), Path(args[0]).parent.iterdir())
            for arg in args[1:]:
                if str(arg).lower().endswith((".o",".elf",".bin")):
                    self.assertEqual(arg,arg.lower(), "inconsistent filename on a case-sensitive volume")

        def symbols(args, *, cwd, text):
            tool(args,cwd)
            self.assertIs(text,True)
            return subprocess.check_output(args,cwd=cwd,text=text)

        def run(args, *, cwd, check):
            self.assertIs(check,True)
            tool(args,cwd)
            if args[0].endswith("-as"):
                self.assertEqual(args[-1], HERE/"bank.S")
            if args[0].endswith("-ld"):
                self.assertIn("--no-relax",args)
                self.assertEqual(args[args.index("-e")+1],"exposure")
            return subprocess.run(args,cwd=cwd,check=check)

        read = Path.read_bytes
        def read_exact(path):
            self.assertIn(path,path.parent.iterdir())
            return read(path)

        with patch.object(bank,"ROOT",ROOT), patch.object(bank,"run",run), \
                patch.object(bank,"check_output",symbols), patch.object(Path,"read_bytes",read_exact):
            code, addresses = bank.assemble()
        self.assertEqual(code.hex(),next(o["new"] for o in EXPECTED["ops"] if o["note"]=="Film routing"))
        self.assertEqual(addresses["matrix"],0x7e1203ab)
        self.assertEqual(addresses["matrix_return"],0x7e2304d4)

    def test_drive_sources(self):
        def row(fmt, data, off):
            if off != 0x7e53bd98-bank.BASE:
                self.assertEqual((off+bank.BASE-0x7e512240)%16,0)
            return unpack_from(fmt,data,off)
        with patch.object(bank,"unpack_from",row):
            changes = list(bank.drive((STOCK/"b0.bin").read_bytes()))
        self.assertEqual(len(changes[-1][1]),7380)

    def test_directory(self):
        def read(text):
            for pointer in unpack_from("<2317I",text,0x368f64):
                start = pointer-0xbff2a208+0x34e9e8
                yield text[start:start+256].decode("utf-16le","replace").split("\0")[0]

        text = bytearray(TEXT)
        for op in bank.labels(TEXT):
            start = int(op["offset"],16)
            data = bytes.fromhex(op["new"])
            text[start:start+len(data)] = data
        old, new = list(read(TEXT)), list(read(text))
        expected = old.copy()
        for i, (plain, icon) in enumerate(zip(
                [67,68,66,65,64,69,61,60,63,62,1452,1717],
                [597,598,599,600,601,602,603,582,650,583,1453,1718])):
            expected[plain] = bank.NAMES[i]
            expected[icon] = old[icon][:6] + bank.NAMES[i]
        self.assertEqual(new,expected)


if __name__ == "__main__":
    unittest.main()
