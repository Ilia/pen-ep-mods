"""Self-checks for merge_specs.py.  python3 -I tools/test_merge_specs.py"""
import contextlib, hashlib, io, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import merge_specs as ms
import oe
from test_tools import image


def op(off, new, block=0, note="", **kw):
    return {"block": block, "offset": off, "expect": "ff" * (len(new) // 2), "new": new, "note": note, **kw}


BASE = [op("0x10", "aabb"), op("0x20", "cc"), op("0x30", "dd")]


class Pieces(unittest.TestCase):
    def test_canon_ignores_note_and_case_but_not_bytes_or_block(self):
        a = op("0x1A", "AABB", note="x")
        self.assertEqual(ms.canon(a), ms.canon(op("0x1a", "aabb", note="y")))
        self.assertNotEqual(ms.canon(a), ms.canon(op("0x1a", "aabc")))
        self.assertNotEqual(ms.canon(a), ms.canon(op("0x1b", "aabb")))
        self.assertNotEqual(ms.canon(a), ms.canon(op("0x1a", "aabb", block=1)))
        self.assertNotEqual(ms.canon(a), ms.canon({**op("0x1a", "aabb"), "expect": "0000"}))

    def test_canon_ignores_key_order_and_expect_case(self):
        a = {"new": "aa", "block": 0, "expect": "FF", "offset": "0x1"}
        b = {"offset": "0x1", "expect": "ff", "block": 0, "new": "aa"}
        self.assertEqual(ms.canon(a), ms.canon(b))

    def test_canon_of_parts(self):
        p = {"block": 0, "offset": "0x10", "expect_sha256": "ab", "parts": [{"hex": "AA"}, {"copy": "0x1F", "length": 4}]}
        q = {**p, "parts": [{"hex": "aa"}, {"copy": "0x1f", "length": 4}]}
        self.assertEqual(ms.canon(p), ms.canon(q))
        self.assertNotEqual(ms.canon(p), ms.canon({**p, "parts": [{"hex": "aa"}, {"copy": "0x20", "length": 4}]}))
        self.assertNotEqual(ms.canon(p), ms.canon({**p, "parts": [{"hex": "aa"}, {"copy": "0x1f", "length": 5}]}))

    def test_span(self):
        self.assertEqual(ms.span(op("0x10", "aabbcc", block=2)), (2, 0x10, 0x13))
        p = {"block": 1, "offset": "0x100", "expect_sha256": "x", "parts": [{"hex": "aabb"}, {"copy": "0x5", "length": 7}, {"hex": "cc"}]}
        self.assertEqual(ms.span(p), (1, 0x100, 0x100 + 2 + 7 + 1))

    def test_touch_and_covers(self):
        a = op("0x10", "aabbccdd")                      # 0x10-0x13
        self.assertTrue(ms.touch(a, op("0x13", "ee")))
        self.assertFalse(ms.touch(a, op("0x0e", "eeee")))      # ends right where a starts
        self.assertTrue(ms.touch(op("0x0f", "eeee"), a))
        self.assertFalse(ms.touch(a, op("0x14", "ee")))   # adjacent is not touching
        self.assertFalse(ms.touch(op("0x0e", "eeee"), a))
        self.assertFalse(ms.touch(a, op("0x10", "aabbccdd", block=1)))
        self.assertTrue(ms.covers(a, op("0x10", "aabbccdd")))
        self.assertTrue(ms.covers(a, op("0x11", "aa")))
        self.assertTrue(ms.covers(a, op("0x13", "aa")))
        self.assertFalse(ms.covers(a, op("0x0f", "aabb")))
        self.assertFalse(ms.covers(a, op("0x13", "aabb")))
        self.assertFalse(ms.covers(a, op("0x11", "aa", block=1)))
        self.assertFalse(ms.covers(op("0x11", "aa"), a))

    def test_where(self):
        self.assertEqual(ms.where(op("0x10", "aabb", block=1)), "block 1 0x10-0x11")
        p = {"block": 1, "offset": "0x100", "parts": [{"hex": "aabb"}, {"copy": "0x5", "length": 7}, {"hex": "cc"}]}
        self.assertEqual(ms.where(p), "block 1 0x100-0x109")          # whole bytes: the end is an integer


class Merge(unittest.TestCase):
    def test_an_overlap_after_a_pair_that_does_not_touch_is_still_found(self):
        x, y, z = op("0x50", "11"), op("0x60", "22"), op("0x50", "33")     # x, y apart; x, z on the same byte
        ops, rep = ms.merge(BASE, {"x": BASE + [x], "y": BASE + [y], "z": BASE + [z]})
        self.assertEqual(rep["conflicts"], ["block 0 0x50-0x50 (x) and block 0 0x50-0x50 (z) overlap with different bytes"])

    def test_nothing_changed_gives_the_base(self):
        ops, rep = ms.merge(BASE, {"a": BASE, "b": BASE})
        self.assertEqual(ops, BASE)
        self.assertEqual(rep, {"dups": [], "superseded": [], "dropped": [], "conflicts": []})

    def test_disjoint_changes_are_a_union_base_first_then_in_spec_order(self):
        a, b, c = op("0x100", "01"), op("0x200", "02"), op("0x300", "03")
        ops, rep = ms.merge(BASE, {"a": BASE + [a, c], "b": BASE + [b]})
        self.assertEqual(ops, BASE + [a, c, b])
        self.assertEqual(rep["conflicts"], [])

    def test_identical_change_is_kept_once_and_reported(self):
        a1, a2 = op("0x100", "ABCD", note="one"), op("0x100", "abcd", note="two")
        ops, rep = ms.merge(BASE, {"a": BASE + [a1], "b": BASE + [a2]})
        self.assertEqual(ops, BASE + [a1])
        self.assertEqual(rep["dups"], ["block 0 0x100-0x101 in a + b"])
        self.assertEqual(rep["conflicts"], [])

    def test_a_change_in_one_spec_only_is_not_a_dup(self):
        self.assertEqual(ms.merge(BASE, {"a": BASE + [op("0x100", "01")], "b": BASE})[1]["dups"], [])

    def test_different_changes_on_the_same_bytes_conflict(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabb")], "b": BASE + [op("0x101", "cc")]})
        self.assertEqual(rep["conflicts"], ["block 0 0x100-0x101 (a) and block 0 0x101-0x101 (b) overlap with different bytes"])

    def test_adjacent_changes_do_not_conflict(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabb")], "b": BASE + [op("0x102", "cc")]})
        self.assertEqual(rep["conflicts"], [])

    def test_changes_in_different_blocks_do_not_conflict(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabb")], "b": BASE + [op("0x100", "cc", block=1)]})
        self.assertEqual(rep["conflicts"], [])

    def test_take_wins_where_it_covers(self):
        mine, theirs = op("0x100", "aabbcc"), op("0x100", "aabb")
        ops, rep = ms.merge(BASE, {"a": BASE + [theirs], "t": BASE + [mine]}, take="t")
        self.assertEqual(ops, BASE + [mine])
        self.assertEqual(rep["dropped"], ["block 0 0x100-0x101 (a) -> t's block 0 0x100-0x102"])
        self.assertEqual(rep["conflicts"], [])

    def test_dropped_and_conflict_lines_name_every_owner(self):
        mine, theirs = op("0x100", "aabbcc"), op("0x100", "aabb")
        _, rep = ms.merge(BASE, {"a": BASE + [theirs], "b": BASE + [theirs], "t": BASE + [mine]}, take="t")
        self.assertEqual(rep["dropped"], ["block 0 0x100-0x101 (a+b) -> t's block 0 0x100-0x102"])
        _, rep = ms.merge(BASE, {"a": BASE + [theirs], "b": BASE + [theirs], "c": BASE + [mine], "d": BASE + [mine]})
        self.assertEqual(rep["conflicts"], ["block 0 0x100-0x101 (a+b) and block 0 0x100-0x102 (c+d) overlap with different bytes"])

    def test_take_wins_in_either_argument_order(self):
        mine, theirs = op("0x100", "aabbcc"), op("0x101", "aa")
        ops, rep = ms.merge(BASE, {"t": BASE + [mine], "a": BASE + [theirs]}, take="t")
        self.assertEqual((ops, rep["conflicts"]), (BASE + [mine], []))

    def test_take_that_does_not_cover_still_conflicts(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabb")], "t": BASE + [op("0x101", "aabb")]}, take="t")
        self.assertEqual(len(rep["conflicts"]), 1)
        self.assertEqual(rep["dropped"], [])

    def test_take_does_not_resolve_two_other_specs(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabbcc")], "b": BASE + [op("0x100", "aabb")], "t": BASE}, take="t")
        self.assertEqual(len(rep["conflicts"]), 1)

    def test_take_does_not_win_against_a_change_it_also_made(self):
        same = op("0x100", "aabb")
        ops, rep = ms.merge(BASE, {"t": BASE + [same, op("0x100", "aabbcc")], "a": BASE + [same]}, take="t")
        self.assertEqual(len(rep["conflicts"]), 1)    # t's own two ops overlap: not resolved by take

    def test_no_take_means_no_winner(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x100", "aabbcc")], "b": BASE + [op("0x100", "aabb")]})
        self.assertEqual(len(rep["conflicts"]), 1)

    def test_replaced_base_op_is_superseded_and_the_rest_kept(self):
        new = op("0x20", "ee")
        rest = [BASE[0], BASE[2]]
        ops, rep = ms.merge(BASE, {"a": rest + [new], "b": BASE})
        self.assertEqual(ops, rest + [new])
        self.assertEqual(rep["superseded"], ["block 0 0x20-0x20 replaced by a"])
        self.assertEqual(rep["conflicts"], [])

    def test_two_specs_replacing_the_same_base_op_differently_conflict(self):
        rest = [BASE[0], BASE[2]]
        _, rep = ms.merge(BASE, {"a": rest + [op("0x20", "ee")], "b": rest + [op("0x20", "ff")]})
        self.assertEqual(rep["superseded"], ["block 0 0x20-0x20 replaced by a+b"])
        self.assertEqual(len(rep["conflicts"]), 1)

    def test_a_base_op_replaced_by_a_longer_change_is_superseded(self):
        ops, rep = ms.merge(BASE, {"a": [BASE[0], BASE[2], op("0x1f", "aabbccdd")]})
        self.assertEqual((ops[-1]["offset"], rep["superseded"], rep["conflicts"]), ("0x1f", ["block 0 0x20-0x20 replaced by a"], []))

    def test_a_base_op_left_out_with_nothing_in_its_place_conflicts(self):
        _, rep = ms.merge(BASE, {"a": [BASE[0], BASE[2]]})
        self.assertEqual(rep["conflicts"], ["a drops base op block 0 0x20-0x20 without replacing it"])

    def test_a_change_on_a_base_op_the_spec_also_carries_conflicts(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x10", "ee")]})
        self.assertEqual(rep["conflicts"], ["a changes bytes of base op block 0 0x10-0x11 that it also carries"])

    def test_a_base_op_in_another_block_is_not_touched(self):
        _, rep = ms.merge(BASE, {"a": BASE + [op("0x10", "ee", block=1)]})
        self.assertEqual(rep["conflicts"], [])


class Cli(unittest.TestCase):
    STOCK = image(bytes(range(64)))
    NAME = "OLY_E_085_1600_0000_0000.BIN"

    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.d = Path(self._d.name)
        (self.d / "firmware").mkdir()
        (self.d / "firmware" / self.NAME).write_bytes(self.STOCK)
        self.root, oe.ROOT, ms.ROOT = oe.ROOT, self.d, self.d
        self.addCleanup(self._d.cleanup)
        self.addCleanup(setattr, oe, "ROOT", self.root)
        self.addCleanup(setattr, ms, "ROOT", self.root)
        self.sha = hashlib.sha256(self.STOCK).hexdigest()

    def spec(self, name, ops, pin=False, stock=None):
        s = {"name": name, "stock": self.NAME, "stock_sha256": stock or self.sha, "ops": ops}
        if pin:
            s["sha256"] = "pinned" + name
        (self.d / f"{name}.json").write_text(json.dumps(s))
        return str(self.d / f"{name}.json")

    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = ms.main(["--name", "m", "--description", "Desc.", *args])
        return code, out.getvalue()

    def ops(self):
        return [{"block": 0, "offset": "0x10", "expect": "1011", "new": "ffee"}]

    def test_merge_writes_an_unpinned_spec_with_the_parts_listed(self):
        base = self.spec("base", self.ops())
        a = self.spec("a", self.ops() + [{"block": 0, "offset": "0x20", "expect": "20", "new": "00"}], pin=True)
        b = self.spec("b", self.ops() + [{"block": 0, "offset": "0x30", "expect": "30", "new": "01"}])
        out = self.d / "out.json"
        code, text = self.run_main("--base", base, str(out), a, b)
        self.assertEqual(code, 0)
        self.assertEqual(text.splitlines()[-1], f"{out}: 3 ops")
        got = json.loads(out.read_text())
        self.assertEqual((got["name"], got["stock"], got["stock_sha256"], "sha256" in got), ("m", self.NAME, self.sha, False))
        built_b = hashlib.sha256(ms.make.apply(self.STOCK, json.loads(Path(b).read_text())["ops"])[0]).hexdigest()
        self.assertEqual(got["description"], f"Desc. Parts (sha256 of each part's own build): a pinneda, b {built_b} (unpinned).")
        self.assertEqual([o["offset"] for o in got["ops"]], ["0x10", "0x20", "0x30"])
        data, _ = ms.make.apply(self.STOCK, got["ops"])        # and it builds
        self.assertEqual(oe.unpack(data)[0][0].code[0x10:0x12], bytes.fromhex("ffee"))

    def test_conflict_exits_1_lists_it_and_writes_nothing(self):
        base = self.spec("base", [])
        a = self.spec("a", [{"block": 0, "offset": "0x10", "expect": "1011", "new": "aaaa"}])
        b = self.spec("b", [{"block": 0, "offset": "0x11", "expect": "11", "new": "bb"}])
        out = self.d / "out.json"
        code, text = self.run_main("--base", base, str(out), a, b)
        self.assertEqual(code, 1)
        self.assertEqual(text.splitlines()[-2:], ["CONFLICTS (1):", "  block 0 0x10-0x11 (a) and block 0 0x11-0x11 (b) overlap with different bytes"])
        self.assertFalse(out.exists())

    def test_take_by_spec_file(self):
        base = self.spec("base", [])
        a = self.spec("a", [{"block": 0, "offset": "0x10", "expect": "1011", "new": "aaaa"}])
        t = self.spec("t", [{"block": 0, "offset": "0x10", "expect": "10111213", "new": "bbbbbbbb"}])
        out = self.d / "out.json"
        code, text = self.run_main("--base", base, "--take", t, str(out), a, t)
        self.assertEqual(code, 0)
        self.assertIn("dropped (1):", text)
        self.assertEqual(json.loads(out.read_text())["ops"][0]["new"], "bbbbbbbb")
        self.assertEqual(text.splitlines()[:2], ["dups (0):", "superseded (0):"])
        self.assertEqual(text.splitlines()[2:4], ["dropped (1):", "  block 0 0x10-0x11 (a) -> t's block 0 0x10-0x13"])
        self.assertEqual(out.read_text(), json.dumps(json.loads(out.read_text()), indent=1) + "\n")

    def test_take_must_be_one_of_the_specs(self):
        base = self.spec("base", [])
        a, t = self.spec("a", []), self.spec("t", [])
        with self.assertRaises(SystemExit) as e:
            self.run_main("--base", base, "--take", t, str(self.d / "o.json"), a)
        self.assertEqual(str(e.exception), "refusing: --take names a spec that is not being merged")

    def test_other_stock_is_refused(self):
        base = self.spec("base", [])
        a = self.spec("a", [], stock="0" * 64)
        with self.assertRaises(SystemExit) as e:
            self.run_main("--base", base, str(self.d / "o.json"), a)
        self.assertEqual(str(e.exception), "refusing: a is not over the base's stock file")

    def test_same_name_twice_is_refused(self):
        base = self.spec("base", [])
        a = self.spec("a", [])
        with self.assertRaises(SystemExit) as e:
            self.run_main("--base", base, str(self.d / "o.json"), a, a)
        self.assertEqual(str(e.exception), "refusing: two specs with the same name")

    def test_name_description_and_base_are_required(self):
        base, a = self.spec("base", []), self.spec("a", [])
        full = ["--base", base, "--name", "m", "--description", "D", str(self.d / "o.json"), a]
        for flag in ("--base", "--name", "--description"):
            argv = list(full)
            i = argv.index(flag)
            del argv[i:i + 2]
            with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()):
                ms.main(argv)
            self.assertEqual(e.exception.code, 2)

    def test_report_sections_are_printed(self):
        base = self.spec("base", self.ops())
        a = self.spec("a", self.ops())
        out = self.d / "out.json"
        code, text = self.run_main("--base", base, str(out), a)
        self.assertEqual((code, text.splitlines()[:3]), (0, ["dups (0):", "superseded (0):", "dropped (0):"]))


if __name__ == "__main__":
    unittest.main()
