"""Tests for the #175 evidence tools (crap_js.py, twin.py). Light: no emulator; twin's disassembly tests need the
toolchain and the unpacked stock blocks and skip without them.

    python3 -I "research_notes/E-P3 emulator parity/test_tools175.py"
"""
import re, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crap_js as cj  # noqa: E402
import twin  # noqa: E402

SRC = """// a comment with if and ? and &&
export function f(a) {
  if (a && a.b) return 'x ? y';
  const g = (z) => z ?? 1;
  return /a|b/.test(a) ? 1 : 2;
}
function h() {
  return 0;
}
"""
LCOV = """SF:m.mjs
FN:2,f
FN:4,anonymous_1
FN:7,h
DA:2,1
DA:3,1
DA:4,1
DA:5,0
DA:7,0
DA:8,0
BRDA:3,0,0,1
BRDA:3,0,1,0
end_of_record
"""


class Crap(unittest.TestCase):
    def test_blank_keeps_layout_and_hides_comments_strings_regexes(self):
        b = cj.blank(SRC)
        self.assertEqual(len(b), len(SRC))
        self.assertEqual(b.count("\n"), SRC.count("\n"))
        self.assertNotIn("comment", b)
        self.assertNotIn("x ? y", b)
        self.assertNotIn("a|b", b)
        self.assertIn("if (a && a.b)", b)

    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "m.mjs").write_text(SRC)
            rows = {r[1]: r for r in cj.report(cj.parse(LCOV), Path(d))}
        # f: if, &&, ? (the arrow's ?? is its own) -> 4; lines 3/4 hit (the arrow's line excluded), branches 1/2 -> 50 %
        self.assertEqual(rows["f"][3], 4)
        self.assertAlmostEqual(rows["f"][4], 0.5)
        self.assertEqual(rows["anonymous_1"][3], 2)
        self.assertEqual((rows["h"][3], rows["h"][4]), (1, 0.0))
        self.assertAlmostEqual(cj.crap(4, 0.5), 16 * 0.125 + 4)
        self.assertEqual(cj.crap(31, 1.0), 31)

    def test_main_exit_status(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "m.mjs").write_text(SRC)
            (Path(d) / "l.info").write_text(LCOV)
            self.assertEqual(cj.main([str(Path(d) / "l.info"), d]), 0)
            many = "export function k(a) {\n" + "  if (a) a++;\n" * 40 + "}\n"
            (Path(d) / "m.mjs").write_text(many)
            (Path(d) / "l.info").write_text("SF:m.mjs\nFN:1,k\nDA:2,0\nend_of_record\n")
            self.assertEqual(cj.main([str(Path(d) / "l.info"), d]), 1)


class Twin(unittest.TestCase):
    def test_masking(self):
        call = bytes.fromhex("dd5e2301002010")         # call d32,[a2],16: the displacement moves, the frame stays
        self.assertEqual([twin.masked(call, i) for i in range(7)], [False, True, True, True, True, False, False])
        movabs = bytes.fromhex("fca4705e6060")         # mov (abs32),d0
        self.assertEqual([twin.masked(movabs, i) for i in range(6)], [False, False, True, True, True, True])
        self.assertFalse(twin.masked(bytes.fromhex("dfc00c"), 2))
        self.assertEqual(twin.pattern([bytes.fromhex("c806")], True), re.escape(b"\xc8") + b".")
        self.assertEqual(twin.pattern([bytes.fromhex("c806")], False), re.escape(b"\xc8") + re.escape(b"\x06"))

    def test_shape_drops_addresses(self):
        self.assertEqual(twin.shape("movhu (0x60503a3a),d0"), twin.shape("movhu (0x6055f46a),d0"))
        self.assertNotEqual(twin.shape("cmp 75,d0"), twin.shape("cmp 76,d0"))
        self.assertEqual(twin.shape("call 0x7e457ced,[d2,d3,a2],16")[0], "call")

    @unittest.skipUnless(twin.OD.exists() and twin.BODIES["085"][1].exists() and twin.BODIES["101"][1].exists(), "toolchain or blocks missing")
    def test_battery_level_getter_twin(self):
        self.assertEqual(twin.find(0x7E53A340, 24, True, "101"), [0x6E734FDD])
        self.assertTrue(all(ok for _, _, ok in twin.twin(0x7E53A340, 0x6E734FDD, 24, "101")))
        self.assertEqual(twin.imm("085", 0x60605E70)[:2], [0x6E89AB4A, 0x6E89AF6C])
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(twin.main(["dis", "085", "0x6e89af67", "9"]), 0)
            self.assertEqual(twin.main(["find", "0x7E53A340", "24", "--rel8", "--src", "101"]), 0)
            self.assertEqual(twin.main(["find", "0x6F52FB4E", "20"]), 0)
            self.assertEqual(twin.main(["imm", "085", "0x60605E70"]), 0)
            self.assertEqual(twin.main(["nothing"]), 0)
        text = out.getvalue().splitlines()
        self.assertEqual(text[:3], ["0x6e89af67  00               clr d0", "0x6e89af68  4208             mov d0,(8,sp)",
                                    "0x6e89af6a  fca4705e6060     mov (0x60605e70),d0"])
        self.assertEqual(text[3], "0x7e53a340+24: 1 hit(s): 0x6e734fdd")
        self.assertIn("movhu (0x6055f46a),d0", text[4])
        self.assertIn("0x6f52fb4e+20: 0 hit(s): ", text)
        self.assertTrue(text[-1].startswith("0x6e89ab4a 0x6e89af6c 0x6e89b14f"))


if __name__ == "__main__":
    unittest.main()
