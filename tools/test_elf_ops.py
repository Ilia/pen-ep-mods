"""Self-checks for elf_ops.py on synthetic ELFs.  python3 -I tools/test_elf_ops.py"""
import contextlib, io, json, struct, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import elf_ops as eo
from test_tools import image


def elf(secs, machine=eo.EM_MN10300, ident=b"\x7fELF\x01\x01\x01" + bytes(9)) -> bytes:
    """secs: [(name, type, flags, addr, data)] -> ELF32 LE with a section string table."""
    names = b"\0" + b"".join(s[0].encode() + b"\0" for s in secs) + b".shstrtab\0"
    body, heads, pos = b"", [bytes(40)], 52
    nameoff = 1
    for name, typ, flags, addr, data in secs:
        heads.append(struct.pack("<10I", nameoff, typ, flags, addr, pos + len(body), len(data), 0, 0, 1, 0))
        body += data
        nameoff += len(name) + 1
    heads.append(struct.pack("<10I", nameoff, 3, 0, 0, pos + len(body), len(names), 0, 0, 1, 0))
    body += names
    shoff = pos + len(body)
    hdr = ident + struct.pack("<HHIIIIIHHHHHH", 2, machine, 1, 0, 0, shoff, 0, 52, 0, 0, 40, len(heads), len(heads) - 1)
    return hdr + body + b"".join(heads)


CODE = bytes(range(256)) * 2        # stock block 0 for the tests: offset o holds o & 0xFF
BASE = 0x6F000000


class Sections(unittest.TestCase):
    def test_keeps_only_allocated_nonempty_progbits(self):
        e = elf([(".text", 1, 6, 0x6F000010, b"\xaa\xbb"), (".noload", 1, 0, 0x6F000020, b"\x01"),
                 (".bss", 8, 3, 0x6F000030, b"\x02"), (".empty", 1, 2, 0x6F000040, b""),
                 (".data", 1, 3, 0xAF000050, b"\xcc")])
        self.assertEqual(eo.sections(e), [(".text", 0x6F000010, b"\xaa\xbb"), (".data", 0xAF000050, b"\xcc")])

    def test_refuses_other_files(self):
        for bad in (b"junk" * 20, elf([], machine=3), elf([], ident=b"\x7fELF\x02\x01\x01" + bytes(9)),
                    elf([], ident=b"\x7fELF\x01\x02\x01" + bytes(9))):
            with self.assertRaisesRegex(SystemExit, r"^refusing: not a 32-bit little-endian mn10300 ELF$"):
                eo.sections(bad)


class Ops(unittest.TestCase):
    def test_expect_is_stock_and_alias_folds(self):
        e = elf([(".text", 1, 6, 0x6F000010, b"\xaa\xbb"), (".data", 1, 3, 0xAF000050, b"\xcc")])
        ops = eo.to_ops(e, CODE, BASE)
        self.assertEqual([(o["offset"], o["expect"], o["new"]) for o in ops],
                         [("0x10", "1011", "aabb"), ("0x50", "50", "cc")])
        self.assertEqual({o["block"] for o in ops}, {0})
        self.assertIn(".text at 0x6f000010 (2 B", ops[0]["note"])

    def test_bounds(self):
        for addr, size in ((0x6EFFFFFF, 1), (0x6F000000 + len(CODE) - 1, 2)):
            with self.assertRaisesRegex(SystemExit, r"^refusing: section \.t at 0x[0-9a-f]+ is outside block 0$"):
                eo.to_ops(elf([(".t", 1, 2, addr, bytes(size))]), CODE, BASE)
        eo.to_ops(elf([(".t", 1, 2, 0x6F000000, b"\1"), (".u", 1, 2, 0x6F000000 + len(CODE) - 1, b"\1")]), CODE, BASE)

    def test_default_base_is_the_e_p1_block(self):
        ops = eo.to_ops(elf([(".t", 1, 2, 0x6F191430, b"\1")]), CODE)
        self.assertEqual(ops[0]["offset"], "0x10")


class Cli(unittest.TestCase):
    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = eo.main(list(args))
        return rc, out.getvalue()

    def test_usage(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 2)
        self.assertIn("elf_ops.py", out)

    def test_prints_ops_json(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.elf").write_bytes(elf([(".t", 1, 2, 0x6F191430, b"\x01")]))
            (Path(d) / "s.BIN").write_bytes(image(bytes(64)))
            rc, out = self.run_main(str(Path(d) / "a.elf"), str(Path(d) / "s.BIN"))
        self.assertEqual(rc, 0)
        ops = json.loads(out)
        self.assertEqual((ops[0]["offset"], ops[0]["expect"], ops[0]["new"]), ("0x10", "00", "01"))


if __name__ == "__main__":
    unittest.main()
