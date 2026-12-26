"""Self-checks for oe.py and no_ibis_sites.py on synthetic data.  python3 -I tools/test_tools.py"""
import contextlib, hashlib, io, json, os, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).parent))
import oe
from no_ibis_sites import call_counts, find
import make as mk
import port_film_xp as pf
import check_no_ibis_v as cv
import port_ep1_film_mod as fm
import epm2mod_luts as el


def header(length: int, model=b"\x08\x50") -> bytes:
    h = b"OE" + model + b"\0" * 4 + struct.pack("<II", 0x402C0000, length) + struct.pack("<H", 0x1600) + b"\0\0"
    h += struct.pack("<H", 0x100)
    return h + b"\0" * (32 - len(h))


def image(code: bytes, tail=b"OM\x08\x50tail") -> bytes:
    return oe.repack([oe.Block(header(len(code)), code, header(len(code))[:28] + b"\0" * 4)], tail)


class Container(unittest.TestCase):
    def test_decode_follows_lanes(self):
        enc = bytes(range(16))
        self.assertEqual(oe.decode(enc), bytes(LANE ^ 0xFF for LANE in oe.LANES))

    def test_encode_inverts_decode(self):
        data = os.urandom(64)
        self.assertEqual(oe.decode(oe.encode(data)), data)
        self.assertEqual(oe.encode(oe.decode(data)), data)

    def test_round_trip_and_fields(self):
        code = os.urandom(48)
        data = image(code)
        blocks, tail = oe.unpack(data)
        self.assertEqual((len(blocks), blocks[0].code, tail), (1, code, b"OM\x08\x50tail"))
        self.assertEqual((blocks[0].addr, blocks[0].kind, blocks[0].model), (0x402C0000, 0x100, "0850"))
        self.assertEqual(oe.repack(blocks, tail), data)

    def test_two_blocks(self):
        a, b = os.urandom(32), os.urandom(16)
        data = image(a, tail=b"") + image(b, tail=b"T")
        blocks, tail = oe.unpack(data)
        self.assertEqual([x.code for x in blocks], [a, b])
        self.assertEqual(tail, b"T")

    def test_repack_keeps_every_block(self):
        a, b = os.urandom(32), os.urandom(16)
        blocks = [oe.unpack(image(x, tail=b""))[0][0] for x in (a, b)]
        self.assertEqual([x.code for x in oe.unpack(oe.repack(blocks, b"T"))[0]], [a, b])

    def test_patch_gets_valid_checksum(self):
        blocks, tail = oe.unpack(image(bytes(32)))
        blocks[0].code = b"\x01" + bytes(31)
        patched = oe.repack(blocks, tail)
        self.assertEqual(oe.unpack(patched)[0][0].code[0], 1)

    def test_rejects_bad_checksum(self):
        data = bytearray(image(os.urandom(32)))
        data[40] ^= 0x01
        with self.assertRaisesRegex(ValueError, "block 0 at 0x0"):
            oe.unpack(bytes(data))

    def test_rejects_trailer_not_matching_header(self):
        data = bytearray(image(bytes(32)))
        data[32 + 32 + 8] ^= 0x01            # trailer copy of the address
        data[32 + 32 + 28] ^= 0x01           # keep the sum at 0
        with self.assertRaises(ValueError):
            oe.unpack(bytes(data))


class Cli(unittest.TestCase):
    def test_check_and_unpack(self):
        code = os.urandom(32)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "X.BIN"
            f.write_bytes(image(code))
            out, root = io.StringIO(), oe.ROOT
            oe.ROOT = Path(d)
            try:
                with contextlib.redirect_stdout(out):
                    oe.main("check", [str(f)])
                    oe.main("unpack", [str(f)])
                    oe.main("unpack", [str(f)])      # again: the folder already exists
            finally:
                oe.ROOT = root
            self.assertIn("X.BIN: 1 blocks, model 0850, round-trip OK", out.getvalue())
            self.assertIn(f"{Path(d) / 'build' / 'X' / 'b0.bin'}  kind 0x100 addr 0x402c0000 32 bytes", out.getvalue())
            self.assertEqual((Path(d) / "build" / "X" / "b0.bin").read_bytes(), code)

    def test_check_reports_a_failed_round_trip_and_exits_1(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "X.BIN"
            f.write_bytes(image(bytes(32)))
            out = io.StringIO()
            with patch.object(oe, "repack", return_value=b"other"), contextlib.redirect_stdout(out), \
                    self.assertRaises(SystemExit) as e:
                oe.main("check", [str(f)])
            self.assertEqual(e.exception.code, 1)
            self.assertEqual(out.getvalue(), "X.BIN: 1 blocks, model 0850, round-trip FAILED\n")


def call16(at: int, target: int) -> bytes:
    return b"\xcd" + struct.pack("<h", target - at) + b"\0\0"


def call32(at: int, target: int) -> bytes:
    return b"\xdd" + struct.pack("<i", target - at) + b"\0\0"


SETTER = b"\x80\x01\xfc\x83\x64\x34\x4f\x60\xde\x00\x00\xfc\xac\x64\x34\x4f\x60\xde"
REQ30 = (b"\xfc\xa8\xd1\x3a\x50\x60\xf8\x24\x0c\xa0\x02\xc9\x16\x91\x51\x71\xa0\x00\xc8\x0c\xf0\x05"
         b"\xfc\xcc\x02\x82\x00\x00")


def firmware(getter_calls: int, setter_calls=1) -> tuple[bytes, int]:
    code = bytearray(0x400)
    s = 0x100
    code[s:s + len(SETTER)] = SETTER
    at = 0x200
    for i in range(setter_calls):
        code[at:at + 5] = call16(at, s); at += 8
    for i in range(getter_calls):
        c = call32(at, s + 11) if i % 2 else call16(at, s + 11)
        code[at:at + len(c)] = c; at += 8
    return bytes(code), s


class Finder(unittest.TestCase):
    def test_call_counts_backward_and_both_forms(self):
        code = bytearray(64)
        code[40:45] = call16(40, 8)
        code[50:57] = call32(50, 8)
        code[20:25] = call16(20, 30)
        self.assertEqual(call_counts(bytes(code), {8, 30, 9}), {8: 2, 30: 1, 9: 0})

    def test_call_counts_reads_calls_ending_at_the_last_byte(self):
        code = bytearray(32)
        code[32 - 3:] = call16(32 - 3, 4)[:3]
        self.assertEqual(call_counts(bytes(code), {4}), {4: 1})
        code = bytearray(32)
        code[32 - 5:] = call32(32 - 5, 4)[:5]
        self.assertEqual(call_counts(bytes(code), {4}), {4: 1})
        code[32 - 4] = 0xDD                  # a DD with only 3 bytes after it is not a call
        self.assertEqual(call_counts(bytes(code[:30]), {4}), {4: 0})

    def test_edit1_needs_one_setter_call_and_eight_getter_calls(self):
        code, s = firmware(8)
        self.assertEqual(find(code)["edit1"], [s + 1])
        self.assertEqual(find(firmware(7)[0])["edit1"], [])
        self.assertEqual(find(firmware(8, setter_calls=2)[0])["edit1"], [])

    def test_edit1_needs_getter_on_same_variable(self):
        code = bytearray(firmware(8)[0])
        code[0x100 + 13] ^= 1
        self.assertEqual(find(bytes(code))["edit1"], [])

    def test_edit2_points_at_branch(self):
        code = bytes(16) + REQ30 + bytes(16)
        self.assertEqual(find(code)["edit2"], [16 + 11])
        self.assertEqual(find(code.replace(b"\x02\x82", b"\x03\x82"))["edit2"], [])


def two_blocks(code: bytes, other=b"\x11" * 32) -> bytes:
    """A firmware file: main block `code`, a second block, an OM tail."""
    b0 = oe.Block(header(len(code)), code, header(len(code))[:28] + b"\0" * 4)
    b1 = oe.Block(header(len(other)), other, header(len(other))[:28] + b"\0" * 4)
    return oe.repack([b0, b1], b"OM\x08\x50tail")


def patchable(getter_calls=8, req30=1) -> bytes:
    code = bytearray(firmware(getter_calls)[0])
    for k in range(req30):
        code[0x300 + 0x30 * k:0x300 + 0x30 * k + len(REQ30)] = REQ30
    return two_blocks(bytes(code))


NO_IBIS = [{"block": 0, "offset": "0x101", "expect": "01", "new": "00"},
           {"block": 0, "offset": "0x30B", "expect": "c916", "new": "cbcb"}]


def BODY_CHECKS(root: Path) -> dict:
    """The body checks make.py must run after check_pen.mjs, in order, each on the candidate snapshot (#174 #175 #176)."""
    node = root / "build/node/bin/node"
    return {"070": [[node, root / "emulator/check_e070.mjs"], [node, root / "emulator/check_e070_live.mjs"]],
            "085": [[sys.executable, "-I", root / "emulator/check_e085.py"], [node, root / "emulator/check_e085_lv.mjs"]]}


class Make(unittest.TestCase):
    def test_apply_changes_exactly_the_spec_bytes(self):
        stock = patchable()
        patched, edits = mk.apply(stock, NO_IBIS)
        self.assertEqual(edits, {(0, 0x101): 0x00, (0, 0x30B): 0xCB, (0, 0x30C): 0xCB})
        self.assertEqual(mk.verify(stock, patched, edits), [])
        code = oe.unpack(patched)[0][0].code
        self.assertEqual((code[0x101], code[0x30B:0x30D]), (0x00, b"\xcb\xcb"))

    def test_apply_refusals(self):
        cases = {
            "refusing: block 0 0x101 holds 00, not 01": [{"block": 0, "offset": "0x101", "expect": "01", "new": "00"}] * 2,
            "refusing: block 0 0x100 holds 80, not 01": [{"block": 0, "offset": "0x100", "expect": "01", "new": "00"}],
            "refusing: op at block 0 0x101 changes length": [{"block": 0, "offset": "0x101", "expect": "01", "new": "0000"}],
            "refusing: two ops touch block 0 0x30c": [{"block": 0, "offset": "0x30B", "expect": "c916", "new": "cbcb"},
                                                      {"block": 0, "offset": "0x30C", "expect": "cb", "new": "cc"}],
        }
        cases_second_byte = [{"block": 0, "offset": "0x30C", "expect": "16", "new": "cb"},
                             {"block": 0, "offset": "0x30B", "expect": "c9cb", "new": "cbcc"}]
        with self.assertRaises(SystemExit) as c:
            mk.apply(patchable(), cases_second_byte)
        self.assertEqual(str(c.exception), "refusing: two ops touch block 0 0x30c")
        for msg, ops in cases.items():
            with self.assertRaises(SystemExit) as c:
                mk.apply(patchable(), ops)
            self.assertEqual(str(c.exception), msg)

    def test_expect_by_sha256_and_case(self):
        stock = patchable()
        code = oe.unpack(stock)[0][0].code
        sha = lambda b: hashlib.sha256(b).hexdigest()
        hashed = [{"block": 0, "offset": "0x101", "expect_sha256": sha(code[0x101:0x102]), "new": "00"},
                  {"block": 0, "offset": "0x30B", "expect": "C916", "new": "cbcb"}]
        self.assertEqual(mk.apply(stock, hashed), mk.apply(stock, NO_IBIS))
        refusals = {
            "refusing: block 0 0x101: the 1 stock bytes there do not have the expected sha256":
                {"offset": "0x101", "expect_sha256": sha(b"\x00"), "new": "00"},
            "refusing: block 0 0x3ff: the 2 stock bytes there do not have the expected sha256":
                {"offset": "0x3FF", "expect_sha256": sha(code[0x3FF:]), "new": "0000"},
            f"refusing: block 0 0x3ff holds {code[0x3FF:].hex()}, not {code[0x3FF:].hex()}00":
                {"offset": "0x3FF", "expect": code[0x3FF:].hex() + "00", "new": "0000"},
        }
        for msg, op in refusals.items():
            with self.assertRaises(SystemExit) as c:
                mk.apply(stock, [{"block": 0, **op}])
            self.assertEqual(str(c.exception), msg)

    def test_parts_copy_stock_bytes_and_hex(self):
        stock = patchable()
        code = oe.unpack(stock)[0][0].code
        sha = lambda b: hashlib.sha256(b).hexdigest()
        dst = 0x200
        want = code[0x100:0x104] + bytes.fromhex("aabb") + code[0x300:0x302]
        op = {"block": 0, "offset": hex(dst), "expect_sha256": sha(code[dst:dst + 8]),
              "parts": [{"copy": "0x100", "length": 4}, {"hex": "AABB"}, {"copy": "0x300", "length": 2}]}
        patched, edits = mk.apply(stock, [op])
        self.assertEqual(oe.unpack(patched)[0][0].code[dst:dst + 8], want)
        self.assertEqual(edits, {(0, dst + i): v for i, v in enumerate(want) if code[dst + i] != v})
        # the copy reads the STOCK block, not bytes an earlier op changed
        first = {"block": 0, "offset": "0x100", "expect": code[0x100:0x102].hex(), "new": "ffff"}
        self.assertEqual(oe.unpack(mk.apply(stock, [first, op])[0])[0][0].code[dst:dst + 8], want)
        for src, n in (("0x3FF", 2), ("0x10", 0), ("0x10", -1)):
            with self.assertRaises(SystemExit) as c:
                mk.apply(stock, [{**op, "parts": [{"copy": src, "length": n}], "expect_sha256": sha(code[dst:dst + max(n, 0)])}])
            self.assertEqual(str(c.exception), f"refusing: copy of {n} bytes from {int(src, 16):#x} is outside the block")
        self.assertEqual(mk.part(code, {"copy": "0x3FE", "length": 2}), code[0x3FE:0x400])
        self.assertEqual(mk.part(code, {"copy": "0x10", "length": 1}), code[0x10:0x11])     # the shortest copy

    def test_an_op_that_rewrites_a_byte_unchanged_is_not_an_edit(self):
        patched, edits = mk.apply(patchable(), [{"block": 0, "offset": "0x100", "expect": "8001", "new": "8000"}])
        self.assertEqual(edits, {(0, 0x101): 0x00})

    def test_edits_in_a_third_block_are_placed_by_every_block_before(self):
        b = [oe.Block(header(n), bytes([x]) * n, header(n)[:28] + b"\0" * 4) for n, x in ((0x40, 1), (0x20, 2), (0x30, 3))]
        stock = oe.repack(b, b"OM")
        patched, edits = mk.apply(stock, [{"block": 2, "offset": "0x7", "expect": "03", "new": "09"}])
        self.assertEqual(mk.verify(stock, patched, edits), [])
        self.assertIn(64 + 0x40 + 64 + 0x20 + 32 + 7 - 7 + oe.LANES[7], {i for i, (x, y) in enumerate(zip(stock, patched)) if x != y})

    def test_long_ops_list_at_most_8_offsets(self):
        stock = patchable()
        ops = [{"block": 1, "offset": "0x0", "expect": "11" * 10, "new": "22" * 10}]
        patched, edits = mk.apply(stock, ops)
        blocks, tail = oe.unpack(patched)
        blocks[1].code = b"\x11" + blocks[1].code[1:]
        msg = mk.verify(stock, oe.repack(blocks, tail), edits)[0]
        self.assertEqual(msg.split(" != intended ")[1].count("0x"), 8)

    def test_edits_in_another_block(self):
        stock = patchable()
        patched, edits = mk.apply(stock, [{"block": 1, "offset": "0x5", "expect": "11", "new": "22"}])
        self.assertEqual(edits, {(1, 5): 0x22})
        self.assertEqual(mk.verify(stock, patched, edits), [])
        self.assertEqual(oe.unpack(patched)[0][1].code[5], 0x22)
        changed = {i for i, (a, b) in enumerate(zip(stock, patched)) if a != b}
        start1 = 64 + 0x400
        self.assertTrue(changed <= {start1 + 32 + oe.LANES[5]} | set(range(start1 + 60 + 32, start1 + 64 + 32)))
        self.assertIn(start1 + 32 + oe.LANES[5], changed)

    def tampered(self, change) -> list[str]:
        stock = patchable()
        patched, edits = mk.apply(stock, NO_IBIS)
        blocks, tail = oe.unpack(patched)
        return mk.verify(stock, change(blocks, tail, patched), edits)

    def test_only_the_four_checksum_bytes_after_an_edited_block_may_change(self):
        """The byte after the last block's checksum word is the tail's first: a change there is outside the edits."""
        stock = patchable()
        patched, edits = mk.apply(stock, [{"block": 1, "offset": "0x5", "expect": "11", "new": "22"}])
        after = 64 + 0x400 + 64 + 32                        # one past block 1's checksum word
        p = bytearray(patched)
        p[after] ^= 1
        self.assertEqual(mk.verify(stock, bytes(p), edits), ["tail differs", f"file bytes changed outside the edits and the checksums: ['{hex(after)}']"])

    def test_verify_catches_each_kind_of_unintended_change(self):
        def extra_code(b, t, p): b[0].code = b[0].code[:0x10] + b"\x55" + b[0].code[0x11:]; return oe.repack(b, t)
        def other_block(b, t, p): b[1].code = b"\x22" + b[1].code[1:]; return oe.repack(b, t)
        def tail(b, t, p): return oe.repack(b, b"OM\x08\x50TAIL")
        def header0(b, t, p):
            h = bytearray(b[0].header); h[16] ^= 1; b[0].header = bytes(h)
            tr = bytearray(b[0].trailer); tr[16] ^= 1; b[0].trailer = bytes(tr); return oe.repack(b, t)
        def missing_edit(b, t, p): b[0].code = b[0].code[:0x101] + b"\x01" + b[0].code[0x102:]; return oe.repack(b, t)
        def wrong_value(b, t, p): b[0].code = b[0].code[:0x101] + b"\x02" + b[0].code[0x102:]; return oe.repack(b, t)
        def longer(b, t, p): return p + b"\0"
        def one_block(b, t, p): return oe.repack(b[:1], t)
        def many(b, t, p): b[1].code = bytes(x ^ 0xFF for x in b[1].code); return oe.repack(b, t)
        def near_end(b, t, p): b[0].code = b[0].code[:0x3F0] + b"\x77" + b[0].code[0x3F1:]; return oe.repack(b, t)
        def model(b, t, p):
            for blk in b:
                h = bytearray(blk.header); h[2] ^= 1; blk.header = bytes(h)
                tr = bytearray(blk.trailer); tr[2] ^= 1; blk.trailer = bytes(tr)
            return oe.repack(b, t)
        hexes = lambda offs: sorted(map(hex, offs))
        outside = "file bytes changed outside the edits and the checksums: "
        self.assertEqual(self.tampered(extra_code), [
            f"block 0 changes {hexes([0x10, 0x101, 0x30B, 0x30C])} != intended {hexes([0x101, 0x30B, 0x30C])}",
            outside + f"['{hex(32 + 0x10 + oe.LANES[0])}']"])
        self.assertEqual(self.tampered(missing_edit), [f"block 0 changes {hexes([0x30B, 0x30C])} != intended {hexes([0x101, 0x30B, 0x30C])}"])
        self.assertEqual(self.tampered(wrong_value), [f"block 0 changes {hexes([0x101, 0x30B, 0x30C])} != intended {hexes([0x101, 0x30B, 0x30C])}"])
        self.assertEqual(self.tampered(longer), [f"size {len(patchable()) + 1} != stock {len(patchable())}", "tail differs"])
        got = self.tampered(one_block)
        self.assertEqual(got[:2], [f"size {len(patchable()) - 96} != stock {len(patchable())}", "block count differs"])
        self.assertTrue(got[2].startswith(outside) and len(got) == 3)
        got = self.tampered(other_block)
        self.assertEqual(got[0], "block 1 changes ['0x0'] != intended []")
        self.assertIn(hex(64 + 0x400 + 32 + oe.LANES[0]), got[1])
        self.assertTrue(got[1].startswith(outside))
        self.assertEqual(self.tampered(many)[1].split(": ", 1)[1].count("0x"), 8)          # at most 8 offsets listed
        self.assertEqual(self.tampered(many)[0].split(" != ")[0].count("0x"), 8)
        got = self.tampered(tail)
        self.assertEqual(got[0], "tail differs")
        self.assertIn(hex(2 * 64 + 0x400 + 32 + 4), got[1])
        self.assertEqual(self.tampered(near_end)[1], outside + f"['{hex(32 + 0x3F0 + oe.LANES[0])}']")
        self.assertEqual(self.tampered(header0)[:2], ["block 0 header differs", "block 0 trailer differs"])
        got = self.tampered(model)
        self.assertEqual(got[:2], ["block 0 header differs", "block 0 trailer differs"])
        self.assertEqual(got[-1], "model bytes differ")

    def write_spec(self, d: Path, **over) -> Path:
        stock = patchable()
        (d / "firmware").mkdir()
        (d / "firmware" / "OLY_E_085_1600_0000_0000.BIN").write_bytes(stock)
        import hashlib
        spec = {"name": "t", "stock": "OLY_E_085_1600_0000_0000.BIN", "stock_sha256": hashlib.sha256(stock).hexdigest(),
                "ops": NO_IBIS, **over}
        p = d / "t.json"; p.write_text(__import__("json").dumps(spec)); return p

    def test_ep1_card_is_staged_only_after_the_exact_candidate_passes(self):
        stock = patchable()
        filename = "OLY_E_068_1402_0000_0000.BIN"
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "firmware").mkdir()
            (root / "firmware" / filename).write_bytes(stock)
            spec = dict(stock=filename, stock_sha256=hashlib.sha256(stock).hexdigest(), ops=NO_IBIS)
            path = root / "input.json"
            for name in ("e-p1-v26", "e-p1-v27-ringprobe5b"):
                path.write_text(json.dumps(dict(spec, name=name)))
                out = root / "build" / name
                card = out / "card/DCOLYMP/E0689999.BIN"

                def check(cmd, *, check):
                    self.assertIs(check, True)
                    self.assertFalse(card.exists())
                    digest = hashlib.sha256((out / filename).read_bytes()).hexdigest()
                    self.assertEqual(cmd, ["nice", "-n", "15", "node", str(root / "emulator/check_e068.mjs"),
                                           "--build", name, "--expect", digest, "--menu-only"])

                with patch.object(mk.subprocess, "run", side_effect=check) as run, \
                        patch.object(Path, "read_bytes", autospec=True, side_effect=Path.read_bytes) as reads:
                    self.assertEqual(mk.build(path)[0], card)
                    # macOS may resolve FIRMWARE/ too; require the spelling used on Linux.
                    reads.assert_any_call(root / "firmware" / filename)
                    run.assert_called_once()
                    self.assertEqual(card.read_bytes(), (out / filename).read_bytes())
                for error in (FileNotFoundError(), mk.subprocess.CalledProcessError(1, "node")):
                    with patch.object(mk.subprocess, "run", side_effect=error) as run:
                        with self.assertRaises(SystemExit) as e:
                            mk.build(path)
                        self.assertEqual(str(e.exception), f"refusing to stage {name}: E-P1 emulator check failed; "
                                         "see emulator/ep1-nostalgia-om.md")
                        run.assert_called_once()
                        self.assertFalse(card.exists())

            with patch.object(mk.subprocess, "run") as run:
                path.write_text(json.dumps(dict(spec, name="e-p1-v25")))
                mk.build(path)
                path.write_text(json.dumps(dict(spec, name="e-p1-v27-test", stock="OLY_E_086_1600_0000_0000.BIN")))
                (root / "firmware/OLY_E_086_1600_0000_0000.BIN").write_bytes(stock)
                mk.build(path)
                run.assert_not_called()

    def test_pinned_build_skips_the_emulator_unless_asked_and_a_wrong_result_never_reaches_it(self):
        """#164: a pinned spec is refused unless its result is the camera-tested file, so users need no emulator."""
        stock = patchable()
        digest = hashlib.sha256(mk.apply(stock, NO_IBIS)[0]).hexdigest()
        for code, name in (("068", "e-p1-v27-beta1"), ("068", "e-p1-v26"), ("070", "t"), ("085", "t"), ("108", "t")):
            with self.subTest(code=code, name=name), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(mk, "ROOT", Path(tmp)):
                root = Path(tmp)
                filename = f"OLY_E_{code}_1600_0000_0000.BIN"
                (root / "firmware").mkdir()
                (root / "firmware" / filename).write_bytes(stock)
                path = root / "s.json"
                spec = dict(name=name, stock=filename, stock_sha256=hashlib.sha256(stock).hexdigest(), ops=NO_IBIS)
                card = root / f"build/{name}/card/DCOLYMP/E{code}9999.BIN"
                path.write_text(json.dumps(dict(spec, sha256=digest)))
                with patch.object(mk, "check_ep1") as ep1, patch.object(mk, "check_pen") as pen, \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(mk.build(path), (card, digest))
                    ep1.assert_not_called(); pen.assert_not_called()
                    self.assertEqual(out.getvalue().splitlines()[0], f"{name}: emulator checks skipped: the result is the "
                                     "pinned, camera-tested file (--check runs them)")
                    self.assertEqual(hashlib.sha256(card.read_bytes()).hexdigest(), digest)
                    mk.build(path, check=True)
                    gate = ep1 if code == "068" else pen
                    gate.assert_called_once()
                    (ep1 if gate is pen else pen).assert_not_called()
                    self.assertEqual(gate.call_args.args[-1], card)
                    path.write_text(json.dumps(dict(spec, sha256="0" * 64)))
                    with self.assertRaises(SystemExit):
                        mk.build(path)
                    gate.assert_called_once()
                    path.write_text(json.dumps(spec))
                    mk.build(path)
                    self.assertEqual(gate.call_count, 2)
                    self.assertNotIn("skipped", out.getvalue().splitlines()[-1])

    def test_e070_gate_under_both_paths_unpinned_or_check_runs_it_all_pinned_runs_none(self):
        """#176: the whole E070 gate (four commands with the vignette module) runs for an unpinned spec and for --check only."""
        stock = patchable()
        ops = [dict(NO_IBIS[0], note="src/vig_ep2.S"), *NO_IBIS[1:]]
        digest = hashlib.sha256(mk.apply(stock, ops)[0]).hexdigest()
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root, path = Path(tmp), Path(tmp) / "s.json"
            (root / "firmware").mkdir()
            (root / "firmware/OLY_E_070_1302_0000_0000.BIN").write_bytes(stock)
            spec = dict(name="t", stock="OLY_E_070_1302_0000_0000.BIN", stock_sha256=hashlib.sha256(stock).hexdigest(), ops=ops)
            for pin, check, commands in ((None, False, 4), (digest, False, 0), (digest, True, 4)):
                with self.subTest(pin=bool(pin), check=check), patch.object(mk.subprocess, "run") as run, \
                        contextlib.redirect_stdout(io.StringIO()):
                    path.write_text(json.dumps(dict(spec, sha256=pin) if pin else spec))
                    mk.build(path, check=check)
                    scripts = [Path(a).name for c in run.call_args_list for a in c.args[0] if str(a).endswith(".mjs")]
                    self.assertEqual(scripts, ["check_pen.mjs", "check_e070.mjs", "check_e070_live.mjs", "artvig-run.mjs"][:commands])

    def test_build_gives_the_live_check_the_version_the_gate_must_see(self):
        """#179: build asks gate_version about the spec's name, body and the patched bytes, and hands its answer to check_pen"""
        stock = patchable()
        candidate = mk.apply(stock, NO_IBIS)[0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root, path = Path(tmp), Path(tmp) / "s.json"
            (root / "firmware").mkdir()
            (root / "firmware/OLY_E_070_1302_0000_0000.BIN").write_bytes(stock)
            path.write_text(json.dumps(dict(name="e-p2-v27-x", stock="OLY_E_070_1302_0000_0000.BIN", stock_sha256=hashlib.sha256(stock).hexdigest(),
                                            ops=NO_IBIS)))
            with patch.object(mk, "check_pen") as pen, patch.object(mk, "gate_version", return_value="2.6") as gate, \
                    contextlib.redirect_stdout(io.StringIO()):
                mk.build(path)
            gate.assert_called_once_with("e-p2-v27-x", "070", candidate)
            self.assertEqual(pen.call_args.kwargs["version"], "2.6")

    def test_check_pen_asks_the_live_check_for_the_version(self):
        """#179: with a version the E070 live check gets `--version <v>` after the snapshot; without one nothing more"""
        candidate = mk.apply(patchable(), NO_IBIS)[0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "build").mkdir()
            for version, extra in (("2.7", ["--version", "2.7"]), (None, [])):
                with self.subTest(version=version), patch.object(mk.subprocess, "run") as run:
                    mk.check_pen("070", candidate, root / "card.bin", version=version)
                    live = run.call_args_list[2].args[0]
                    self.assertEqual(Path(live[4]).name, "check_e070_live.mjs")
                    self.assertEqual(live[6:], extra)

    def test_pinned_build_without_an_emulator_gate_prints_no_skip_line(self):
        stock = patchable()
        digest = hashlib.sha256(mk.apply(stock, NO_IBIS)[0]).hexdigest()
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "firmware").mkdir()
            (root / "firmware/OLY_E_068_1402_0000_0000.BIN").write_bytes(stock)
            path = root / "s.json"
            path.write_text(json.dumps(dict(name="e-p1-v25", stock="OLY_E_068_1402_0000_0000.BIN", ops=NO_IBIS,
                                            stock_sha256=hashlib.sha256(stock).hexdigest(), sha256=digest)))
            with patch.object(mk.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as out:
                mk.build(path)
            run.assert_not_called()
            self.assertNotIn("skipped", out.getvalue())

    @staticmethod
    def ep1_main(stub=bytes.fromhex("dd00000000 0000 fc8273da36af"), table=bytes((2, 1, 1, 0x40)), major=b"\x2c\x32\x00") -> bytes:
        """block 0 of an E-P1 image with only what shown_version reads"""
        code = bytearray(0x1DC660)
        code[0x1DC646:0x1DC649], code[0x205E0:0x205E0 + len(stub)] = major, stub
        code[0x1A2F00:0x1A2F00 + len(table)] = table
        return bytes(code)

    def test_shown_version_reads_both_digits(self):
        self.assertEqual(mk.shown_version(self.ep1_main()), "27")
        self.assertEqual(mk.shown_version(self.ep1_main(table=bytes((1, 1, 1, 0x40)))), "26")
        self.assertEqual(mk.shown_version(self.ep1_main(table=bytes((5, 1, 1, 0x40)), major=b"\x2c\x33\x00")), "30")
        constant = bytes.fromhex("8036 fc8273da36af")                       # 2.6 and older: the stub writes a constant, no table needed
        self.assertEqual(mk.shown_version(self.ep1_main(stub=constant, table=b"")), "26")

    def test_shown_version_reads_a_table_at_the_start_of_the_code_region(self):
        """the first weight may be the region's first byte: the pattern then starts at offset 1"""
        main = bytearray(self.ep1_main(table=b""))
        main[0x1A2DE0:0x1A2DE4] = bytes((2, 1, 1, 0x40))
        self.assertEqual(mk.shown_version(bytes(main)), "27")

    def test_gate_version_of_final_names_needs_no_bytes(self):
        """a final name from 2.7 on asks its own version, an older one none, without reading the image (#179)"""
        self.assertEqual([mk.gate_version(n, "070", b"never read") for n in ("e-p2-v26", "e-p2-v30", "e-p2-v27", "e-p1-v29")],
                         [None, "3.0", "2.7", "2.9"])
        self.assertIsNone(mk.gate_version("e-p3-v27-sdkstub", "085", b"never read"))

    def test_shown_version_refuses_what_it_cannot_read(self):
        two = bytes((2, 1, 1, 0x40, 1, 1, 1, 0x40))
        for bad in (dict(table=b""), dict(table=two), dict(stub=b"\xdd" + bytes(12)), dict(stub=bytes.fromhex("8036")),
                    dict(stub=bytes.fromhex("cd00000000 0000 fc8273da36af"))):
            with self.subTest(bad), self.assertRaisesRegex(SystemExit, "^refusing: cannot read the FIRMWARE minor digit from this image$"):
                mk.shown_version(self.ep1_main(**bad))
        for major in (b"\xf8\xb8\x24", b"\x2c\x32\x01"):
            with self.assertRaisesRegex(SystemExit, "major digit is not set"):
                mk.shown_version(self.ep1_main(major=major))

    def test_a_final_release_must_show_its_own_version(self):
        six, seven = image(self.ep1_main(table=bytes((1, 1, 1, 0x40)))), image(self.ep1_main())
        mk.check_version("e-p1-v27", "068", seven)
        for name, shown, own in (("e-p1-v27", six, "2.6 on the FIRMWARE screen, not 2.7"), ("e-p1-v28", seven, "2.7 on the FIRMWARE screen, not 2.8"),
                                 ("e-p1-v30", seven, "2.7 on the FIRMWARE screen, not 3.0")):
            with self.assertRaisesRegex(SystemExit, f"{name} would show BODY {own}"):
                mk.check_version(name, "068", shown)
        for name in ("e-p1-v26", "e-p1-v25", "e-p1-v27-beta1", "e-p1-v27-overlays16", "t"):
            mk.check_version(name, "068", b"never read")                       # older releases and test builds are exempt
        with self.assertRaisesRegex(SystemExit, "no rule reads the FIRMWARE digits of E085"):
            mk.check_version("e-p3-v27", "085", b"never read")

    @unittest.skipUnless((Path(__file__).resolve().parent.parent / "firmware/OLY_E_070_1302_0000_0000.BIN").exists(), "stock firmware not fetched")
    def test_the_e070_digits_are_read_at_its_own_sites(self):
        """#179 on the E-P2: the SDK half shows 2.6; the final name needs 2.7; a 2.7 test build is gated for 2.6; without the major-digit op
        (the #177 stubs) no version is asked and none can be read."""
        repo = Path(__file__).resolve().parent.parent
        stock = (repo / "firmware/OLY_E_070_1302_0000_0000.BIN").read_bytes()
        sdk, stub = (json.loads((repo / f"builds/{n}.json").read_text())["ops"] for n in ("e-p2-v27-sdk", "e-p2-v27-sdkstub"))
        six = mk.apply(stock, sdk)[0]
        main = oe.unpack(six)[0][0].code
        self.assertEqual(mk.shown_version(main, "070"), "26")
        mk.check_version("e-p2-v27-sdk", "070", six)
        self.assertEqual(mk.gate_version("e-p2-v27-beta1", "070", six), "2.7")
        self.assertEqual(mk.gate_version("e-p2-v27-beta10", "070", six), "2.6")
        with self.assertRaisesRegex(SystemExit, "e-p2-v27-beta1 would show BODY 2.6 on the FIRMWARE screen, not 2.7"):
            mk.check_version("e-p2-v27-beta1", "070", six)
        with self.assertRaisesRegex(SystemExit, "e-p2-v27 would show BODY 2.6 on the FIRMWARE screen, not 2.7"):
            mk.check_version("e-p2-v27", "070", six)
        at = 0x1BEFE0 + main[0x1BEFE0:0x1C0DE0].find(b"\x01\x01\x40") - 1            # the self-check's first weight: 1 -> 2 shows 2.7
        self.assertEqual(mk.shown_version(main[:at] + bytes([main[at] + 1]) + main[at + 1:], "070"), "27")
        self.assertEqual([mk.gate_version(n, "070", six) for n in ("e-p2-v27-sdk", "e-p2-v27", "e-p2-v28", "e-p2-no-ibis-v14")], ["2.6", "2.7", "2.8", None])
        bare = mk.apply(stock, stub)[0]
        self.assertIsNone(mk.gate_version("e-p2-v27-sdkstub", "070", bare))
        with self.assertRaisesRegex(SystemExit, "major digit is not set"):
            mk.shown_version(oe.unpack(bare)[0][0].code, "070")
        self.assertEqual(mk.shown_version(main[:0x2147AC] + b"\x2c\x33\x00" + main[0x2147AF:], "070"), "36")

    def test_build_and_release_check_refuse_a_release_with_the_wrong_digit(self):
        import release_check as rc
        stock = image(self.ep1_main(table=bytes((1, 1, 1, 0x40))))
        ops = [{"block": 0, "offset": "0x1a2f00", "expect": "01", "new": "02"}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)), patch.object(oe, "ROOT", Path(tmp)), \
                patch.object(mk, "check_ep1") as gate, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            (root / "firmware").mkdir()
            (root / "firmware/OLY_E_068_1402_0000_0000.BIN").write_bytes(stock)
            path = root / "s.json"
            for o, ok in ((ops, True), ([dict(ops[0], new="03")], False)):
                spec = dict(name="e-p1-v27", stock="OLY_E_068_1402_0000_0000.BIN", stock_sha256=hashlib.sha256(stock).hexdigest(), ops=o)
                spec["sha256"] = hashlib.sha256(mk.apply(stock, o)[0]).hexdigest()
                path.write_text(json.dumps(spec))
                if ok:
                    mk.build(path, check=True)
                    self.assertEqual(rc.check(path)[0], "OK")
                else:
                    with self.assertRaisesRegex(SystemExit, "would show BODY 2.8"):
                        mk.build(path, check=True)
                    self.assertRegex(rc.check(path)[0], "FAIL: refusing: e-p1-v27 would show BODY 2.8")
            gate.assert_called_once()

    def test_every_e_p1_build_from_2_6_on_goes_through_the_emulator(self):
        for name, runs in (("e-p1-v25", 0), ("e-p1-v26", 1), ("e-p1-v28-x", 1), ("e-p1-v30-x", 1)):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)), \
                    patch.object(mk, "check_ep1") as gate, contextlib.redirect_stdout(io.StringIO()):
                (Path(tmp) / "firmware").mkdir()
                (Path(tmp) / "firmware/OLY_E_068_1402_0000_0000.BIN").write_bytes(patchable())
                path = Path(tmp) / "s.json"
                path.write_text(json.dumps(dict(name=name, stock="OLY_E_068_1402_0000_0000.BIN", ops=NO_IBIS,
                                                stock_sha256=hashlib.sha256(patchable()).hexdigest())))
                mk.build(path)
                self.assertEqual(gate.call_count, runs)

    def test_main_reads_check_anywhere_and_builds_every_spec(self):
        with patch.object(mk, "build") as b:
            mk.main(["a.json", "--check", "b.json"])
            self.assertEqual(b.call_args_list, [call(Path("a.json"), True), call(Path("b.json"), True)])
            b.reset_mock()
            mk.main(["a.json"])
            b.assert_called_once_with(Path("a.json"), False)

    def test_either_film_site_requires_full_checks_even_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            for offset in (0x3D5D31, 0x1A8BE0):
                with patch.object(mk.subprocess, "run", side_effect=mk.subprocess.CalledProcessError(1, "node")) as run:
                    with self.assertRaises(SystemExit):
                        mk.check_ep1("e-p1-v27", "pin", {(0, offset): 1}, Path(tmp) / "card.bin")
                    run.assert_called_once_with(["nice", "-n", "15", "node", str(Path(tmp) / "emulator/check_e068.mjs"),
                                                 "--build", "e-p1-v27", "--expect", "pin"], check=True)

    def test_pen_checks_candidate_before_staging_by_body_even_if_renamed(self):
        stock = patchable()
        candidate, _ = mk.apply(stock, NO_IBIS)
        for code in ("070", "085", "108"):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
                root = Path(tmp)
                path = self.write_spec(root)
                spec = json.loads(path.read_text())
                filename = spec["stock"].replace("085", code)
                (root / "firmware" / filename).write_bytes(stock)
                path.write_text(json.dumps(dict(spec, stock=filename)))
                card = root / f"build/t/card/DCOLYMP/E{code}9999.BIN"
                calls = []

                def check(cmd, *, check, input=None):
                    self.assertIs(check, True)
                    self.assertFalse(card.exists())
                    if not calls:
                        self.assertEqual(cmd, ["nice", "-n", "15", root / "build/node/bin/node",
                                               root / "emulator/check_pen.mjs", code])
                        self.assertEqual(input, oe.unpack(candidate)[0][0].code)
                    else:
                        body = BODY_CHECKS(root)[code][len(calls) - 1]
                        self.assertEqual(cmd[:-1], ["nice", "-n", "15", *body])
                        if len(calls) >= 2:
                            self.assertEqual(cmd[-1], calls[1][-1])      # every body check reads the same snapshot
                        snapshot = Path(cmd[-1])
                        self.assertEqual(snapshot.parent, root / "build")
                        self.assertEqual(snapshot.suffix, ".BIN")
                        self.assertEqual(snapshot.read_bytes(), candidate)
                    calls.append(cmd)

                with patch.object(mk.subprocess, "run", side_effect=check):
                    mk.build(path)
                self.assertEqual(len(calls), 1 + len(BODY_CHECKS(root).get(code, [])))
                self.assertEqual(card.read_bytes(), candidate)
                if code in ("070", "085"):
                    self.assertFalse(Path(calls[1][-1]).exists())
                for i in range(len(calls)):
                    card.write_bytes(b"stale")
                    error = mk.subprocess.CalledProcessError(1, "failed")
                    with patch.object(mk.subprocess, "run", side_effect=[None] * i + [error]) as run:
                        with self.assertRaises(SystemExit) as e:
                            mk.build(path)
                        self.assertEqual(str(e.exception), f"refusing to stage E{code}: emulator check failed: {error}")
                        self.assertEqual(run.call_count, i + 1)
                        self.assertFalse(card.exists())

    def test_e070_vignette_spec_also_runs_the_artvig_check_on_the_spec(self):
        """#176: an E070 spec with the #131 vignette module runs emulator/ep2/artvig-run.mjs on the spec after the body checks;
        a spec without it, and another body with it, do not; its failure refuses staging."""
        with tempfile.TemporaryDirectory() as tmp, patch.object(mk, "ROOT", Path(tmp)):
            root, spec_path = Path(tmp), Path(tmp) / "s.json"
            (root / "build").mkdir()
            vig, candidate = {"ops": [{"block": 0, "note": "x src/vig_ep2.S y"}]}, mk.apply(patchable(), NO_IBIS)[0]
            for code, spec, extra in (("070", vig, True), ("070", {"ops": [{"block": 0, "note": "other"}]}, False), ("085", vig, False)):
                with self.subTest(code=code, extra=extra), patch.object(mk.subprocess, "run") as run:
                    mk.check_pen(code, candidate, root / "card.bin", spec_path, spec)
                    last = run.call_args_list[-1].args[0]
                    want = ["nice", "-n", "15", root / "build/node/bin/node", root / "emulator/ep2/artvig-run.mjs", spec_path]
                    self.assertEqual(last == want, extra)
                    self.assertEqual(run.call_count, 1 + len(BODY_CHECKS(root).get(code, [])) + extra)
                    self.assertEqual(run.call_args_list[-1].kwargs, {"check": True})
            with patch.object(mk.subprocess, "run") as run:                  # a spec path without the spec: no vignette check
                mk.check_pen("070", candidate, root / "card.bin", spec_path)
                self.assertEqual(run.call_count, 1 + len(BODY_CHECKS(root)["070"]))
            error = mk.subprocess.CalledProcessError(1, "artvig")
            with patch.object(mk.subprocess, "run", side_effect=[None, None, None, error]):
                with self.assertRaises(SystemExit):
                    mk.check_pen("070", candidate, root / "card.bin", spec_path, vig)

    @patch.object(mk, "check_pen")
    def test_build_writes_only_its_own_folder_and_honours_the_pin(self, gate):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); root = mk.ROOT; mk.ROOT = d
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    card, digest = mk.build(self.write_spec(d))
                self.assertEqual(card, d / "build/t/card/DCOLYMP/E0859999.BIN")
                self.assertEqual(sorted(str(p.relative_to(d)) for p in (d / "build").rglob("*") if p.is_file()),
                                 ["build/t/OLY_E_085_1600_0000_0000.BIN", "build/t/card/DCOLYMP/E0859999.BIN"])
                self.assertEqual(hashlib.sha256(card.read_bytes()).hexdigest(), digest)
                n = sum(a != b for a, b in zip(patchable(), card.read_bytes()))
                self.assertEqual(out.getvalue().splitlines(), [f"t: 3 bytes in 1 block(s), {n} file bytes changed, model 0850",
                                                               f"  {card}", f"  sha256 {digest} (not pinned: untested)"])
                (d / "t.json").unlink(); import shutil; shutil.rmtree(d / "firmware")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    mk.build(self.write_spec(d, sha256=digest))
                self.assertEqual(out.getvalue().splitlines()[-1], f"  sha256 {digest} (pinned)")
                (d / "t.json").unlink(); shutil.rmtree(d / "firmware")
                with self.assertRaises(SystemExit) as c:
                    mk.build(self.write_spec(d, sha256="0" * 64))
                self.assertEqual(str(c.exception), f"refusing: result {digest} is not the pinned {'0' * 64} (a tested build must not change)")
                (d / "t.json").unlink(); shutil.rmtree(d / "firmware")
                with self.assertRaises(SystemExit) as c:
                    mk.build(self.write_spec(d, stock_sha256="0" * 64))
                self.assertEqual(str(c.exception), "refusing: firmware/OLY_E_085_1600_0000_0000.BIN is not the stock file the spec names")
                (d / "t.json").unlink(); shutil.rmtree(d / "firmware")
                bad = [{"block": 0, "offset": "0x101", "expect": "01", "new": "00"}]
                orig = mk.verify
                mk.verify = lambda *a: ["x", "y"]
                try:
                    with self.assertRaises(SystemExit) as c:
                        mk.build(self.write_spec(d, ops=bad))
                    self.assertEqual(str(c.exception), "refusing:\n  x\n  y")
                finally:
                    mk.verify = orig
            finally:
                mk.ROOT = root


class PortFilm(unittest.TestCase):
    def test_curve_map_pairs_and_tolerance(self):
        self.assertEqual(pf.curve_map([(0, 5, 9), (5, 9)], [(1, 6, 10), (7, 10)]), {0: 1, 5: 6, 9: 10})
        with self.assertRaisesRegex(SystemExit, "default 5 maps to 6 and 8: not one curve"):
            pf.curve_map([(0, 5), (5,)], [(1, 6), (8,)])

    def test_apply_map_exact_between_and_ends(self):
        m = {10: 100, 20: 200, 30: 260}
        self.assertEqual(pf.apply_map(m, (10, 20, 30)), [100, 200, 260])
        self.assertEqual(pf.apply_map(m, (15, 26, 21)), [150, 236, 206])
        self.assertEqual(pf.apply_map(m, (0, 9, 31, 99)), [100, 100, 260, 260])

    def test_names_renames_whole_texts_alone_or_after_the_icon_code(self):
        u = lambda s: s.encode("utf-16-le")
        z = b"\0\0"
        lang = (z + u("Cross Process") + z + u("Diorama") + z + u("@A047@Cross Process") + z + u("@A040@Dramatic Tone") + z
                + u("Cross Processing") + z + u("@A048@Cross Process") + z + u("Big Cross Process") + z)
        t = b"\0" + lang * 10                                   # odd start: the real texts sit at even offsets only
        with self.assertRaisesRegex(SystemExit, "refusing: 0 whole 'Cross Process' texts in block 1, not 20"):
            pf.names(t)
        t = lang * 10
        ops = pf.names(t)
        self.assertEqual(len(ops), 20)
        new = u("Portra 400") + bytes(6)
        for k, o in enumerate(ops):
            off = int(o["offset"], 16)
            self.assertEqual((o["block"], o["new"]), (1, new.hex()))
            self.assertEqual(o["expect_sha256"], hashlib.sha256(u("Cross Process")).hexdigest())
            self.assertEqual(off % len(lang), (2 if k % 2 == 0 else 2 + 26 + 2 + 14 + 2 + 12))
            self.assertEqual(o["note"], "menu text 'Cross Process' -> 'Portra 400', in place" if k % 2 == 0 else
                             "menu text '@A047@Cross Process' -> '@A047@Portra 400', in place")
        with self.assertRaisesRegex(SystemExit, "refusing: 22 whole"):
            pf.names(t + lang)

    @staticmethod
    def npz(path, g_descr="<f8", gain=157):
        def npy(descr, shape, body):
            h = f"{{'descr': '{descr}', 'fortran_order': False, 'shape': {shape}, }}".encode()
            h += b" " * (63 - len(h) % 64) + b"\n"
            return b"\x93NUMPY\x01\x00" + len(h).to_bytes(2, "little") + h + body
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("G.npy", npy(g_descr, "(3, 1024)", struct.pack("<3072d", *[i + ch * 3 for ch in range(3) for i in range(1024)])))
            z.writestr("gain.npy", npy("<i8", "()", struct.pack("<q", gain)))

    def test_fit_averages_the_three_curves_and_reads_the_gain(self):
        with tempfile.TemporaryDirectory() as t:
            self.npz(Path(t) / "f.npz")
            curve, gain = pf.fit(Path(t) / "f.npz")
            self.assertEqual((len(curve), curve[0], curve[1023], gain), (1024, 3.0, 1026.0, 157))
            self.npz(Path(t) / "g.npz", g_descr="<f4")
            with self.assertRaisesRegex(SystemExit, r"^refusing: g.npz G.npy is not <f8 \(3, 1024\)$"):
                pf.fit(Path(t) / "g.npz")

    def slot_body(self):
        """A block 0 with a default record, the Light Tone slot's record, tables and six-axis entries; a block 1."""
        b = bytearray(0xA60000)
        put = lambda a, fmt, *v: struct.pack_into(fmt, b, a - pf.E085, *v)
        slot = pf.SLOTS[0]
        for k in range(8):
            put(pf.DEFAULT[pf.E085] + 4 * k, "<I", 0x6E900000 + 0x200 * k)
            put(0x6E900000 + 0x200 * k, "<256H", *[min(1023, 4 * i + k) for i in range(256)])
            put(slot["record"] + 4 * k, "<I", 0x6E910000 + 0x200 * k)
        for code, s in zip(slot["codes"], slot["six"]):
            put(s, "<II", code - 8, slot["six_stock"])
        u = lambda s: s.encode("utf-16-le")
        t = b"\0\0" + u("Light Tone") + b"\0\0" + u("@A043@Light Tone") + b"\0\0"
        return b, t, slot

    def test_slot_ops_tables_look_saturation_six_axis_and_names(self):
        b, t, slot = self.slot_body()
        curve = [i / 2 for i in range(1024)]
        ops = pf.slot_ops(bytes(b), t, slot, curve, 0, b"\x11" * 512)
        self.assertEqual(len(ops), 14)
        for k in range(8):
            self.assertEqual((ops[k]["block"], ops[k]["offset"]), (0, f"{0x6E910000 + 0x200 * k - pf.E085:#X}".replace("0X", "0x")))
            self.assertEqual(struct.unpack("<256H", bytes.fromhex(ops[k]["new"])), tuple(round(min(1023, 4 * i + k) / 2) for i in range(256)))
            self.assertEqual(ops[k]["note"], f"Light Tone tone column {k}: Tri-X(default {0x6E900000 + 0x200 * k:#x})")
        self.assertEqual((ops[8]["offset"], ops[8]["new"]), (f"{slot['look'] - pf.E085:#X}".replace("0X", "0x"), "11" * 512))
        self.assertEqual((ops[9]["offset"], ops[9]["new"], ops[9]["note"]),
                         (f"{slot['sat'] - pf.E085:#X}".replace("0X", "0x"), "00000000", "Light Tone saturation pair: Tri-X's gain 0"))
        for o, code, s in zip(ops[10:12], slot["codes"], slot["six"]):
            self.assertEqual((o["offset"], o["expect"], o["new"]), (f"{s + 4 - pf.E085:#X}".replace("0X", "0x"),
                             struct.pack("<I", slot["six_stock"]).hex(), struct.pack("<I", pf.SIX_DEFAULT).hex()))
            self.assertEqual(o["note"], f"six-axis entry of code {code} (key {code - 8}): {slot['six_stock']:#x} -> 0x6e764c4b, Natural's neutral default")
        self.assertEqual([o["note"] for o in ops[12:]], ["menu text 'Light Tone' -> 'Tri-X', in place",
                                                         "menu text '@A043@Light Tone' -> '@A043@Tri-X', in place"])
        high = struct.unpack("<256H", bytes.fromhex(pf.slot_ops(bytes(b), t, slot, [i * 2 for i in range(1024)], 0, b"")[0]["new"]))
        low = struct.unpack("<256H", bytes.fromhex(pf.slot_ops(bytes(b), t, slot, [i - 100 for i in range(1024)], 0, b"")[0]["new"]))
        self.assertEqual((high[255], high[100], low[0], low[30]), (1023, 800, 0, 20))       # clamped to 0..1023

    def test_slot_ops_refuses_a_falling_curve_and_a_wrong_six_axis_entry(self):
        b, t, slot = self.slot_body()
        with self.assertRaisesRegex(SystemExit, r"^refusing: Tri-X column 0 does not rise$"):
            pf.slot_ops(bytes(b), t, slot, [1023 - i for i in range(1024)], 0, b"")
        dip = [float(i) for i in range(1024)]
        dip[8] = 3.0                                          # column 0 reads 0, 4, 8, ...: one step down, then up again
        with self.assertRaisesRegex(SystemExit, r"^refusing: Tri-X column 0 does not rise$"):
            pf.slot_ops(bytes(b), t, slot, dip, 0, b"")
        struct.pack_into("<I", b, slot["six"][1] + 4 - pf.E085, 0x6E764AC2)
        with self.assertRaisesRegex(SystemExit, r"^refusing: six-axis slot 0x6e967c34 is not code 81's entry 0x6e764ad1$"):
            pf.slot_ops(bytes(b), t, slot, [i / 2 for i in range(1024)], 0, b"")
        b2, t2, _ = self.slot_body()
        with self.assertRaisesRegex(SystemExit, r"^refusing: 1 whole 'Light Tone' texts in block 1, not 2$"):
            pf.slot_ops(bytes(b2), t2[:-34], slot, [i / 2 for i in range(1024)], 0, b"")

    def test_v110_label_object_and_refusal(self):
        label = {"block": 0, "offset": pf.LABEL[0], "expect": "x", "new": "250058002e0039000000", "note": "L\"%X.9\" writes '1.9', same length as '1.6'. x"}
        other = {"block": 0, "offset": "0x1", "expect": "01", "new": "00", "note": "shows '1.9' on the FIRMWARE screen"}
        v19 = {"name": "e-p3-no-ibis-portra-v19", "description": "d", "ops": [label, other]}
        saved = pf.SLOTS
        pf.SLOTS = ()
        try:
            s = pf.v110(v19, b"", b"", {}, b"")
            with self.assertRaisesRegex(SystemExit, r'^refusing: v19 does not have one marker op writing L"%X\.9"$'):
                pf.v110({**v19, "ops": [label, label]}, b"", b"", {}, b"")
        finally:
            pf.SLOTS = saved
        self.assertEqual(s["name"], "e-p3-no-ibis-films-v110")
        self.assertEqual(s["ops"], [{**label, "expect": "2449643a206e746f732e6370", "new": "250058002e00310030000000",
                                     "note": "L\"%X.10\" writes '1.10', which the object-size op makes room for. x"},
                                    {**other, "note": "shows '1.10' on the FIRMWARE screen"}, pf.OBJECT])
        self.assertIsNot(s["ops"][2], pf.OBJECT)
        self.assertEqual(v19["ops"][0]["new"], "250058002e0039000000")
        self.assertIn("Light Tone -> Tri-X", s["description"])

    def test_v19_adds_the_menu_op_and_marker_9(self):
        label = {"block": 0, "offset": pf.LABEL[0], "expect": "x", "new": pf.LABEL[2], "note": "L\"%X.8\" writes '1.8'"}
        other = {"block": 0, "offset": "0x1", "expect": "01", "new": "00", "note": "n"}
        v18 = {"name": "e-p3-no-ibis-portra-v18", "description": 'Disable IBIS and a BODY 1.8 marker (L\"%X.8\") x. Film part data only.',
               "ops": [other, label]}
        s = pf.v19(v18)
        self.assertEqual(s["name"], "e-p3-no-ibis-portra-v19")
        self.assertEqual(s["ops"], [other, {**label, "new": "250058002e0039000000", "note": "L\"%X.9\" writes '1.9'"}, pf.MENU])
        self.assertEqual(s["description"], "e-p3-no-ibis-portra-v18 with the Image Stabilizer row of Shooting Menu 2 grayed "
                         "(one byte of menu data, as EPM2Mod's no-ibis-menu) and a BODY 1.9 marker. "
                         'Disable IBIS and a BODY marker (L\"%X.9\") x.')
        self.assertEqual(v18["ops"][1]["new"], pf.LABEL[2])                 # v18 itself is left as it was
        self.assertIsNot(s["ops"][2], pf.MENU)
        for bad in ([other], [other, label, label], [other, {**label, "new": pf.LABEL[1]}]):
            with self.assertRaisesRegex(SystemExit, r'^refusing: v18 does not have one marker op writing L"%X\.8"$'):
                pf.v19({**v18, "ops": bad})

    def test_op_quotes_up_to_16_bytes_and_hashes_longer(self):
        b = bytes(range(64))
        at16 = pf.op(b, pf.E085 + 8, b"\xaa" * 16, "n")
        self.assertEqual(at16, {"block": 0, "offset": "0x8", "expect": b[8:24].hex(), "new": "aa" * 16, "note": "n"})
        at17 = pf.op(b, pf.E085 + 0x1A, b"\xaa" * 17, "n")
        self.assertEqual(at17, {"block": 0, "offset": "0x1A", "expect_sha256": hashlib.sha256(b[0x1A:0x2B]).hexdigest(),
                                "new": "aa" * 17, "note": "n"})

    REPO = next((d for d in Path(__file__).resolve().parents if (d / "builds").is_dir()), oe.ROOT)   # also from mutants/
    FW = REPO / "firmware"

    def run_main(self, root):
        """pf.main() with ROOT = root (stock firmware linked in) and the repository's v17 spec as the base."""
        saved = pf.ROOT, pf.SPEC, pf.BASE, pf.FITS
        pf.ROOT, pf.SPEC = root, self.REPO / "third_party/EPM2Mod/data/specs/film-portra-xp.json"
        pf.FITS = self.REPO / "third_party/EPM2Mod/data/films/fits"
        pf.BASE = root / "builds/e-p3-no-ibis-v17.json"
        if not pf.BASE.exists():
            pf.BASE.write_text((self.REPO / "builds/e-p3-no-ibis-v17.json").read_text())
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                pf.main()
        finally:
            src = {int(o["offset"], 16): o["new"] for o in json.loads(pf.SPEC.read_text())["ops"]}
            pf.ROOT, pf.SPEC, pf.BASE, pf.FITS = saved
        return out, src

    @unittest.skipUnless((FW / "OLY_E_085_1600_0000_0000.BIN").exists(), "stock firmware not fetched")
    @unittest.skipUnless((REPO / "third_party/EPM2Mod/data/specs/film-portra-xp.json").exists(),
                         "EPM2Mod submodule not checked out (git submodule update --init)")
    def test_refuses_a_base_without_one_1_7_marker_op(self):
        v17 = json.loads((self.REPO / "builds/e-p3-no-ibis-v17.json").read_text())
        for case, ops in {"other text": v17["ops"][:2] + [{**v17["ops"][2], "new": "250058002e0038000000"}] + v17["ops"][3:],
                          "missing": v17["ops"][:2] + v17["ops"][3:],
                          "twice": v17["ops"] + [v17["ops"][2]]}.items():
            with self.subTest(case), tempfile.TemporaryDirectory() as t:
                root = Path(t)
                (root / "firmware").symlink_to(self.FW)
                (root / "builds").mkdir()
                (root / "builds/e-p3-no-ibis-v17.json").write_text(json.dumps({**v17, "ops": ops}))
                with self.assertRaisesRegex(SystemExit, r'refusing: e-p3-no-ibis-v17.json does not have one marker op writing L"%X.7"'):
                    self.run_main(root)
                self.assertFalse((root / "builds/e-p3-no-ibis-portra-v18.json").exists())

    @unittest.skipUnless((FW / "OLY_E_085_1600_0000_0000.BIN").exists(), "stock firmware not fetched")
    @unittest.skipUnless((REPO / "third_party/EPM2Mod/data/specs/film-portra-xp.json").exists(),
                         "EPM2Mod submodule not checked out (git submodule update --init)")
    def test_spec_reproduces_and_matches_epm2mod_where_tables_agree(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "firmware").symlink_to(self.FW)
            (root / "builds").mkdir()
            out, src = self.run_main(root)
            text = (root / "builds/e-p3-no-ibis-portra-v18.json").read_text()
            text19 = (root / "builds/e-p3-no-ibis-portra-v19.json").read_text()
            text110 = (root / "builds/e-p3-no-ibis-films-v110.json").read_text()
        self.assertEqual(text110, (self.REPO / "builds/e-p3-no-ibis-films-v110.json").read_text())   # byte for byte
        self.assertEqual(len(json.loads(text110)["ops"]), 80)
        self.assertEqual(text, (self.REPO / "builds/e-p3-no-ibis-portra-v18.json").read_text())   # byte for byte
        self.assertEqual(text19, (self.REPO / "builds/e-p3-no-ibis-portra-v19.json").read_text())   # byte for byte
        self.assertTrue(out.getvalue().endswith("builds/e-p3-no-ibis-portra-v18.json: 50 ops\n"
                                                + str(root / "builds/e-p3-no-ibis-portra-v19.json") + ": 51 ops\n"
                                                + str(root / "builds/e-p3-no-ibis-films-v110.json") + ": 80 ops\n"))
        stock_a = oe.unpack((self.FW / "OLY_E_085_1600_0000_0000.BIN").read_bytes())[0][0].code
        self.assertEqual((stock_a[0x88729D], stock_a[0x88729E], stock_a[0x88729F]), (2, 79, 2))   # [2, 79], then the next list
        spec = json.loads(text)
        self.assertEqual(spec["name"], "e-p3-no-ibis-portra-v18")
        v17 = json.loads((self.REPO / "builds/e-p3-no-ibis-v17.json").read_text())["ops"]
        base, ops, menu = spec["ops"][:4], spec["ops"][4:30], spec["ops"][30:]
        self.assertEqual(len(menu), 20)
        self.assertEqual({(o["block"], o["new"]) for o in menu}, {(1, ("Portra 400".encode("utf-16-le") + bytes(6)).hex())})
        self.assertEqual(base[:2], v17[:2])                                  # Disable IBIS: v17's ops as they are
        self.assertEqual([{**o, "note": ""} for o in base[3:]], [{**o, "note": ""} for o in v17[3:]])
        self.assertEqual({**base[2], "new": "", "note": ""}, {**v17[2], "new": "", "note": ""})
        self.assertEqual(bytes.fromhex(base[2]["new"]).decode("utf-16-le"), "%X.8\0")
        self.assertEqual(base[2]["note"], v17[2]["note"].replace("%X.7", "%X.8"))
        self.assertEqual(base[3]["note"], v17[3]["note"].replace("%X.7", "%X.8").replace("'1.7'", "'1.8'"))
        self.assertIn("'1.8'", base[3]["note"])
        self.assertEqual(len(ops), 26)
        # columns 0 and 2 of every channel: the E-P3 default table is the E-PM2's, so the bytes are EPM2Mod's
        for k, ra in zip((0, 8, 16), pf.CROSS[pf.E101]):
            a = oe.unpack((self.FW / "OLY_E_101_1600_0000_0000.BIN").read_bytes())[0][0].code
            ta = struct.unpack_from("<8I", a, ra - pf.E101)
            for col in (0, 2):
                self.assertEqual(ops[k + col]["new"], src[ta[col] - pf.E101])
        self.assertEqual(ops[24]["new"], src[0x7E75F2F0 - pf.E101])
        stock_b = oe.unpack((self.FW / "OLY_E_085_1600_0000_0000.BIN").read_bytes())[0][0].code
        for o in ops[:25]:                                   # 512-byte runs: checked by hash, not quoted
            off = int(o["offset"], 16)
            self.assertNotIn("expect", o)
            self.assertEqual(o["expect_sha256"], hashlib.sha256(stock_b[off:off + 512]).hexdigest())
        self.assertNotIn("expect_sha256", ops[25])
        self.assertEqual((ops[24]["offset"], ops[25]["offset"], ops[25]["expect"], ops[25]["new"]),
                         ("0x348444", "0x34F928", "19011901", "f500f500"))


V_BASE = 0x6F000000


def v_body(sync=True, setter_calls=1, bad_branch=None, short_call=0, back=False, base=V_BASE) -> bytes:
    """A TruePic V main block: setter, 8 getter calls (two of them the updater's type tests, each branching to the
    load of its message), the messages, and the sync-request entry."""
    code = bytearray(0x800)
    s = 0x100
    code[s:s + len(SETTER)] = SETTER
    for k in range(setter_calls):
        code[0x180 + 8 * k:0x185 + 8 * k] = call16(0x180 + 8 * k, s)
    for k, msg in enumerate((b"[firmup]NON_STAB\n\0", b"[firmup]...BURE_FUZAI\n\0")):
        at, text = 0x200 + 0x40 * k, 0x600 + 0x20 * k
        call = call16(at, s + 11) if k == short_call - 1 else call32(at, s + 11)
        load = at - 0x10 if back and k == 1 else at + len(call) + 3 + 10       # back: a branch to lower addresses
        rel = load - (at + len(call) + 3) + (1 if bad_branch == k else 0)
        code[at:at + len(call) + 5] = call + b"\x1c\xa0\x01\xc9" + struct.pack("<b", rel)
        code[load:load + 6] = b"\xfc\xcc" + struct.pack("<I", base + text)
        code[text:text + len(msg)] = msg
    for k in range(6):
        code[0x300 + 0x10 * k:0x305 + 0x10 * k] = call16(0x300 + 0x10 * k, s + 11)
    if sync:
        code[0x700:0x714] = bytes.fromhex("f062a002c800a007c800a00ac800a014c800ca00")
    return bytes(code)


class NoIbisV(unittest.TestCase):
    def test_calls_to_both_forms_and_the_end(self):
        code = bytearray(32)
        code[2:7] = call16(2, 20)
        code[10:17] = call32(10, 20)
        code[27:32] = call32(27, 20)[:5]
        self.assertEqual(cv.calls_to(bytes(code), 20), [2, 10, 27])
        self.assertEqual(cv.calls_to(bytes(code[:31]), 20), [2, 10])

    def test_synthetic_body_passes_and_each_fact_can_fail(self):
        self.assertEqual(cv.check(v_body(), V_BASE), [])
        self.assertEqual(cv.check(v_body(short_call=1), V_BASE), [])
        self.assertEqual(cv.check(v_body(short_call=2), V_BASE), [])
        self.assertEqual(cv.check(v_body(back=True), V_BASE), [])
        self.assertEqual(cv.check(v_body(sync=False), V_BASE),
                         ["BC sync-request entry accepting only 2, 7, 10, 20 not found exactly once"])
        self.assertEqual(cv.check(v_body(bad_branch=0), V_BASE), ["type != 1 does not branch to the NON_STAB message"])
        self.assertEqual(cv.check(v_body(bad_branch=1), V_BASE), ["type != 1 does not branch to the BURE_FUZAI message"])
        self.assertEqual(cv.check(v_body(), V_BASE + 4), ["type != 1 does not branch to the NON_STAB message",
                                                           "type != 1 does not branch to the BURE_FUZAI message"])
        self.assertEqual(cv.check(v_body(setter_calls=2), V_BASE),
                         ["edit 1 (stabiliser-type setter) found 0 times, not once"])
        two = v_body()[:0x700] + bytes.fromhex("f062a002c800a007c800a00ac800a014c800ca00") * 2 + bytes(0xd8)
        self.assertEqual(cv.check(two, V_BASE), ["BC sync-request entry accepting only 2, 7, 10, 20 not found exactly once"])
        no_msg = v_body().replace(b"[firmup]NON_STAB", b"[firmup]NON_STAX")
        self.assertEqual(cv.check(no_msg, V_BASE), ["type != 1 does not branch to the NON_STAB message"])

    FW = PortFilm.REPO / "firmware"

    @unittest.skipUnless((FW / "OLY_E_070_1302_0000_0000.BIN").exists(), "stock firmware not fetched")
    def test_real_bodies(self):
        saved, cv.ROOT = cv.ROOT, PortFilm.REPO
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cv.main(), 0)
        finally:
            cv.ROOT = saved
        self.assertEqual(out.getvalue(), "OLY_E_070_1302_0000_0000.BIN: edit 1 at 0x3bd59: PASS\n"
                                         "OLY_E_068_1402_0000_0000.BIN: edit 1 at 0x2b8fe: PASS\n")
        e_p3 = oe.unpack((self.FW / "OLY_E_085_1600_0000_0000.BIN").read_bytes())[0][0].code
        self.assertEqual(cv.check(e_p3, 0x6E601420), ["BC sync-request entry accepting only 2, 7, 10, 20 not found exactly once"])

    def test_main_reports_a_failure_in_either_body(self):
        names = list(cv.BASES)
        for broken in names:
            with tempfile.TemporaryDirectory() as t:
                root = Path(t)
                (root / "firmware").mkdir()
                for name, base in cv.BASES.items():
                    (root / "firmware" / name).write_bytes(two_blocks(v_body(sync=name != broken, base=base + 4 * (name == broken))))
                saved, cv.ROOT = cv.ROOT, root
                try:
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(cv.main(), 1)
                finally:
                    cv.ROOT = saved
            lines = {n: (f"{n}: edit 1 at 0x101: PASS\n" if n != broken else
                         f"{n}: FAIL\n  type != 1 does not branch to the NON_STAB message\n"
                         f"  type != 1 does not branch to the BURE_FUZAI message\n"
                         f"  BC sync-request entry accepting only 2, 7, 10, 20 not found exactly once\n")
                     for n in names}
            self.assertEqual(out.getvalue(), "".join(lines[n] for n in names))


class FilmMod(unittest.TestCase):
    def test_vignette_scales_clamps_and_never_rises(self):
        stock = struct.pack("<64H", 1024, 0, 1000, 500, *([10] * 60))
        got = struct.unpack("<64H", fm.vignette(stock, 0.5, 600, 1024))
        self.assertEqual(got[:5], (1024, 600, 600, 600, 600))     # 512 -> 600 (clamp), 1012 kept below 600 (no rise)
        got = struct.unpack("<64H", fm.vignette(struct.pack("<64H", *([1000] * 64)), 0.5, 0, 1024))
        self.assertEqual(set(got), {1012})
        got = struct.unpack("<64H", fm.vignette(struct.pack("<64H", 2000, 1001, *([0] * 62)), 0.5, 0, 1024))
        self.assertEqual(got[:3], (1024, 1012, 512))              # clamped to hi; round(1012.5) = 1012
        got = struct.unpack("<64H", fm.vignette(struct.pack("<64H", 100, 200, *([0] * 62)), 1.0, 0, 1024))
        self.assertEqual(got[:3], (100, 100, 0))                  # step 1 may not rise above step 0

    def test_op_forms(self):
        codes = [bytes(range(256)) * 2]
        base = {"block": 0, "offset": "0x10", "length": 2, "expect_sha256": "e", "id": "x", "note": "n"}
        self.assertEqual(fm.op({**base, "new_hex": "aabb"}, codes),
                         {"block": 0, "offset": "0x10", "expect_sha256": "e", "new": "aabb", "note": "ep1-film-mod x: n"})
        self.assertEqual(fm.op({**base, "copy_from_block0_offset": "0x40"}, codes)["parts"], [{"copy": "0x40", "length": 2}])
        v = fm.op({**base, "offset": "0x0", "length": 128,
                   "scale_vignette_from_stock": {"depth_scale": 1.0, "min_gain": 0, "max_gain": 1024}}, codes)
        self.assertEqual(v["new"], fm.vignette(codes[0][:128], 1.0, 0, 1024).hex())
        with self.assertRaisesRegex(SystemExit, "^refusing: x is not 2 bytes$"):
            fm.op({**base, "new_hex": "aa"}, codes)

    FW = PortFilm.REPO / "firmware" / "OLY_E_068_1402_0000_0000.BIN"

    def run_main(self, patches, result=None, base_sha=None):
        stock = self.FW.read_bytes()
        codes = [b.code for b in oe.unpack(stock)[0]]
        film = {"base_sha256": base_sha or hashlib.sha256(stock).hexdigest(), "patches": patches,
                "result_sha256": result or hashlib.sha256(mk.apply(stock, [fm.op(p, codes) for p in patches])[0]).hexdigest()}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / "builds").mkdir(); (root / "firmware").mkdir()
            (root / "firmware" / self.FW.name).symlink_to(self.FW)
            (root / "builds" / f"{fm.BASE}.json").write_text((PortFilm.REPO / "builds" / f"{fm.BASE}.json").read_text())
            (root / "film.json").write_text(json.dumps(film))
            saved, fm.ROOT = fm.ROOT, root
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    fm.main(str(root / "film.json"))
                text = (root / "builds" / f"{fm.OUT}.json").read_text()
                self.assertTrue(text.startswith('{\n "name": ') and text.endswith("}\n"))   # indent=1, as every spec
                return json.loads(text), out.getvalue()
            finally:
                fm.ROOT = saved

    def patch(self, pid, off, new, block=0):
        code = oe.unpack(self.FW.read_bytes())[0][block].code
        return {"id": pid, "block": block, "offset": hex(off), "length": len(new) // 2, "note": "n", "new_hex": new,
                "expect_sha256": hashlib.sha256(code[off:off + len(new) // 2]).hexdigest()}

    @unittest.skipUnless(FW.exists(), "stock firmware not fetched")
    def test_main_combines_and_refuses(self):
        base = json.loads((PortFilm.REPO / "builds" / f"{fm.BASE}.json").read_text())
        look, label = self.patch("look", 0x171930, "aa" * 12), self.patch("label", 0x21c0f2, "bb" * 4, block=1)
        skipped = [self.patch("disable_ibis_startup", 0x2b8fe, "00"), self.patch("firmware_version_marker_1_9", 0x1dc652, "2c3900")]
        code = oe.unpack(self.FW.read_bytes())[0][0].code
        vig = {"id": "vig", "block": 0, "offset": "0x166740", "length": 128, "note": "n",
               "expect_sha256": hashlib.sha256(code[0x166740:0x1667C0]).hexdigest(),
               "scale_vignette_from_stock": {"depth_scale": 0.34, "min_gain": 676, "max_gain": 1024}}
        spec, out = self.run_main([skipped[0], look, skipped[1], label, vig])
        self.assertEqual(out, f"{fm.OUT}: {len(base['ops']) + 3} ops (3 from ep1-film-mod)\n")
        self.assertEqual([o["offset"] for o in spec["ops"][len(base["ops"]):]], ["0x171930", "0x21c0f2", "0x166740"])
        self.assertEqual(spec["ops"][-1]["new"], fm.vignette(code[0x166740:0x1667C0], 0.34, 676, 1024).hex())
        self.assertEqual((spec["name"], spec["stock"], spec["stock_sha256"]), (fm.OUT, base["stock"], base["stock_sha256"]))
        self.assertIn("MrJoshMurray/ep1-film-mod BODY 1.9 in the ART slots: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, "
                      "TRI-X 400, CINE 800. FIRMWARE shows BODY 2.1. Separate from both.", spec["description"])
        digit = [o for o in spec["ops"] if o["offset"] == fm.DIGIT]
        self.assertEqual(len(digit), 1)
        self.assertEqual(digit[0]["note"], "start-up stub: mov 0x31,d0 (minor digit '1': FIRMWARE shows BODY 2.1)")
        self.assertTrue(digit[0]["new"].startswith("8031") and digit[0]["new"][4:] == next(o for o in base["ops"] if o["offset"] == fm.DIGIT)["new"][4:])
        self.assertEqual([o for o in spec["ops"][:len(base["ops"])] if o["offset"] != fm.DIGIT],
                         [o for o in base["ops"] if o["offset"] != fm.DIGIT])
        with self.assertRaisesRegex(SystemExit, "^refusing: ep1-film-mod is not built on this stock file$"):
            self.run_main([look], base_sha="0" * 64)
        with self.assertRaisesRegex(SystemExit, "^refusing: the converted patches do not rebuild"):
            self.run_main([look], result="0" * 64)
        with self.assertRaisesRegex(SystemExit, "^refusing: ep1-film-mod hook overlaps this project's edits$"):
            self.run_main([self.patch("hook", 0x39E72E, "cb")])          # the peaking hook's first byte
        for off, n in ((0x39E72E - 1, 1), (0x39E72E + 9, 1)):            # just outside the 9-byte hook: allowed
            self.run_main([self.patch("near", off, "00" * n)])
        with self.assertRaisesRegex(SystemExit, "^refusing: ep1-film-mod end overlaps"):
            self.run_main([self.patch("end", 0x39E72E - 1, "0000")])      # its last byte is the hook's first
        menu_tail = next(o for o in base["ops"] if "parts" in o)          # a parts op (copy + hex) is measured too
        k, a, n = fm.span(menu_tail)
        self.assertEqual(n, len(b"".join(mk.part(oe.unpack(self.FW.read_bytes())[0][k].code, q) for q in menu_tail["parts"])))
        with self.assertRaisesRegex(SystemExit, "overlaps"):
            self.run_main([self.patch("last", a + n - 1, "ff", block=k)])


class EPM2ModLuts(unittest.TestCase):
    def test_curve_mean_interpolation_clamp_and_never_falling(self):
        g = [float(i) for i in range(1024)] * 3
        c = el.curve(g)
        self.assertEqual((len(c), c[0], c[1], c[128], c[255]), (256, 0, 4, 514, 1023))     # 1*1023/255 = 4.01; 128*4.0118 = 513.5
        g = [2000.0] * 1024 + [-50.0] * 1024 + [0.0] * 1024                              # mean 650, flat
        self.assertEqual(set(el.curve(g)), {650})
        g = [1500.0] * 3072                                                              # clamped to 1023
        self.assertEqual(set(el.curve(g)), {1023})
        g = [-10.0] * 3072
        self.assertEqual(set(el.curve(g)), {0})
        dip = [float(i) for i in range(1024)]; dip[512] = 0.0                            # a dip never makes the curve fall
        c = el.curve(dip * 3); self.assertTrue(all(a <= b for a, b in zip(c, c[1:])))
        self.assertEqual(c[127], 509)                                                    # x = 509.6 interpolates 509..510
        g = [0.0] * 1024 + [float(i) for i in range(1024)] + [0.0] * 1024               # each channel counts a third
        self.assertEqual(el.curve(g)[255], 341)
        with self.assertRaisesRegex(SystemExit, "^refusing: a fit needs three 1,024-point curves$"):
            el.curve([0.0] * 3071)

    def test_saturation(self):
        self.assertEqual([el.saturation(s, False) for s in (1.0, 1.229, 0.599, 0.0, 3.0, 1.0039)], [0, 29, -51, -128, 127, 0])
        self.assertEqual(el.saturation(1.229, True), -128)
        self.assertEqual(el.saturation(-1.0, False), -128)                               # clamped below

    def test_look_layout_and_name_checks(self):
        b = el.look(list(range(256)), 29, "PORTRA 400")
        self.assertEqual(len(b), 722)
        self.assertEqual((b[:4], struct.unpack_from("<HH", b, 4)), (b"LUT1", (0, 33)))
        self.assertEqual(struct.unpack_from("<256H", b, 16), tuple(range(256)))
        self.assertEqual(struct.unpack_from("<12h", b, 528), (29,) * 6 + (0,) * 6)
        self.assertEqual(b[552:706], bytes(154))
        self.assertEqual(b[706:722], b"PORTRA 400" + bytes(6))
        self.assertEqual(el.look([0] * 256, -128, "A" * 15)[706:722], b"A" * 15 + b"\0")
        self.assertEqual(el.look([0] * 256, 0, "A")[706:708], b"A\0")                     # one character is enough
        for bad in ("", "A" * 16, "T\u00e9", "TAB\t", "DEL\x7f"):
            with self.assertRaisesRegex(SystemExit, "^refusing: name .* must be 1-15 printable ASCII characters$"):
                el.look([0] * 256, 0, bad)
        self.assertEqual(el.look([0] * 256, 0, " ~")[706:708], b" ~")                   # the printable range ends

    FITS = PortFilm.REPO / "third_party/EPM2Mod/data/films/catalogue.json"

    @unittest.skipUnless(FITS.exists(), "EPM2Mod submodule not checked out")
    def test_main_writes_the_slots_and_refuses_bad_input(self):
        saved, el.ROOT, el.FILMS = (el.ROOT, el.FILMS), PortFilm.REPO, PortFilm.REPO / "third_party/EPM2Mod/data/films"
        try:
            with tempfile.TemporaryDirectory() as d:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    el.main([d + "/a/b", "ART3=velvia-50", "ART5=tri-x"])
                d = d + "/a/b"                                                                  # nested folders are made
                files = sorted(p.name for p in Path(d).iterdir())
                self.assertEqual(files, [f"ART{i}.LUT" for i in range(1, 7)])
                art5, art3, art6 = (Path(d, f"ART{i}.LUT").read_bytes() for i in (5, 3, 6))
                self.assertEqual((art5[706:712], struct.unpack_from("<h", art5, 528)[0]), (b"TRI-X\0", -128))   # fit sat 0.6: mono by kind
                self.assertIn("ART5.LUT  Kodak Tri-X Reversal 7266  (TRI-X, saturation -128)", out.getvalue())
                self.assertEqual(art3[706:715], b"VELVIA 50")
                self.assertEqual(art6[706:718], b"VISION3 500T")                          # the short catalogue name is expanded
                self.assertIn("ART1.LUT  Kodak Portra 400  (PORTRA 400, saturation 29)", out.getvalue())
                for argv, msg in (([d, "ART7=tri-x"], "is not ART<1-6>="), ([d, "art1=tri-x"], "is not ART<1-6>="),
                                  ([d, "ART1=nope"], "unknown film 'nope'")):
                    with self.assertRaisesRegex(SystemExit, msg):
                        el.main(argv)
                with self.assertRaisesRegex(SystemExit, "E-P1 look files"):
                    el.main([])
                z = Path(d, "bad.npz")
                import zipfile as zf
                with zf.ZipFile(z, "w") as w:
                    w.writestr("G.npy", b"\x93NUMPY\x01\x00" + struct.pack("<H", 40) + b"{'descr': '<i8', 'shape': (1,)}".ljust(40) + bytes(8))
                with zf.ZipFile(z) as r, self.assertRaisesRegex(SystemExit, "^refusing: G.npy is not a little-endian float64 array$"):
                    el.npy(r, "G.npy")
        finally:
            el.ROOT, el.FILMS = saved

if __name__ == "__main__":
    unittest.main(verbosity=1)
