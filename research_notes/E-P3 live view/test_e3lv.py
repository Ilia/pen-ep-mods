"""Tests of e3lv.py. Unit tests use synthetic images (no firmware, no toolchain); `test_claims_hold_on_stock` reads the real E085 /
E086 / E068 blocks and needs build/toolchain (skipped without them, deselect with -m 'not slow').

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P3 live view" -q
"""
import importlib.util
import struct
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("e3lv", HERE / "e3lv.py")
e3lv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e3lv)

BASE = 0x6E601420


@pytest.fixture
def img(monkeypatch):
    """A 4 KB fake E085 block 0 (and the same bytes as E086 / E068 unless a test sets them)."""
    blocks = {"e085": bytearray(b"\xff" * 4096), "e086": bytearray(b"\xff" * 4096), "e068": bytearray(b"\xff" * 4096)}
    monkeypatch.setattr(e3lv, "image", lambda body: bytes(blocks[body]))
    monkeypatch.setattr(e3lv, "BODY", {"e085": ("x", BASE), "e086": ("y", BASE), "e068": ("z", BASE)})
    return blocks


OBJ = """
/x/b0.bin:     file format binary

Disassembly of section .data:

6e89af67 <.data+0x...>:
6e89af67:\t00          \tclr\td0
6e89af68:\t42 08       \tmov\td0,(8,sp)
6e89af6a:\tfc a4 70 5e \tmov\t(0x60605e70),d0
6e89af6e:\t60 60 
6e89af70:\t3c          \tmov\tsp,a0
"""


def test_parse_objdump_joins_continuation_lines():
    assert e3lv.parse_objdump(OBJ) == [b"\x00", b"\x42\x08", bytes.fromhex("fca4705e6060"), b"\x3c"]


def test_parse_objdump_ignores_a_continuation_before_any_instruction():
    assert e3lv.parse_objdump("6e000000:\tff ff \n") == []


@pytest.mark.parametrize("ins,keep", [
    ("fca4705e6060", [1, 1, 0, 0, 0, 0]),   # fc abs32: opcode pair kept, operand masked
    ("f8fefc", [1, 1, 1]),                   # f8: 8-bit fields kept
    ("f9168c", [1, 1, 1]),                   # f9 likewise
    ("fa600020", [1, 1, 0, 0]),              # fa d16 masked
    ("f0f4", [1, 1]),                        # two-byte f-form kept
    ("f17c", [1, 1]),
    ("fe00ca052cfc", [1, 1, 1, 0, 0, 0]),    # fe: bytes from 3 on masked
    ("cd6604f024", [1, 0, 0, 1, 1]),         # call d16: displacement masked, regs / frame kept
    ("dd3287eaffc00c", [1, 0, 0, 0, 0, 1, 1]),  # call d32
    ("df2008", [1, 1, 1]),                   # ret regs, frame kept
    ("de0000", [1, 1, 1]),                   # retf
    ("2c2191", [1, 0, 0]),                   # mov imm16 masked
    ("a001", [1, 1]),                        # cmp imm8 kept
    ("c90a", [1, 1]),                        # bne d8 kept
])
def test_kept(ins, keep):
    assert e3lv.kept(bytes.fromhex(ins)) == [bool(k) for k in keep]


def test_pattern_masks_operands_and_escapes_kept_bytes():
    p = e3lv.pattern([bytes.fromhex("2c2191"), bytes.fromhex("a05c")])   # 0x5c is a regex metacharacter
    assert p == b",.." + b"\xa0\\\\"


def test_find_lists_every_place(img):
    img["e085"][0x100:0x105] = bytes.fromhex("2c1234a001")
    img["e085"][0x200:0x205] = bytes.fromhex("2cabcda001")
    img["e085"][0x300:0x305] = bytes.fromhex("2cabcda002")
    assert e3lv.find([bytes.fromhex("2c0000"), bytes.fromhex("a001")]) == [BASE + 0x100, BASE + 0x200]


def test_find_searches_the_named_body(img):
    img["e068"][0x10:0x12] = b"\xa0\x07"
    assert e3lv.find([b"\xa0\x07"], "e068") == [BASE + 0x10]
    assert e3lv.find([b"\xa0\x07"]) == []


def test_at_reads_by_runtime_address(img):
    img["e085"][0x20:0x24] = b"\x01\x02\x03\x04"
    assert e3lv.at("e085", BASE + 0x21, 2) == b"\x02\x03"


@pytest.mark.parametrize("code,off,want", [
    ("cd1000", 0, 0x10), ("ccf0ff", 0x20, 0x10), ("dd00010000", 0, 0x100), ("dcfcffffff", 8, 4), ("a001", 0, None),
])
def test_targets(code, off, want):
    b = bytearray(b"\xff" * 0x40)
    b[off:off + len(code) // 2] = bytes.fromhex(code)
    assert e3lv.targets(bytes(b), off) == want


def test_callers_returns_site_and_bytes(img):
    img["e085"][0x100:0x105] = bytes.fromhex("cd00f08008")              # call d16 back to 0x0f0? -> target 0x100-0x1000: off image
    img["e085"][0x200:0x205] = bytes.fromhex("cd00018008")              # call d16 to 0x300
    img["e085"][0x400:0x407] = bytes.fromhex("dd00ffffffc00c")          # call d32 to 0x300
    got = e3lv.callers("e085", BASE + 0x300)
    assert got == [(BASE + 0x200, bytes.fromhex("cd00018008")), (BASE + 0x400, bytes.fromhex("dd00ffffffc00c"))]


def test_imm_loads_both_widths(img):
    img["e085"][0x10:0x13] = bytes.fromhex("2d2191")
    img["e085"][0x20:0x26] = bytes.fromhex("fccf21910000")
    img["e085"][0x30:0x36] = bytes.fromhex("fcdc21910000")             # mov imm32,a0: not a d-register load
    assert e3lv.imm_loads("e085", 0x9121) == [BASE + 0x10, BASE + 0x20]


def test_imm_loads_wide_value_has_no_16_bit_form(img):
    img["e085"][0x10:0x13] = bytes.fromhex("2c3412")
    img["e085"][0x40:0x46] = bytes.fromhex("fccc34120100")
    assert e3lv.imm_loads("e085", 0x11234) == [BASE + 0x40]


def test_word_refs_both_aliases_any_alignment(img):
    img["e085"][0x11:0x15] = struct.pack("<I", 0x60605E70)
    img["e085"][0x22:0x26] = struct.pack("<I", 0xA0605E71)
    img["e085"][0x33:0x37] = struct.pack("<I", 0x70605E70)             # another top nibble: not an alias
    img["e085"][0x44:0x48] = struct.pack("<I", 0x60605E72)             # outside [lo, hi)
    assert e3lv.word_refs("e085", 0x60605E70, 0x60605E72) == [BASE + 0x11, BASE + 0x22]


def test_ff_run(img):
    img["e085"][0x80] = 0
    assert e3lv.ff_run("e085", BASE + 0x40, BASE + 0x80)
    assert not e3lv.ff_run("e085", BASE + 0x40, BASE + 0x81)


def test_same_compares_masked_streams(img, monkeypatch):
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [bytes.fromhex("dd11223344c00c"), b"\xa0\x01"])
    img["e085"][0x10:0x19] = bytes.fromhex("dd99887766c00ca001")
    img["e085"][0x30:0x39] = bytes.fromhex("dd99887766c00ca002")
    assert e3lv.same(("e068", 0), ("e085", BASE + 0x10), 9)
    assert not e3lv.same(("e068", 0), ("e085", BASE + 0x30), 9)


def test_same_needs_instructions(monkeypatch):
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [])
    assert not e3lv.same(("e068", 0), ("e085", BASE), 4)


def test_twin_uses_e086_run(img, monkeypatch):
    seen = []
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: seen.append((body, a, n)) or [b"\xa0\x05"])
    img["e085"][0x70:0x72] = b"\xa0\x05"
    assert e3lv.twin(0x1234, 0x10) == [BASE + 0x70]
    assert seen == [("e086", 0x1234, 0x10)]


def test_xdata_votes_from_unique_twins(img, monkeypatch):
    v = 0x6034C880
    for o in (0x100, 0x200):                                          # two E086 uses of v (abs32 loads)
        img["e086"][o:o + 6] = b"\xfc\xa4" + struct.pack("<I", v)
    img["e086"][0x300:0x304] = struct.pack("<I", v)                    # a bare data word: not an operand, no vote
    img["e086"][0x2FE] = 0x00
    img["e085"][0x500:0x508] = b"\xfc\xa4" + struct.pack("<I", 0x6034CB10) + b"\xa0\x01"
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [e3lv.at(body, a, 6), b"\xa0\x01"])
    img["e086"][0x106:0x108] = b"\xa0\x01"
    img["e086"][0x206:0x208] = b"\xa0\x01"
    assert e3lv.xdata(v) == Counter({0x6034CB10: 2})


def test_xdata_ignores_ambiguous_and_short_first_instructions(img, monkeypatch):
    v = 0x60600000
    img["e086"][0x100:0x106] = b"\xfc\xa4" + struct.pack("<I", v)
    img["e085"][0x400:0x406] = b"\xfc\xa4" + struct.pack("<I", 0x11111111)
    img["e085"][0x500:0x506] = b"\xfc\xa4" + struct.pack("<I", 0x22222222)   # two twins: no vote
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [e3lv.at(body, a, 6)])
    assert e3lv.xdata(v) == Counter()
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [b"\xfc\xa4"])  # first instruction not 6 bytes
    assert e3lv.xdata(v) == Counter()


def test_xdata_stops_at_the_limit(img, monkeypatch):
    v = 0x60601234
    for k in range(5):
        img["e086"][0x100 * (k + 1):0x100 * (k + 1) + 6] = b"\xfc\xa4" + struct.pack("<I", v)
    img["e085"][0xF00:0xF06] = b"\xfc\xa4" + struct.pack("<I", 0x60605678)
    monkeypatch.setattr(e3lv, "insns", lambda body, a, n: [e3lv.at(body, a, 6)])
    assert e3lv.xdata(v, limit=3) == Counter({0x60605678: 3})


def test_run_bytes(img):
    img["e085"][0x10:0x12] = b"\xa0\x01"
    assert e3lv.run(("n", "bytes", BASE + 0x10, "a0 01")) == (True, "a001")
    assert e3lv.run(("n", "bytes", BASE + 0x10, "a002"))[0] is False


def test_run_twin_with_and_without_length(monkeypatch):
    calls = []
    monkeypatch.setattr(e3lv, "twin", lambda a, n: calls.append(n) or [0x10])
    assert e3lv.run(("n", "twin", 1, 0x10)) == (True, "0x10")
    assert e3lv.run(("n", "twin", 1, (0x10, 0x18)))[0]
    assert not e3lv.run(("n", "twin", 1, 0x11))[0]
    assert calls == [0x30, 0x18, 0x30]


def test_run_twin_needs_exactly_one(monkeypatch):
    monkeypatch.setattr(e3lv, "twin", lambda a, n: [0x10, 0x20])
    assert e3lv.run(("n", "twin", 1, 0x10)) == (False, "0x10 0x20")


def test_run_same68(monkeypatch):
    monkeypatch.setattr(e3lv, "same", lambda a, b, n: a == ("e068", 5) and b == ("e085", 7) and n == 9)
    assert e3lv.run(("n", "same68", 5, (7, 9))) == (True, "0x7")
    assert not e3lv.run(("n", "same68", 5, (8, 9)))[0]


def test_run_data(monkeypatch):
    monkeypatch.setattr(e3lv, "xdata", lambda v: Counter({0x50: 3, 0x60: 1}))
    assert e3lv.run(("n", "data", 1, (0x50, 3))) == (True, "0x50 x3")
    assert not e3lv.run(("n", "data", 1, (0x50, 4)))[0]
    assert not e3lv.run(("n", "data", 1, (0x60, 1)))[0]
    monkeypatch.setattr(e3lv, "xdata", lambda v: Counter())
    assert e3lv.run(("n", "data", 1, (0x50, 1))) == (False, "none")


def test_run_callers(monkeypatch):
    monkeypatch.setattr(e3lv, "callers", lambda body, a: [(0x10, b"\xcd\x00\x00\x80\x08"), (0x20, b"\xdd\0\0\0\0\x80\x08")])
    assert e3lv.run(("n", "callers", 1, (2, b"\x80\x08"))) == (True, "0x10 0x20")
    assert not e3lv.run(("n", "callers", 1, (1, b"\x80\x08")))[0]
    assert not e3lv.run(("n", "callers", 1, (2, b"\x00\x08")))[0]


def test_run_imm(monkeypatch):
    monkeypatch.setattr(e3lv, "imm_loads", lambda body, v: [1, 2])
    assert e3lv.run(("n", "imm", 0x9121, [1, 2])) == (True, "0x1 0x2")
    assert not e3lv.run(("n", "imm", 0x9121, [1]))[0]


def test_run_readers_counts_abs_loads_only(img):
    v = 0x60605E70
    img["e085"][0x10:0x16] = b"\xfc\xa4" + struct.pack("<I", v)        # mov (abs),d0: a reader
    img["e085"][0x20:0x26] = b"\xfc\x81" + struct.pack("<I", v)        # mov d0,(abs): a writer
    img["e085"][0x30:0x36] = b"\xfc\xa8" + struct.pack("<I", v)        # movbu (abs),d0: not in a0-a7
    img["e085"][0x40:0x46] = b"\xfd\xa4" + struct.pack("<I", v)        # not fc
    assert e3lv.run(("n", "readers", v, [BASE + 0x10])) == (True, f"{BASE + 0x10:#x}")


def test_run_ff(img):
    assert e3lv.run(("n", "ff", BASE, BASE + 0x10)) == (True, "16 B")


def test_run_rejects_an_unknown_kind():
    with pytest.raises(ValueError):
        e3lv.run(("n", "nope", 0, 0))


def test_check_counts_and_exit_code(monkeypatch, capsys):
    monkeypatch.setattr(e3lv, "run", lambda c: (c[0] == "a", "g"))
    assert e3lv.check([("a", "bytes", 1, ""), ("a", "bytes", 2, "")]) == 0
    assert e3lv.check([("a", "bytes", 1, ""), ("b", "bytes", 2, "")]) == 1
    out = capsys.readouterr().out
    assert "PASS  a" in out and "FAIL  b" in out and "1/2 claims hold" in out and "2/2 claims hold" in out


def test_main_dispatch(monkeypatch, capsys):
    monkeypatch.setattr(e3lv, "check", lambda: 7)
    assert e3lv.main(["check"]) == 7
    monkeypatch.setattr(e3lv, "twin", lambda a, n: [a, n])
    assert e3lv.main(["twin", "0x10"]) == 0
    assert e3lv.main(["twin", "0x10", "0x20"]) == 0
    monkeypatch.setattr(e3lv, "twin", lambda a, n: [])
    assert e3lv.main(["twin", "0x10"]) == 0
    monkeypatch.setattr(e3lv, "xdata", lambda v: Counter({v + 1: 2}) if v == 0x10 else Counter())
    assert e3lv.main(["data", "0x10", "0x20"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == ["0x10 0x30", "0x10 0x20", "none", "0x10 -> 0x11 x2", "0x20 -> none"]
    assert e3lv.main([]) == 2 and e3lv.main(["twin"]) == 2 and e3lv.main(["data"]) == 2


STOCK = all((e3lv.ROOT / "build" / s / "b0.bin").exists() for s, _ in e3lv.BODY.values()) and e3lv.OBJDUMP.exists()


@pytest.mark.slow
@pytest.mark.skipif(not STOCK, reason="needs the unpacked stock blocks and build/toolchain")
def test_claims_hold_on_stock(capsys):
    assert e3lv.check() == 0
