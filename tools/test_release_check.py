"""Self-checks for release_check.py.  python3 -I tools/test_release_check.py"""
import contextlib, hashlib, io, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import oe
import release_check as rc
from test_tools import image

STOCK = image(bytes(range(64)))
NAME = "OLY_E_085_1600_0000_0000.BIN"
OPS = [{"block": 0, "offset": "0x10", "expect": "1011", "new": "ffee"},
       {"block": 0, "offset": "0x20", "expect": "20", "new": "00"}]


def pinned() -> str:
    patched, _ = rc.make.apply(STOCK, OPS)
    return hashlib.sha256(patched).hexdigest()


class Sandbox(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.d = Path(self._d.name)
        (self.d / "builds").mkdir()
        (self.d / "firmware").mkdir()
        self.root, oe.ROOT = oe.ROOT, self.d
        self.addCleanup(self._d.cleanup)
        self.addCleanup(setattr, oe, "ROOT", self.root)

    def spec(self, name="t", stock=NAME, write_stock=True, **over):
        if write_stock:
            (self.d / "firmware" / stock).write_bytes(STOCK)
        s = {"name": name, "stock": stock, "stock_sha256": hashlib.sha256(STOCK).hexdigest(),
             "ops": OPS, "sha256": pinned(), **over}
        (self.d / "builds" / f"{name}.json").write_text(json.dumps(s))

    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc_ = rc.main(list(args))
        return rc_, out.getvalue().splitlines()


class Check(Sandbox):
    def test_pass(self):
        self.spec()
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(out, [f"{'t':<45} {'OK':<8} b0:3", "0 failed, 0 skipped"])

    def test_hash_mismatch_fails(self):
        self.spec(sha256="0" * 64)
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(out, [f"{'t':<45} {'FAIL: hash differs from pin':<8} ", "1 failed, 0 skipped"])

    def test_wrong_stock_hash_fails(self):
        self.spec(stock_sha256="0" * 64)
        self.assertEqual(rc.check(self.d / "builds/t.json"), ("FAIL: stock hash", {}))

    def test_bad_expect_fails_with_reason(self):
        self.spec(ops=[{"block": 0, "offset": "0x10", "expect": "0000", "new": "ffee"}])
        status, blocks = rc.check(self.d / "builds/t.json")
        self.assertEqual((status, blocks), ("FAIL: refusing: block 0 0x10 holds 1011, not 0000", {}))

    def test_verify_failures_fail(self):
        self.spec()
        orig = rc.make.verify
        rc.make.verify = lambda *a: ["x", "y"]
        self.addCleanup(setattr, rc.make, "verify", orig)
        self.assertEqual(rc.check(self.d / "builds/t.json"), ("FAIL: x; y", {}))

    def test_missing_stock_is_skipped_not_failed(self):
        self.spec("a")
        self.spec("b", stock="OLY_E_070_1302_0000_0000.BIN", write_stock=False)
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(out[1:], [f"{'b':<45} skipped (stock file missing)", "0 failed, 1 skipped"])

    def test_nothing_checked_fails(self):
        self.spec(write_stock=False)
        self.assertEqual(self.run_main(), (1, [f"{'t':<45} skipped (stock file missing)", "0 failed, 1 skipped",
                                               "nothing checked: run tools/fetch.py first"]))

    def test_unpinned_spec_is_ignored(self):
        self.spec(sha256="")
        self.assertEqual(self.run_main(), (1, ["0 failed, 0 skipped", "nothing checked: run tools/fetch.py first"]))

    def test_malformed_spec_is_a_fail_row_and_the_scan_goes_on(self):
        self.spec("a", ops=[{"block": 7, "offset": "0x10", "expect": "1011", "new": "ffee"}])
        self.spec("b")
        code, out = self.run_main()
        self.assertEqual((code, out[0], out[1].split()[:2], out[-1]),
                         (1, f"{'a':<45} {'FAIL: list index out of range':<8} ", ["b", "OK"], "1 failed, 0 skipped"))

    def test_one_failure_among_passes_exits_nonzero(self):
        self.spec("a")
        self.spec("b", sha256="1" * 64)
        code, out = self.run_main()
        self.assertEqual((code, out[-1]), (1, "1 failed, 0 skipped"))
        self.assertTrue(out[0].startswith("a ") and "OK" in out[0] and "FAIL" in out[1])

    def test_failed_spec_writes_no_archive(self):
        self.spec(sha256="0" * 64)
        self.run_main("--archive", str(self.d / "arc"))
        self.assertFalse((self.d / "arc").exists())


    def test_unpinned_and_skipped_specs_do_not_stop_the_scan(self):
        self.spec("a", sha256="")
        self.spec("b", stock="OLY_E_070_1302_0000_0000.BIN", write_stock=False)
        self.spec("c")
        code, out = self.run_main()
        self.assertEqual((code, out[0].split()[:2], out[-2:]),
                         (0, ["c", "OK"], [f"{'b':<45} skipped (stock file missing)", "0 failed, 1 skipped"]))

    def test_two_blocks_are_counted_separately(self):
        two = image(bytes(range(64)), tail=b"") + image(bytes(range(32)))
        (self.d / "firmware" / NAME).write_bytes(two)
        ops = OPS + [{"block": 1, "offset": "0x4", "expect": "0405", "new": "aa55"}]
        patched, _ = rc.make.apply(two, ops)
        self.spec(stock_sha256=hashlib.sha256(two).hexdigest(), ops=ops, sha256=hashlib.sha256(patched).hexdigest(),
                  write_stock=False)
        self.assertEqual(self.run_main()[1][0], f"{'t':<45} {'OK':<8} b0:3 b1:2")


class Ranges(unittest.TestCase):
    def test_merging(self):
        self.assertEqual(rc.runs([5, 3, 4, 9, 7, 8, 20]), [(3, 5), (7, 9), (20, 20)])
        self.assertEqual(rc.runs([]), [])
        self.assertEqual(rc.runs([1, 3]), [(1, 1), (3, 3)])


class Archive(Sandbox):
    def test_archive_lists_ranges_with_runtime_address(self):
        self.spec()
        arc = self.d / "out" / "arc"
        code, _ = self.run_main("--other", "--archive", str(arc))
        self.assertEqual(code, 0)
        self.assertEqual((arc / "t.txt").read_text(),
                         "block 0\n"
                         f"  0x10-0x11 (2 bytes)  addr {0x10 + 0x6E601420:#x}-{0x11 + 0x6E601420:#x}\n"
                         f"  0x20-0x20 (1 bytes)  addr {0x20 + 0x6E601420:#x}-{0x20 + 0x6E601420:#x}\n")
        self.assertEqual(self.run_main("--archive", str(arc))[0], 0)   # existing folder is fine

    def test_report_bases_per_body_and_only_block_0(self):
        for body, base in (("068", 0x6F191420), ("070", 0x6F181420)):
            self.assertEqual(rc.report({"stock": f"OLY_E_{body}_x"}, {0: [1]}),
                             f"block 0\n  0x1-0x1 (1 bytes)  addr {1 + base:#x}-{1 + base:#x}\n")
        self.assertEqual(rc.report({"stock": "OLY_E_085_x"}, {1: [2, 3]}), "block 1\n  0x2-0x3 (2 bytes)\n")
        self.assertEqual(rc.report({"stock": "OLY_E_999_x"}, {0: [2]}), "block 0\n  0x2-0x2 (1 bytes)\n")


class RealRepo(unittest.TestCase):
    ROOT = Path(__file__).resolve().parent.parent

    @unittest.skipUnless(any((Path(__file__).resolve().parent.parent / "firmware").glob("OLY_E_*.BIN")), "no stock firmware")
    def test_pinned_builds_match(self):
        specs = [p for p in sorted((self.ROOT / "builds").glob("*.json"))
                 if json.loads(p.read_text()).get("sha256")
                 and (self.ROOT / "firmware" / json.loads(p.read_text())["stock"]).exists()]
        self.assertTrue(specs)
        self.assertEqual(rc.check(specs[0])[0], "OK")


if __name__ == "__main__":
    unittest.main()
