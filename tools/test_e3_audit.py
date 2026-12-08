"""Self-checks for e3_audit.py.  python3 -I tools/test_e3_audit.py"""
import contextlib, io, struct, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import e3_audit as a
from test_tools import image

B = a.BASE


def w(v: int) -> bytes:
    return struct.pack("<I", v)


class Runs(unittest.TestCase):
    def test_runs_and_gap(self):
        x, y = bytes(20), bytearray(20)
        y[2] = y[4] = y[15] = 1
        self.assertEqual(a.runs(x, bytes(y)), [(2, 3), (4, 5), (15, 16)])
        self.assertEqual(a.runs(x, bytes(y), gap=1), [(2, 5), (15, 16)])
        self.assertEqual(a.runs(x, bytes(y), gap=2), [(2, 5), (15, 16)])
        self.assertEqual(a.runs(x, bytes(y), gap=10), [(2, 16)])
        self.assertEqual(a.runs(x, x), [])


class Pointers(unittest.TestCase):
    def test_plain_alias_alignment_and_range(self):
        t = B + 0x100
        code = w(t) + w(t + 0x40000000) + b"\0" + w(t + 5) + w(t - 1) + w(t + 0x10) + bytes(8)
        # plain @0, uncached @4, unaligned plain @9 (inside [lo,hi)); t-1 and t+0x10 are outside
        self.assertEqual(a.pointers(code, t, t + 0x10), [0, 4, 9])
        self.assertEqual(a.pointers(code, t, t + 0x11), [0, 4, 9, 17])
        self.assertEqual(a.pointers(code, t + 1, t + 0x10), [9])


class Kind(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(a.kind(bytes(8), 4), "data")
        self.assertEqual(a.kind(b"\xfc\xdc\0\0\0\0", 2), "imm32")
        self.assertEqual(a.kind(b"\xfc\xdc\0\0\0\0", 3), "noise")
        self.assertEqual(a.kind(b"\xfb\xdc\0\0\0\0", 2), "noise")
        self.assertEqual(a.kind(b"\xfc\0", 1), "noise")      # o < 2 never indexes code[-1]


class Audit(unittest.TestCase):
    def test_audit_reports_runs_and_readers(self):
        target = 0x100
        stock = bytearray(0x200)
        stock[0x180:0x184] = w(B + target)            # a data word pointing at the table
        stock[0x1A1:0x1A3] = b"\xfc\xdc"              # imm32 opcode prefix ...
        stock[0x1A3:0x1A7] = w(B + target + 2)        # ... its operand points inside the run
        stock[0x1C0:0x1C4] = w(B + target + 0x20)     # inside the run itself: not a reader
        build = bytearray(stock)
        build[target:target + 4] = b"\1\1\1\1"
        out = a.audit(image(bytes(stock)), image(bytes(build)))
        self.assertEqual(out[0], "block 0: 1 runs, 4 bytes changed")
        self.assertIn(f"0x0000100-0x0000104 (4 B)  addr {B + target:#x}", out[1])
        self.assertIn(f"data 1 at {B + 0x180:#x} imm32 1 at {B + 0x1A3:#x} noise 0", out[1])
        self.assertEqual(len(out), 2)

    def test_audit_unchanged_and_other_blocks_listed_only(self):
        s = image(bytes(64), tail=b"") + image(bytes(32), tail=b"T")
        self.assertEqual(a.audit(s, s), ["block 0: 0 runs, 0 bytes changed", "block 1: 0 runs, 0 bytes changed"])
        b = bytearray(32)
        b[5] = 9
        out = a.audit(s, image(bytes(64), tail=b"") + image(bytes(b), tail=b"T"))
        self.assertEqual(out[1:], ["block 1: 1 runs, 1 bytes changed", "  0x0000005-0x0000006 (1 B)"])

    def test_slack_widens_the_lookup_below_the_run(self):
        stock = bytearray(0x200)
        stock[0x180:0x184] = w(B + 0xF0)              # 0x10 below the run
        build = bytearray(stock)
        build[0x100] = 1
        row = lambda **k: a.audit(image(bytes(stock)), image(bytes(build)), **k)[1]
        self.assertIn("data 1", row(slack=0x20))
        self.assertIn("data 0", row(slack=0x8))


def one_run_audit(stock_words: dict[int, int], run=(0x100, 0x108), **kw):
    """Audit a 0x200-byte block 0 whose stock holds LE words at the given offsets; the build changes the run."""
    stock = bytearray(0x200)
    for o, v in stock_words.items():
        stock[o:o + 4] = w(v)
    build = bytearray(stock)
    build[run[0]:run[1]] = b"\xaa" * (run[1] - run[0])
    return a.audit(image(bytes(stock)), image(bytes(build)), **kw)[1]


class Boundaries(unittest.TestCase):
    T = B + 0x100                               # the run's address

    def counted(self, off: int) -> bool:
        return " data 1 " in one_run_audit({off: self.T}) or " data 1\n" in one_run_audit({off: self.T}) + "\n"

    def test_reader_overlapping_the_run_is_not_a_reader(self):
        self.assertTrue(self.counted(0xFC))     # st-4: ends just below the run, a reader
        self.assertTrue(self.counted(0x108))    # e: starts right after the run, a reader
        self.assertEqual(one_run_audit({0xFD: self.T}).count("data 0"), 1)    # st-3: overlaps the run's first byte
        self.assertEqual(one_run_audit({0x107: self.T}).count("data 0"), 1)   # e-1: overlaps the run's last byte
        self.assertEqual(one_run_audit({0x100: self.T}).count("data 0"), 1)   # inside

    def test_aligned_word_overlapping_the_first_byte_is_not_a_reader(self):
        run, t = (0x103, 0x10B), B + 0x103
        self.assertIn("data 0", one_run_audit({0x100: t}, run=run))     # st-3, 4-aligned: overlaps byte st
        self.assertIn("data 1", one_run_audit({0xFC: t}, run=run))      # st-7: clear of it

    def test_default_slack_is_0x40(self):
        near, far = B + 0x100 - 0x40, B + 0x100 - 0x41
        self.assertIn("data 1 at", one_run_audit({0x180: near}))
        self.assertIn("data 0", one_run_audit({0x180: far}))
        self.assertIn("data 1 at", one_run_audit({0x180: far}, slack=0x41))

    def test_default_gap_is_16(self):
        s = bytearray(0x200)
        b = bytearray(s)
        b[0x100] = b[0x110] = 1                 # 15 equal bytes between: merged
        b[0x130] = 1                            # 31 equal bytes after 0x110: apart from the first run
        self.assertEqual(a.audit(image(bytes(s)), image(bytes(b)))[0], "block 0: 2 runs, 18 bytes changed")
        c = bytearray(s)
        c[0x100] = c[0x111] = 1                 # 16 equal bytes between: still merged; 17 would split
        self.assertEqual(a.audit(image(bytes(s)), image(bytes(c)))[0], "block 0: 1 runs, 18 bytes changed")
        d = bytearray(s)
        d[0x100] = d[0x112] = 1                 # 17 equal bytes between: two runs
        self.assertEqual(a.audit(image(bytes(s)), image(bytes(d)))[0], "block 0: 2 runs, 2 bytes changed")

    def test_row_lists_at_most_four_per_kind_and_only_data_and_imm32(self):
        words = {0x60: 0xFC}                                                    # the FC prefix byte at 0x60
        words.update({0x10 + 4 * i: self.T for i in range(5)})                  # 5 data readers
        words[0x41] = self.T                                                    # 1 noise (odd offset, no FC before)
        words[0x62] = self.T                                                    # imm32: FC two bytes before
        row = one_run_audit(words)
        d = " ".join(f"{B + 0x10 + 4 * i:#x}" for i in range(4))
        self.assertTrue(row.endswith(f"data 5 at {d} imm32 1 at {B + 0x62:#x} noise 1"), row)


class Main(unittest.TestCase):
    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            s, b = Path(d, "s.bin"), Path(d, "b.bin")
            s.write_bytes(image(bytes(32)))
            b.write_bytes(image(bytes(31) + b"\1"))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(a.main([str(b), str(s)]), 0)
                self.assertEqual(a.main([]), 2)
            self.assertTrue(buf.getvalue().startswith("block 0: 1 runs, 1 bytes changed\n  0x000001f-0x0000020"))
            self.assertIn("python3 -I tools/e3_audit.py", buf.getvalue())

    def test_main_defaults_to_the_stock_file(self):
        with tempfile.TemporaryDirectory() as d:
            s, b = Path(d, "s.bin"), Path(d, "b.bin")
            s.write_bytes(image(bytes(32)))
            b.write_bytes(image(bytes(32)))
            a.STOCK, old = s, a.STOCK
            try:
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(a.main([str(b)]), 0)
            finally:
                a.STOCK = old
            self.assertEqual(buf.getvalue(), "block 0: 0 runs, 0 bytes changed\n")


if __name__ == "__main__":
    unittest.main()
