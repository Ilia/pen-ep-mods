"""Host tests for e3map.py and loadmap.py (synthetic inputs only; no stock file needed).

    python3 -I -m pytest -q "research_notes/E-P3 site map/test_e3map.py"
"""
import array
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e3map  # noqa: E402
import loadmap  # noqa: E402
from e3map import Body, Pairs  # noqa: E402

BASE = 0x6E601420


def mk(data: bytes, base: int = BASE, name: str = "e085") -> Body:
    return Body(name, data, base)


# ---- Body -----------------------------------------------------------------------------------------------------------

def test_body_reads_and_bounds():
    b = mk(bytes(range(16)))
    assert b.off(BASE + 3) == 3
    assert b.at(BASE + 2, 3) == bytes([2, 3, 4])
    assert b.u16(BASE + 0) == 0x0100
    assert b.u32(BASE + 4) == 0x07060504
    with pytest.raises(ValueError):
        b.off(BASE - 1)
    with pytest.raises(ValueError):
        b.off(BASE + 16)
    assert b.off(BASE + 15) == 15


# ---- Pairs ----------------------------------------------------------------------------------------------------------

def pairs_of(vals, base_a=0x1000, base_b=0x2000) -> Pairs:
    return Pairs(array.array("i", vals).tobytes(), base_a, base_b)


def test_pairs_get():
    p = pairs_of([-1, 5, -1, 7])
    assert p.get(0x1000) is None
    assert p.get(0x1001) == 0x2005
    assert p.get(0x1003) == 0x2007
    assert p.get(0x0FFF) is None
    assert p.get(0x1004) is None


def test_pairs_near():
    p = pairs_of([-1, 5, -1, -1, -1])
    assert p.near(0x1001) == 0x2005
    assert p.near(0x1003) == 0x2007                 # 2 past the pair before
    assert p.near(0x1000) is None                   # nothing at or before
    assert p.near(0x1004, span=3) is None           # the pair before is 3 away: outside span 3
    assert p.near(0x1004, span=4) == 0x2008


def test_pairs_loader(tmp_path, monkeypatch):
    d = tmp_path / "build"
    (d / "e3map").mkdir(parents=True)
    (d / "e3map" / "xmap-e101-e085.i32").write_bytes(array.array("i", [3]).tobytes())
    (d / "xmap-e086-e085.i32").write_bytes(array.array("i", [9]).tobytes())
    monkeypatch.setattr(e3map, "ROOT", tmp_path)
    e3map.pairs.cache_clear()
    assert e3map.pairs("e101", "e085").get(0x7E421020) == BASE + 3       # build/e3map first
    assert e3map.pairs("e086", "e085").get(0x6E601420) == BASE + 9       # else build/
    e3map.pairs.cache_clear()


# ---- objdump parsing, norm, twin ---------------------------------------------------------------------------------

LISTING = """
b0.bin:     file format binary

Disassembly of section .data:

6e739359 <.data+0x137f39>:
6e739359:\tfc a9 05 f5 \tmovbu\t(0x6055f505),d1
6e73935d:\t55 60 
6e73935f:\t00          \tclr\td0
6e739360:\tdd 92 f7 02 \tcall\t0x6e738c37 <x>,[],4
6e739364:\t00 00 04 
"""


def test_parse_objdump_merges_continuations():
    ins = e3map.parse_objdump(LISTING)
    assert [a for a, _, _ in ins] == [0x6E739359, 0x6E73935F, 0x6E739360]
    assert ins[0][1] == bytes.fromhex("fca905f55560")
    assert ins[0][2] == "movbu\t(0x6055f505),d1"
    assert ins[1][1] == b"\x00"
    assert ins[2][1] == bytes.fromhex("dd92f702000004")


def test_parse_objdump_ignores_orphan_continuation():
    assert e3map.parse_objdump("6e73935d:\t55 60 \n") == []


def test_norm_masks_numbers_and_symbols():
    assert e3map.norm("call\t0x6e738c37 <x>,[],4") == "call\t#,[],#"
    assert e3map.norm("mov\t-32769,d2") == "mov\t#,d2"
    assert e3map.norm("add\t12,a0 ") == "add\t#,a0"
    assert e3map.norm("movbu\t(0x6055f505),d1") == "movbu\t(#),d1"
    assert e3map.norm("call\t0x10 <a>,[d2] <b>") == "call\t#,[d2]"


def test_twin_counts_until_first_difference():
    a = [(0, b"", "mov\t1,d0"), (1, b"", "call\t0x10,[],4"), (2, b"", "ret\t[],4")]
    b = [(9, b"", "mov\t7,d0"), (9, b"", "call\t0x99,[],4"), (9, b"", "retf\t[],0")]
    assert e3map.twin(a, b) == 2
    assert e3map.twin(a, a) == 3
    assert e3map.twin(a, a, n=2) == 2
    assert e3map.twin(a[1:], a) == 0


# ---- call sites, frames, immediates ----------------------------------------------------------------------------------

def call16(at: int, target: int, regs: int, frame: int) -> bytes:
    return bytes([0xCD]) + struct.pack("<h", target - at) + bytes([regs, frame])


def call32(at: int, target: int, regs: int, frame: int) -> bytes:
    return bytes([0xDD]) + struct.pack("<i", target - at) + bytes([regs, frame])


def test_call_sites_both_forms():
    code = call16(BASE + 0, BASE + 0x40, 0xC0, 12) + call32(BASE + 5, BASE - 0x100, 0x20, 8) + b"\xcb" * 8
    sites = [s for s in e3map.call_sites(code, BASE)]
    assert (BASE + 0x40, 0xC0, 12, BASE) in sites
    assert ((BASE - 0x100) & 0xFFFFFFFF, 0x20, 8, BASE + 5) in sites


def test_call_sites_dd_needs_room():
    code = b"\xcb" * 4 + bytes([0xDD, 1, 0, 0, 0])      # a DD 5 bytes from the end has no regs/frame bytes
    assert [s for s in e3map.call_sites(code, BASE) if s[3] == BASE + 4] == []


def test_call_sites_dd_at_exact_end():
    code = bytes([0xCB, 0xCB]) + call32(BASE + 2, BASE + 0x10, 0x80, 4)
    assert (BASE + 0x10, 0x80, 4, BASE + 2) in list(e3map.call_sites(code, BASE))


def test_regs_of():
    assert e3map.regs_of(0xF0) == ["d2", "d3", "a2", "a3"]
    assert e3map.regs_of(0x80) == ["d2"]
    assert e3map.regs_of(0x10) == ["a3"]
    assert e3map.regs_of(0) == []


def test_frame_of_majority():
    assert e3map.frame_of([]) is None
    sites = [(0xC0, 12, 1), (0xC0, 12, 2), (0x80, 8, 3)]
    assert e3map.frame_of(sites) == (["d2", "d3"], 12, 2, 3)


def test_callers_and_callmap(monkeypatch):
    code = call16(BASE, BASE + 0x20, 0xC0, 12) + call16(BASE + 5, BASE + 0x20, 0xC0, 12) + b"\xcb" * 0x30
    monkeypatch.setattr(e3map, "body", lambda k: mk(code))
    e3map._callmap.cache_clear()
    assert [a for _, _, a in e3map.callers("e085", BASE + 0x20)] == [BASE, BASE + 5]
    assert e3map.callers("e085", BASE + 0x21) == []
    e3map._callmap.cache_clear()


def test_imm32_refs_classes():
    v = 0x6055F505
    data = bytearray(b"\xcb" * 32)
    data[8:12] = struct.pack("<I", v)                    # aligned word
    data[13:19] = b"\xfc\xa9" + struct.pack("<I", v)     # FC prefix: instruction at 13
    data[21:25] = struct.pack("<I", v)                   # neither
    data[19] = 0x11
    r = e3map.imm32_refs(mk(bytes(data)), v)
    assert r["data"] == [BASE + 8]
    assert r["imm"] == [BASE + 13]
    assert r["other"] == [BASE + 21]


def test_imm32_refs_fd_fe_prefix():
    v = 0x11223344
    data = b"\x00" + b"\xfd\x00" + struct.pack("<I", v) + b"\x00" + b"\xfe\x00" + struct.pack("<I", v) + b"\x00\x00"
    r = e3map.imm32_refs(mk(data), v)
    assert r["imm"] == [BASE + 1, BASE + 8]


def test_imm32_refs_prefix_at_start():
    v = 0x01020304
    data = b"\xfc" + struct.pack("<I", v) + b"\x00\x00\x00"      # value at 1: only one byte before it
    r = e3map.imm32_refs(mk(data), v)
    assert r["other"] == [BASE + 1] and r["imm"] == []


# ---- texts -------------------------------------------------------------------------------------------------------

def test_text_at_and_english():
    s = "I.S. 1".encode("utf-16-le") + b"\0\0"
    b1 = bytearray(0x200)
    b1[0x100:0x100 + len(s)] = s
    assert e3map.text_at(bytes(b1), 0x100) == "I.S. 1"
    assert e3map.text_at(bytes(b1), 0x100, limit=4) == "I."
    # english(): array entry -> pointer -> offset
    arr = 0x20
    old = (e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0)
    try:
        e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0 = arr, 0xAFF7D000, 0x80
        struct.pack_into("<I", b1, arr + 4 * 3, 0xAFF7D000 + (0x100 - 0x80))
        struct.pack_into("<I", b1, arr + 4 * 4, 0x10)              # outside block 1 -> None
        assert e3map.english(3, bytes(b1)) == "I.S. 1"
        assert e3map.english(4, bytes(b1)) is None
    finally:
        e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0 = old


def test_english_edge_offsets():
    b1 = bytearray(0x40)
    old = (e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0)
    try:
        e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0 = 0x20, 0x1000, 0
        struct.pack_into("<I", b1, 0x20, 0x1000)          # offset 0: valid (empty string here)
        struct.pack_into("<I", b1, 0x24, 0x1000 + 0x40)   # offset == len: invalid
        assert e3map.english(0, bytes(b1)) == ""
        assert e3map.english(1, bytes(b1)) is None
    finally:
        e3map.TEXT_ARRAY, e3map.TEXT_PTR0, e3map.TEXT_OFF0 = old


# ---- loadmap -----------------------------------------------------------------------------------------------------

def test_ff_runs():
    data = b"\x00" + b"\xff" * 4 + b"\x00" + b"\xff" * 2 + b"\x00" + b"\xff" * 3
    assert loadmap.ff_runs(data, 0x100, 0x100, 0x100 + len(data), 3) == [(0x101, 0x105), (0x109, 0x10C)]
    assert loadmap.ff_runs(data, 0x100, 0x100, 0x100 + len(data), 2) == [(0x101, 0x105), (0x106, 0x108), (0x109, 0x10C)]
    assert loadmap.ff_runs(data, 0x100, 0x102, 0x104, 2) == [(0x102, 0x104)]       # clipped to the window
    assert loadmap.ff_runs(data, 0x100, 0x100, 0x100 + len(data), 5) == []


def C(s, e):
    return loadmap.Copy("x", s, e, 0, "", ())


def test_gaps():
    assert loadmap.gaps([C(10, 20), C(30, 40)], 0, 50) == [(0, 10), (20, 30), (40, 50)]
    assert loadmap.gaps([C(0, 25), C(20, 50)], 0, 50) == []                         # overlap, full cover
    assert loadmap.gaps([C(30, 40), C(10, 20)], 10, 40) == [(20, 30)]               # unsorted input
    assert loadmap.gaps([C(10, 60)], 0, 50) == [(0, 10)]
    assert loadmap.gaps([], 5, 9) == [(5, 9)]


def test_aliases():
    assert loadmap.aliases(BASE + 0x10, BASE) == [BASE + 0x10, BASE + 0x10 + 0x40000000, 0x402C0030, 0x802C0030]


def test_pointer_hits():
    lo, hi = BASE + 0x40, BASE + 0x48
    data = bytearray(0x60)
    struct.pack_into("<I", data, 0x00, BASE + 0x44)                 # runtime alias, aligned
    struct.pack_into("<I", data, 0x09, BASE + 0x40 + 0x40000000)    # uncached alias, unaligned
    struct.pack_into("<I", data, 0x10, 0x402C0020 + 0x47)           # flash alias, last byte of the range
    struct.pack_into("<I", data, 0x14, 0x402C0020 + 0x48)           # flash alias, one past: no hit
    struct.pack_into("<I", data, 0x40, BASE + 0x44)                 # inside the range itself: ignored
    struct.pack_into("<I", data, 0x18, 0x802C0020 + 0x40)           # flash uncached, first byte
    hits = loadmap.pointer_hits(bytes(data), BASE, lo, hi)
    assert hits == [(BASE + 0x00, BASE + 0x44), (BASE + 0x09, BASE + 0x40000040), (BASE + 0x10, 0x402C0067),
                    (BASE + 0x18, 0x802C0060)]


def test_check_copies():
    data = bytearray(0x20)
    data[4:6] = b"\xab\xcd"
    good = loadmap.Copy("g", 0, 0, 0, "", ((BASE + 4, b"\xab\xcd"),))
    bad = loadmap.Copy("b", 0, 0, 0, "", ((BASE + 4, b"\xab\xce"),))
    b = mk(bytes(data))
    assert loadmap.check_copies(b, (good,)) == []
    out = loadmap.check_copies(b, (good, bad))
    assert len(out) == 1 and out[0].startswith("b: ") and "abcd" in out[0] and "abce" in out[0]


def test_copies_table_is_ordered_and_disjoint():
    cs = sorted(loadmap.COPIES, key=lambda c: c.start)
    for a, b in zip(cs, cs[1:]):
        assert a.end <= b.start
    for c in cs:
        assert c.start < c.end and c.checks


def test_main_reports(monkeypatch, capsys):
    data = bytearray(b"\xff" * 0x80)
    monkeypatch.setattr(loadmap, "body", lambda k: mk(bytes(data)))
    monkeypatch.setattr(loadmap, "COPIES", (loadmap.Copy("c", BASE + 0x10, BASE + 0x50, BASE, "reset", ()),))
    assert loadmap.main(["--min", "8"]) == 0
    out = capsys.readouterr().out
    assert "| c | 0x6e601430-0x6e601470 | 64 | reset |" in out
    assert "- 0x6e601420-0x6e601430 (16 B)" in out and "- 0x6e601470-0x6e6014a0 (48 B)" in out
    assert "| c | 0x6e601430-0x6e601470 | 64 |" in out.split("0xFF runs")[1]


def test_main_refuses_bad_copy(monkeypatch, capsys):
    monkeypatch.setattr(loadmap, "body", lambda k: mk(b"\x00" * 16))
    monkeypatch.setattr(loadmap, "COPIES", (loadmap.Copy("c", BASE, BASE + 4, BASE, "", ((BASE, b"\x01"),)),))
    assert loadmap.main([]) == 1
    assert "c: " in capsys.readouterr().out
