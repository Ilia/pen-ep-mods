"""Tests of lvmap.py and map_lv.py: synthetic images for the scanners and checks, the two stock images for the decoders and
the table itself (every row passes; the E-P2 values the specs quote are the ones the checks prove)."""
import json, struct, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import lvmap, map_lv                                      # noqa: E402
from lvmap import Body, Refused                           # noqa: E402

BASE = 0x6F000000
STOCK = all((lvmap.ROOT / "firmware" / f"{s}.BIN").exists() for s, _ in lvmap.STOCK.values())
needs_stock = pytest.mark.skipif(not STOCK, reason="stock images not linked into firmware/")


def body(code: bytes, base: int = BASE) -> Body:
    return Body("T", code, base)


@pytest.fixture(scope="session")
def ctx():
    from oe import unpack
    b1 = {}
    for k, (stem, _b) in lvmap.STOCK.items():
        f = lvmap.ROOT / "build" / stem / "b1.bin"
        b1[k] = f.read_bytes() if f.exists() else unpack((lvmap.ROOT / "firmware" / f"{stem}.BIN").read_bytes())[0][1].code
    return map_lv.Ctx(lvmap.load(1), lvmap.load(2), b1)


@pytest.fixture(scope="session")
def table(ctx):
    rs = map_lv.rows(ctx)
    bad = map_lv.run(ctx, rs)
    return rs, bad


# --- lvmap: Body ---------------------------------------------------------------------------------------------------

def test_body_reads_little_endian_and_refuses_outside():
    b = body(bytes([1, 2, 3, 4, 5]))
    assert (b.u8(BASE), b.u16(BASE), b.u32(BASE)) == (1, 0x0201, 0x04030201)
    assert b.at(BASE + 4, 1) == b"\x05" and b.has(BASE) and b.has(BASE + 4) and not b.has(BASE + 5) and not b.has(BASE - 1)
    for a, n in ((BASE + 2, 4), (BASE - 1, 1), (BASE + 5, 1)):
        with pytest.raises(Refused):
            b.at(a, n)


def test_load_falls_back_to_the_stock_file(tmp_path):
    if not STOCK:
        pytest.skip("no stock")
    (tmp_path / "firmware").symlink_to(lvmap.ROOT / "firmware")
    b = lvmap.load(2, tmp_path)
    assert b.base == 0x6F181420 and b.name == "E-P2" and b.b0 == lvmap.load(2).b0


# --- lvmap: scanners -------------------------------------------------------------------------------------------------

def call16(at: int, target: int, regs: int = 0, frame: int = 4) -> bytes:
    return b"\xcd" + struct.pack("<h", target - at) + bytes([regs, frame])


def call32(at: int, target: int, regs: int = 0, frame: int = 4) -> bytes:
    return b"\xdd" + struct.pack("<i", target - at) + bytes([regs, frame])


def test_callers_finds_rel16_and_rel32_calls_and_optionally_jumps():
    code = bytearray(b"\x00" * 64)
    code[0:5] = call16(BASE, BASE + 40)
    code[8:15] = call32(BASE + 8, BASE + 40)
    code[20:23] = b"\xcc" + struct.pack("<h", 20)              # jmp16 to +40
    code[24:29] = b"\xdc" + struct.pack("<i", 16)              # jmp32 to +40
    code[30:35] = call16(BASE + 30, BASE + 41)                 # elsewhere
    b = body(bytes(code))
    assert lvmap.callers(b, BASE + 40) == [(BASE, "call16"), (BASE + 8, "call32")]
    assert lvmap.callers(b, BASE + 40, jumps=True) == [(BASE, "call16"), (BASE + 8, "call32"), (BASE + 20, "jmp16"), (BASE + 24, "jmp32")]
    assert lvmap.callers(body(b"\x00\xdd\x01\x02"), BASE) == []           # truncated rel32 at the end is skipped
    assert lvmap.callers(body(b"\x00\x00\xcd\x01"), BASE) == []           # truncated rel16


def test_callers_masks_the_target_to_32_bits():
    b = Body("T", call32(0xFFFFFFF0, 0xFFFFFFF0 + 0x20) + b"\0" * 8, 0xFFFFFFF0)
    assert lvmap.callers(b, 0x10) == [(0xFFFFFFF0, "call32")]


def test_refs_finds_every_alias_and_only_with_aliases():
    code = struct.pack("<IIIII", 0x6F470930, 0xAF470930, 0x60470930, 0x12470930, 0x0F470930)
    b = body(code)
    assert lvmap.refs(b, 0x6F470930) == [(BASE, 0x6F470930), (BASE + 4, 0xAF470930), (BASE + 16, 0x0F470930)]
    assert lvmap.refs(b, 0x6F470930, aliases=False) == [(BASE, 0x6F470930)]
    assert lvmap.refs(b, 0x60470930) == [(BASE + 8, 0x60470930)]       # a RAM cell (top byte 0x60): exact only
    assert lvmap.refs(b, 0x12470930) == [(BASE + 12, 0x12470930)]


def test_refs_into_words_at_any_offset_and_jumps():
    code = bytearray(b"\x00" * 40)
    code[1:5] = struct.pack("<I", 0xAF300010)                    # word at an odd offset, uncached alias
    code[9:13] = struct.pack("<I", 0x6F300020)                   # one past the range end: no
    b = body(bytes(code))
    assert lvmap.refs_into(b, 0x6F300010, 0x6F300020) == [BASE + 1]
    assert lvmap.refs_into(b, 0x6F300011, 0x6F300020) == []
    assert lvmap.refs_into(b, 0x6F300000, 0x6F300021) == [BASE + 1, BASE + 9]


def test_jumps_to_bounds():
    code = bytearray(b"\x00" * 32)
    code[0:5] = b"\xdc" + struct.pack("<i", 16)                  # -> BASE+16
    code[8:11] = b"\xcd" + struct.pack("<h", 12)                 # -> BASE+20
    b = body(bytes(code))
    assert lvmap.jumps_to(b, BASE + 16, BASE + 21) == [(BASE, BASE + 16), (BASE + 8, BASE + 20)]
    assert lvmap.jumps_to(b, BASE + 17, BASE + 20) == []
    assert lvmap.jumps_to(body(b"\x00\x00\xdc\x01"), BASE, BASE + 99) == []


# --- lvmap: instruction shapes ---------------------------------------------------------------------------------------

def test_nums_and_is_addr():
    assert lvmap.nums("mov -1360920576,d3") == [-1360920576]
    assert lvmap.nums("call 0x6f1c1124,[d2,d3],12") == [0x6F1C1124, 12]
    assert lvmap.nums("mov d0,(8,sp)") == [8]
    assert [lvmap.is_addr(v) for v in (0x6F000000, 0x60470930, 0xAEDF0400, 0x40700000, 0xFFFFF, 0x100000, 0x30000000, -1360920576, 12)] == \
        [True, True, True, True, False, False, False, True, False]
    assert lvmap.is_addr(0x5FFFFFFF) is False and lvmap.is_addr(0x6FFFFFFF) is True and lvmap.is_addr(0x7FFFFFFF) is False and lvmap.is_addr(0xB0000000) is False


def test_shape_masks_addresses_only():
    assert lvmap.shape("call 0x6f1c1124,[d2,d3],12") == ("call A,[d2,d3],12", [0x6F1C1124])
    assert lvmap.shape("bne 0x6f559fe7") == ("bne A", [0x6F559FE7])
    assert lvmap.shape("mov (0x60470930),d0") == ("mov (A),d0", [0x60470930])
    assert lvmap.shape("add -1360920576,d3") == ("add A,d3", [0xAEE20000])
    assert lvmap.shape("cmp 30000,d0") == ("cmp 30000,d0", [])
    assert lvmap.shape("mov d0,(8,sp)")[0] != lvmap.shape("mov d1,(8,sp)")[0]


@needs_stock
def test_whole(ctx):
    assert lvmap.whole(ctx.p[1], 0x6F52F9A3, 0x20) == 0x1E and lvmap.whole(ctx.p[1], 0x6F52F9A3, 0x1E) == 0x1E
    assert lvmap.whole(ctx.p[1], 0x6F52F9A3, 1) == 0


def test_pattern_masks_moved_operands_and_rel8():
    p = lvmap.pattern([b"\xc9\x0a", b"\x82", b"\xcd\x0e\xfa\x80\x08", b"\xa5\x01"])
    assert p == b"\xc9." + b"\x82" + b"\xcd..\x80\x08" + b"\xa5\x01"


# --- lvmap: twin / find2 on the stock images ---------------------------------------------------------------------------

@needs_stock
def test_twin_and_located_battery_check(ctx):
    pairs = ctx.located(0x6F1E0FA5, 0x38, 0x6F1E2120)
    assert (0x6F1E09B9, 0x6F1E1B34) in pairs and (0x6F1E0FB3, 0x6F1E212E) in pairs and pairs[0] == (0x6F1E0FA5, 0x6F1E2120)
    end, _ = lvmap.twin(ctx.p[1], ctx.p[2], 0x6F1E0FA5, 0x6F1E2120, 0x38)
    assert end == 0x6F1E2158


@needs_stock
def test_twin_refusals(ctx):
    with pytest.raises(Refused, match="0x6f52f9ae"):
        ctx.twin(0x6F52F9A3, 0x6F559EAD, 0x1E)                         # the call's register list differs
    ctx.twin(0x6F52F9A3, 0x6F559EAD, 0x1E, frozenset({0x6F52F9AE}))    # accepted once read
    with pytest.raises(Refused, match="not whole"):
        ctx.twin(0x6F1E0FA6, 0x6F1E2121, 0x38)                         # ends inside an instruction
    with pytest.raises(Refused, match="not whole"):
        lvmap.twin(ctx.p[1], ctx.p[2], 0x6F1E0FA5, 0x6F1E2120, 0)
    with pytest.raises(Refused):
        ctx.twin(0x6F1E0FA5, 0x6F1E2121, 0x38)                         # E-P2 side misaligned
    with pytest.raises(Refused, match="masked run"):
        ctx.located(0x6F1E0FA5, 0x38, 0x6F1E2121)


@needs_stock
def test_twin_refuses_a_different_address_count_and_e_p2_decode(ctx):
    with pytest.raises(Refused):
        ctx.twin(0x6F1E0FA5, 0x6F559FF4, 6)                            # other code
    cut = lvmap.Body("E-P2", ctx.p[2].b0[:0x6F1E2120 - 0x6F181420 + 10], ctx.p[2].base)   # the image ends 10 bytes into the run
    with pytest.raises(Refused, match="does not decode"):
        lvmap.twin(ctx.p[1], cut, 0x6F1E0FA5, 0x6F1E2120, 0x38)


@needs_stock
def test_find2_hits(ctx):
    assert lvmap.find2(ctx.p[1], ctx.p[2], 0x6F52BCE8, 0x1A) == [0x6F555DB1]
    assert len(lvmap.find2(ctx.p[1], ctx.p[2], 0x6F39AFB8, 0x18)) == 2


@needs_stock
def test_branches_into(ctx):
    assert lvmap.branches_into(ctx.p[2], 0x6F559FF5, 0x6F559FFD, 0x6F559EAD) == []
    assert 0x6F559FC2 in lvmap.branches_into(ctx.p[2], 0x6F559FE7, 0x6F559FE8, 0x6F559EAD)
    assert 0x6F559EB8 in lvmap.branches_into(ctx.p[2], 0x6F559FF4, 0x6F559FF5, 0x6F559EAD)
    assert lvmap.branches_into(ctx.p[2], 0x6F559FE8, 0x6F559FE9) == []


@needs_stock
def test_main_commands(capsys):
    assert lvmap.main([]) == 2 and lvmap.main(["what", "1"]) == 2
    assert capsys.readouterr().out.count("Methods") == 2
    assert lvmap.main(["callers", "2", "0x6F559FF4"]) == 0
    assert capsys.readouterr().out.split() == ["0x6f559eb8", "call16"]
    assert lvmap.main(["refs", "2", "0x60470930"]) == 0
    assert "0x6f559ff9 0x60470930" in capsys.readouterr().out
    assert lvmap.main(["dis", "2", "0x6F559FF4", "3"]) == 0
    assert capsys.readouterr().out.startswith("6f559ff4  00               clr d0")
    assert lvmap.main(["find2", "0x6F52BCE8", "0x1A"]) == 0 and "0x6f555db1" in capsys.readouterr().out
    assert lvmap.main(["twin", "0x6F1E0FA5", "0x6F1E2120", "6"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("end 0x6f1e2126") and "0x6f1e0fa9 -> 0x6f1e2124" in out


# --- map_lv: checks on synthetic bodies -----------------------------------------------------------------------------------

def synth_ctx(code2: bytes, code1: bytes = b"\0" * 64, b1=None) -> map_lv.Ctx:
    return map_lv.Ctx(body(code1), body(code2), b1)


def test_mask_and_regs():
    assert map_lv.mask(["d2", "d3", "a2", "a3"]) == 0xF0 and map_lv.mask([]) == 0 and map_lv.mask(["a2"]) == 0x20
    assert map_lv.regs_of(0xB0) == ["d2", "a2", "a3"] and map_lv.regs_of(0) == []


def test_sites_and_callers_check():
    code = bytearray(b"\0" * 48)
    code[0:5] = call16(BASE, BASE + 40, 0xC0, 12)
    code[10:17] = call32(BASE + 10, BASE + 40, 0xC0, 12)
    c = synth_ctx(bytes(code))
    assert c.sites(2)[BASE + 40] == [(BASE, 0xC0, 12), (BASE + 10, 0xC0, 12)]
    assert c.call_stats(2, BASE + 40) == (2, {(0xC0, 12)}) and c.call_stats(2, BASE + 41) == (0, set())
    c.callers(2, BASE + 40, 2, ["d2", "d3"], 12)
    for n, regs, f in ((1, ["d2", "d3"], 12), (2, ["d2"], 12), (2, ["d2", "d3"], 16)):
        with pytest.raises(Refused):
            c.callers(2, BASE + 40, n, regs, f)
    assert c.sites(2) is c.sites(2)


def test_sites_take_whole_calls_up_to_the_end():
    code = b"\0" * 10 + call16(BASE + 10, BASE)                    # ends the image: still whole
    assert synth_ctx(code).sites(2) == {BASE: [(BASE + 10, 0, 4)]}
    code = b"\0" * 10 + call16(BASE + 10, BASE)[:4]                # cut: no call
    assert synth_ctx(code).sites(2) == {}
    code = b"\0" * 4 + call32(BASE + 4, BASE)                      # rel32 ending the image
    assert synth_ctx(code).sites(2) == {BASE: [(BASE + 4, 0, 4)]}
    assert synth_ctx(b"\0" * 4 + call32(BASE + 4, BASE)[:6]).sites(2) == {}


def test_bytes_u32_ff_string_checks():
    c = synth_ctx(b"\x01\x02\x03\x04" + b"\xff" * 8 + b"focus_lv\0xx" + b"\0" * 40)
    c.bytes_at(2, BASE, "01020304")
    c.u32_at(2, BASE, 0x04030201)
    c.ff(2, BASE + 4, BASE + 12)
    c.string(2, BASE + 12, "cus_l")
    for f in (lambda: c.bytes_at(2, BASE, "0102030405"), lambda: c.u32_at(2, BASE, 1), lambda: c.ff(2, BASE + 3, BASE + 12),
              lambda: c.ff(2, BASE + 4, BASE + 13), lambda: c.string(2, BASE + 12, "focus_lvx")):
        with pytest.raises(Refused):
            f()


def test_no_refs_check():
    c = synth_ctx(struct.pack("<I", 0xAF000010) + b"\0" * 60)
    c.no_refs(2, 0x6F000011, 0x6F000020)
    with pytest.raises(Refused, match="0x6f000000"):
        c.no_refs(2, 0x6F000010, 0x6F000011)


@needs_stock
def test_not_operand_and_stray(ctx):
    ctx.not_operand(2, 0x6F2BBAD8)                                   # "..o4 .." text
    with pytest.raises(Refused, match="operand"):
        ctx.not_operand(2, 0x6F559FF9)                               # the hook's `mov (0x60470930),d0` operand
    ctx.no_refs(2, 0x6F342C00, 0x6F342E00, frozenset({0x6F337FA6, 0x6F449E23, 0x6F5C0D37}))
    with pytest.raises(Refused, match="referenced"):
        ctx.no_refs(2, 0x6F342C00, 0x6F342E00, frozenset({0x6F337FA6, 0x6F449E23}))


def test_pair_check():
    c = synth_ctx(b"")
    pairs = [(0x6F000000, 0x6F100000), (0x6025D1CC, 0x604707AC), (0xAEE20000, 0xAEDF0400)]
    c.pair(pairs, 0x6025D1CC, 0x604707AC)
    c.pair(pairs, 0xAEE20000, 0xAEDF0400)
    c.pair(pairs + [(0x6025D1CC, 0xA04707AC)], 0x6025D1CC, 0x604707AC)     # an alias of the same place
    for p, x1, x2 in ((pairs, 0x6025D1CC, 0x604707B0), (pairs, 0x6025D1D0, 0x604707B0),
                      (pairs + [(0x6025D1CC, 0x604707B0)], 0x6025D1CC, 0x604707AC), ([(0x1025D1CC, 0x604707AC)], 0x6025D1CC, 0x604707AC)):
        with pytest.raises(Refused):
            c.pair(p, x1, x2)


def test_b1_u32_check():
    c = synth_ctx(b"", b1={2: b"\0\0\0\0" + struct.pack("<I", 0xAFEBF29C)})
    c.b1_u32(2, 4, 0xAFEBF29C)
    with pytest.raises(Refused):
        c.b1_u32(2, 0, 0xAFEBF29C)


def glyph(w: int, h: int, runs: list[int]) -> bytes:
    """A glyph of the camera's format: size bytes, 1, then 4-bit runs low nibble first."""
    hdr = bytes([(h - 1) & 0xFF, ((w - 1) & 15) << 4 | (h - 1) >> 8, (w - 1) >> 4, 1])
    if len(runs) % 2:
        runs = runs + [0]
    return hdr + bytes(runs[i] | runs[i + 1] << 4 for i in range(0, len(runs), 2))


def test_glyph_len_counts_whole_runs():
    g = glyph(3, 2, [0xF, 0x1])          # 4 + 2 = 6 pixels: two runs, one byte
    assert map_lv.glyph_len(g, 0) == 5
    g = glyph(3, 3, [0xF, 0xF, 0x0])     # 4 + 4 + 1 = 9: three runs, two bytes
    assert map_lv.glyph_len(g, 0) == 6
    g = glyph(17, 1, [3, 3, 3, 3, 3])    # w 17 uses the high width byte: 5 runs of 4 = 20 >= 17
    assert map_lv.glyph_len(g, 0) == 7
    g = glyph(1, 257, [3] * 65)          # h 257 uses the low nibble of byte 1: 65 runs of 4 = 260 >= 257
    assert map_lv.glyph_len(g, 0) == 4 + 33


def font_image(width: int, glyphs: list[bytes]) -> tuple[bytes, int]:
    """A block-1 image with a one-font table at offset 0 (runtime B1_BASE): table -> descriptor -> 96 glyph pointers."""
    B = map_lv.B1_BASE
    desc = 16
    pool = desc + 4 + 4 * 96
    ptrs, data = [], b""
    for c in range(96):
        g = glyphs[c % len(glyphs)]
        ptrs.append(B + pool + len(data))
        data += g
    img = struct.pack("<II", B + desc, 0) + b"\0" * 8 + struct.pack("<HH", width, 12) + struct.pack("<96I", *ptrs) + data
    return img, B


def test_font_and_fonts_check():
    g1, g2 = glyph(3, 2, [0xF, 0x1]), glyph(3, 2, [0xE, 0x2])
    a, B = font_image(12, [g1, g2])
    b, _ = font_image(12, [g1, g2])
    w, h, gl = map_lv.font(a, B, 0)
    assert (w, h, len(gl), gl[0], gl[1], gl[2]) == (12, 12, 96, g1, g2, g1)
    c = synth_ctx(b"", b1={1: a, 2: b})
    c.fonts(B, B, 1)
    for other in (font_image(12, [g1, g1])[0], font_image(11, [g1, g2])[0]):
        with pytest.raises(Refused, match="font 0"):
            synth_ctx(b"", b1={1: a, 2: other}).fonts(B, B, 1)


def test_run_collects_failures_and_marks_rows():
    def boom():
        raise Refused("x")
    rs = [dict(name="a", checks=(lambda: None,)), dict(name="b", checks=(boom, lambda: None, boom)),
          dict(name="c", checks=(lambda: struct.unpack("<I", b""),))]
    assert map_lv.run(None, rs) == ["b: x", "b: x", "c: unpack requires a buffer of 4 bytes"]
    assert [r["ok"] for r in rs] == [True, False, False]


def test_hx_and_markdown():
    assert map_lv.hx(0xFFFF) == "65535" and map_lv.hx(0x10000) == "0x00010000" and map_lv.hx(30000) == "30000"
    md = map_lv.markdown([dict(name="n", kind="data", e1=0x6025D328, e2=0x60470930, conf="V", ok=True, used="sdk", how="h"),
                          dict(name="m", kind="const", e1=60, e2=30000, conf="I", ok=False, used="-", how="g")])
    assert md.splitlines() == ["| Name | Kind | E-P1 | E-P2 | | Used by | Evidence |", "|---|---|---|---|---|---|---|",
                               "| n | data | 0x6025D328 | 0x60470930 | V | sdk | h |", "| m | const | 60 | 30000 | FAIL | - | g |"]


def test_api_rows_writes_ok_funcs_with_one_form():
    code = bytearray(b"\0" * 64)
    code[0:5] = call16(BASE, BASE + 40, 0x80, 16)
    code[8:13] = call16(BASE + 8, BASE + 40, 0x80, 16)
    code[16:21] = call16(BASE + 16, BASE + 50, 0x80, 16)
    code[24:29] = call16(BASE + 24, BASE + 50, 0x00, 4)          # two forms: left out
    code[40:50] = bytes(range(10))
    c = synth_ctx(bytes(code))
    rs = [dict(name="fw_a", kind="func", e1=0x6F5342AD, e2=BASE + 40, ok=True, how='x "q"'),
          dict(name="fw_b", kind="func", e1=1, e2=BASE + 50, ok=True, how=""),
          dict(name="fw_c", kind="func", e1=1, e2=BASE + 40, ok=False, how=""),
          dict(name="d", kind="data", e1=1, e2=BASE + 40, ok=True, how="")]
    t = map_lv.api_rows(c, rs)
    assert t.count("[[func]]") == 1
    assert '\nname = "fw_a"\naddr = 0x6F000028\nregs = ["d2"]\nframe = 16\ncallers = 2\nsig = "00010203040506070809"\n' \
           "src = \"E-P1 0x6f5342ad; x 'q'\"\n" in t


# --- the table on the stock images ------------------------------------------------------------------------------------------

@needs_stock
def test_tag_and_no_entry_refuse(ctx):
    ctx.tag(264, 266)
    with pytest.raises(Refused, match="setting 264"):
        ctx.tag(264, 264)
    with pytest.raises(Refused, match="0x6f559fc2"):
        ctx.no_entry(2, 0x6F559FE6, 0x6F559FE8, 0x6F559EAD)
    ctx.no_entry(2, 0x6F559FF4, 0x6F559FFD, 0x6F559EAD)


@needs_stock
def test_every_row_passes(table):
    rs, bad = table
    assert bad == [] and all(r["ok"] for r in rs)
    assert len(rs) == 65 and sum(r["conf"] == "V" for r in rs) == 64


@needs_stock
def test_quoted_values(table):
    e2 = {r["name"]: r["e2"] for r in table[0]}
    want = {"lvhook": 0x6F559FF4, "LV_BACK": 0x6F559FFD, "MOV_TIMEOUT": 0x60470930, "LV_THROUGH": 30000, "PALETTE": 0x604707AC,
            "PLANE": 0xAEDF0400, "FRAMES": 0x6F5CC004, "LV_BUF_IDX": 0x60470E64, "SHOWN_KIND": 0x6046F5C6, "FACE_OWNER": 0x6046D1C5,
            "TAKEFCS_MF": 0x603F85E1, "TAKEFCS_LV": 0x603F85EA, "OSD_FONTS": 0xAFCB72A4, "FILM_TEXTS": 0xAFEBF29C, "LV_LAYOUT": 0x60453D24,
            "LV_Y": 0x60470836, "fw_plane_clear": 0x6F5594CB, "fw_plane_show": 0x6F54E2EF, "fw_plane_gate": 0x6F54F803,
            "fw_display_lcd": 0x6F55E9CA, "fw_get": 0x6F1C1124, "fw_info": 0x6F373A3A, "battcap": 0x6F1E2120, "battmark": 0x6F3A5374,
            "BATT_CHK_EQ1": 0x6F1E2126, "BATT_CHK_NE1": 0x6F1E212E, "BATT_MARK_CLASS": 0x6F378DFE, "BATT_MARK_BACK": 0x6F3A537B,
            "BATT_LEVEL": 0x603F3C62, "BATT_CLASS": 0x603F3C64, "BATT_THRESH": 0x6F301308, "UPDATE_CHECK_NEXT": 0x6F54DB08,
            "VERSION_DIGIT": 0xAF395BD9, "PEAKING": 266, "ZEBRA": 30, "PEAKING LVL": 401, "OV_INFO_STYLE": 40}
    assert {k: e2[k] for k in want} == want


@needs_stock
def test_a_wrong_value_fails(ctx):
    rs = map_lv.rows(ctx)
    r = next(r for r in rs if r["name"] == "PALETTE")
    assert map_lv.run(ctx, [r]) == []
    ctx2 = map_lv.Ctx(ctx.p[1], lvmap.Body("E-P2", ctx.p[2].b0[:0x3D8BD4] + b"\0" * 6 + ctx.p[2].b0[0x3D8BDA:], ctx.p[2].base), ctx.b1)
    r2 = next(r for r in map_lv.rows(ctx2) if r["name"] == "lvhook")
    assert map_lv.run(ctx2, [r2]) and r2["ok"] is False


@needs_stock
def test_main_writes_the_three_files(tmp_path, capsys):
    assert map_lv.main([str(tmp_path)]) == 0
    assert "65 rows, 65 pass, V 64, I 1" in capsys.readouterr().out
    rows = json.loads((tmp_path / "e070_lv.json").read_text())
    assert len(rows) == 65 and "checks" not in rows[0]
    assert (tmp_path / "e070_lv.md").read_text().count("\n") == 67
    api = (tmp_path / "fw_api_e070.toml").read_text()
    assert 'name = "fw_display_lcd"\naddr = 0x6F55E9CA\nregs = ["d2"]\nframe = 16\ncallers = 6' in api
    assert map_lv.main([]) == 0
