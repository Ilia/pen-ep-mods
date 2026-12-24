"""#176: the generator of the E070 boot body: the committed files are its output, and drift in om-emu's text is refused.
    python3 -I emulator/ep2/test_gen_e070.py"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_e070 as g


class Gen(unittest.TestCase):
    def test_committed_files_are_the_output(self):
        text, missing = g.generate()
        self.assertEqual(text, g.OUT.read_text())
        self.assertEqual(g.osd(), g.OUT.with_name("e070osd.mjs").read_text())
        self.assertIn(0x7E4213F7, missing)

    def test_addresses_and_comments(self):
        missing = set()
        out = g.port("a(0x7E421020); b(0x7E4213F7); c(0x12345678); // 0x7E421020", g.table(), missing)
        self.assertEqual(out, "a(0x6F181420); b(0xFFFFFFF0); c(0x12345678); // 0x7E421020")
        self.assertEqual(missing, {0x7E4213F7})

    def test_drift_is_refused(self):
        good = g.port(g.SRC.read_text(), g.table(), set())
        for old in ("  addDevices", "e.block(0x9A000000, 'SD host'", "e.pins = new Map([", "export const BLOCKS = [", "if (!cam) e.hook(0x6F275E3D", "const sp = R[SP] >>> 0, m = e.r32(sp + 24), q"):
            if old in good:
                with self.subTest(old=old), self.assertRaises(SystemExit):
                    g.edit(good.replace(old, "x" + old[1:].replace("(", "[")))
        with self.assertRaises(SystemExit):
            g.rewrite("aa", [("a", "b")])


if __name__ == "__main__":
    unittest.main()
