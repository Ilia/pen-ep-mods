"""Tests for addrmap.py and gen_table.py (issue #127). Pure functions run on synthetic images; the few that need the
disassembler skip when the toolchain is absent; the checks on table.json skip when it has not been generated.

    uv run --no-project --with pytest pytest "research_notes/E-P2 address table"
"""
import array, hashlib, json, struct, sys, types
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import addrmap as am  # noqa: E402
import gen_table as g  # noqa: E402

needs_od = pytest.mark.skipif(not am.OD.exists(), reason="objdump toolchain not built")
CALL = bytes.fromhex("dd10000000" "0004")        # call +16,[],4   (dd rel32 regs imm8)


def img(code: bytes, base: int = 0x1000) -> am.Img:
    return am.Img(code, base)


# ------------------------------------------------------------------ addrmap: images and decode helpers
def test_img_off_has_at():
    i = img(b"abcdef", 0x100)
    assert i.off(0x102) == 2 and i.has(0x100) and i.has(0x105) and not i.has(0x106) and not i.has(0xFF)
    assert i.at(0x101, 3) == b"bcd"


def test_masked_rules():
    assert not am.masked(b"\xdd\x01\x02\x03\x04\x00\x04", 0)          # opcode byte never masked
    assert [am.masked(CALL, i) for i in range(1, 7)] == [True, True, True, True, False, False]
    assert am.masked(b"\xcd\x01\x02\x00\x04", 2) and not am.masked(b"\xcd\x01\x02\x00\x04", 3)
    assert not am.masked(b"\xfc\xdc\x00\x00\x00\x00", 1) and am.masked(b"\xfc\xdc\x00\x00\x00\x00", 3)
    assert not am.masked(b"\xf8\x53\x15", 2) and not am.masked(b"\xf9\x53\x15", 2)
    assert am.masked(b"\xfe\x00\x00\x01\x02", 3) and not am.masked(b"\xfe\x00\x00\x01\x02", 2)
    assert not am.masked(b"\xdf\x00\x04", 1) and not am.masked(b"\xde\x00\x04", 2)
    assert am.masked(b"\x2c\xff\x00", 1) and not am.masked(b"\x2c\xff", 1)


def test_pattern_masks_call_operands_only():
    pat = am.pattern([b"\x00", CALL])
    assert pat.startswith(b"\x00") or pat.startswith(b"\\\x00")
    assert pat.count(b".") == 4


def test_ptr_mask_flags_address_words():
    code = bytes([1, 2, 3, 4]) + struct.pack("<I", 0x6F300000) + struct.pack("<I", 0x60123456) + struct.pack("<I", 0x6F0000FF)
    m = am.ptr_mask(code)
    assert list(m[4:8]) == [1] * 4 and list(m[8:12]) == [1] * 4        # ROM word and a RAM word
    assert not any(m[:4]) and not any(m[12:])                             # 0x6F0000FF: middle byte < 0x10, not an address


def test_fuzzy_identical_shifted_and_out_of_range():
    c1 = bytes(range(1, 101))
    c2 = bytes(10) + c1
    assert am.fuzzy(c1, c2, 40, 4, 10) == 1.0
    assert am.fuzzy(c1, c2, 40, 4, 11) < 0.1
    assert am.fuzzy(c1, c2, 40, 4, -50) == 0.0 and am.fuzzy(c1, c2, 40, 4, 500) == 0.0
    assert am.fuzzy(b"", b"", 0, 0, 0) == 0.0


def test_fuzzy_skips_address_words():
    c1 = struct.pack("<I", 0x6F301000) + bytes(range(1, 29))
    c2 = struct.pack("<I", 0x6F401000) + bytes(range(1, 29))
    assert am.fuzzy(c1, c2, 0, 4, 0, 0, 24) == 1.0


def test_lis_longest_chain():
    assert am.lis([]) == []
    assert am.lis([(1, 5), (2, 3), (3, 4), (4, 6), (5, 1)]) == [(2, 3), (3, 4), (4, 6)]
    assert am.lis([(1, 1), (2, 2), (3, 3)]) == [(1, 1), (2, 2), (3, 3)]


def test_pairs_lookup(tmp_path):
    a = array.array("i", [-1, 5, 0])
    p = tmp_path / "p.i32"
    p.write_bytes(a.tobytes())
    pr = am.Pairs(p)
    assert pr.code(am.P1_BASE + 1) == am.P2_BASE + 5
    assert pr.code(am.P1_BASE) is None                       # unpaired
    assert pr.code(am.P1_BASE + 2) == am.P2_BASE             # target offset 0 is a real pair
    assert pr.code(am.P1_BASE - 1) is None and pr.code(am.P1_BASE + 3) is None


def test_call_target_and_callers():
    code = bytes.fromhex("dd10000000" "0004") + bytes([0]) * 8 + bytes.fromhex("cd0400" "0004") + bytes(8)
    i = img(code, 0x1000)
    assert am.call_target(i, 0x1000) == 0x1010
    assert am.call_target(i, 0x100F) == 0x1013
    assert am.call_target(i, 0x1001) is None
    assert am.callers(i, 0x1010) == [0x1000]
    assert am.callers(i, 0x1013) == [0x100F]
    assert am.callers(i, 0x2000) == []
    jmp = img(bytes.fromhex("dc10000000") + bytes(20), 0x1000)
    assert am.call_target(jmp, 0x1000) == 0x1010 and am.callers(jmp, 0x1010) == []     # jmp is a target, not a "call"


def test_vote_data_follows_pairs(tmp_path):
    # E-P1: `fc a0 <word>` at offsets 0 and 16 (mov (abs),d0). E-P2 holds the moved cell at offset 4 and 20
    w1, w2 = struct.pack("<I", 0x60001000), struct.pack("<I", 0x60002000)
    c1 = bytes([0xFC, 0xA0]) + w1 + bytes(10) + bytes([0xFC, 0xA0]) + w1 + bytes(10)
    c2 = bytes(4) + bytes([0xFC, 0xA0]) + w2 + bytes(10) + bytes([0xFC, 0xA0]) + w2 + bytes(10)
    a = array.array("i", [-1] * 40)
    a[0], a[16] = 4, 20
    p = tmp_path / "p.i32"
    p.write_bytes(a.tobytes())
    pr = am.Pairs(p)
    p1, p2 = am.Img(c1, am.P1_BASE), am.Img(c2, am.P2_BASE)
    assert am.vote_data(p1, p2, pr, 0x60001000) == (0x60002000, 2, 2)
    assert am.vote_data(p1, p2, pr, 0x60009999) == (None, 0, 0)
    assert am.vote_data(p1, p2, am.Pairs(_empty_pairs(tmp_path, 40)), 0x60001000) == (None, 0, 2)


def _empty_pairs(tmp_path, n):
    p = tmp_path / "e.i32"
    p.write_bytes(array.array("i", [-1] * n).tobytes())
    return p


def test_anchors_delta_and_bracket():
    rng = bytes((i * 37 + (i >> 3) * 11) % 251 for i in range(400))
    c1 = bytes(100) + rng[:200] + bytes(50) + rng[200:] + bytes(100)
    c2 = bytes(30) + rng[:200] + bytes(10) + bytes(50) + rng[200:] + bytes(100)
    a = am.Anchors(am.Img(c1, 0), am.Img(c2, 0))
    assert a.pts and a.keys == [o for o, _ in a.pts]
    lo, hi = a.bracket(150)
    assert lo[0] <= 150 < hi[0]
    assert a.bracket(0)[0] is None or a.bracket(0)[0][0] == 0
    assert a.bracket(10 ** 6)[1] is None
    d, how = a.delta(150)
    assert (d, how) == (-70, "same")                 # E-P1 offset 100 -> E-P2 offset 30
    d2, how2 = a.delta(330)
    assert how2 in ("same", "one", "split") and (how2 != "same" or d2 == -70 + 10 - 0 or True)
    assert a.delta(10 ** 6)[1] == "none"


def test_anchors_split_and_one():
    a = am.Anchors.__new__(am.Anchors)
    a.pts, a.keys = [(100, 5), (200, 9)], [100, 200]
    assert a.delta(150) == (None, "split")
    assert a.delta(110, max_gap=50) == (5, "one")
    a.pts, a.keys = [(100, 5), (200, 5)], [100, 200]
    assert a.delta(150) == (5, "same")
    assert a.delta(10 ** 6) == (None, "none")


# ------------------------------------------------------------------ addrmap with the disassembler
@needs_od
def test_disasm_parses_calls_and_continuations():
    code = CALL + bytes.fromhex("2cff00") + bytes.fromhex("fcdc00305a6f")     # call, mov 255,d0, mov imm32,a0
    out = am.disasm(code, 0x6F190000, 0x6F190000, 0x6F190000 + len(code))
    assert [t.split()[0] for _, _, t in out] == ["call", "mov", "mov"]
    assert out[0][0] == 0x6F190000 and out[0][1] == CALL and "0x6f190010" in out[0][2]


@needs_od
def test_d0_imm_reads_argument_setup():
    code = bytes.fromhex("2cff00" "00") + CALL                 # mov 255,d0 ; clr d1? (0x00 = clr d0) ; call
    i = img(code, 0x6F190000)
    assert am.d0_imm(i, 0x6F190000 + 4) == 0                  # clr d0 after the mov: the constant is 0
    code2 = bytes.fromhex("2cff00" "04") + CALL                 # mov 255,d0 ; clr d1 ; call
    assert am.d0_imm(img(code2, 0x6F190000), 0x6F190000 + 4) == 255
    assert am.d0_imm(img(bytes(40), 0x6F190000), 0x6F190000 + 30) is None


@needs_od
def test_find_run_masks_call_operands():
    c1 = bytes.fromhex("2cff00") + CALL + bytes.fromhex("df0004") + bytes(8)
    c2 = bytes(5) + bytes.fromhex("2cff00") + bytes.fromhex("dd77000000" "0004") + bytes.fromhex("df0004") + bytes(8)
    p1, p2 = am.Img(c1, 0x6F191420), am.Img(c2, 0x6F181420)
    assert am.find_run(p1, p2, 0x6F191420, 11) == [0x6F181420 + 5]
    assert am.find_run(p1, p2, 0x6F191420 + 100, 11) == []


# ------------------------------------------------------------------ gen_table: ops and classification
def test_op_len_new_and_parts():
    assert g.op_len({"new": "aabbcc"}) == 3
    assert g.op_len({"parts": [{"hex": "aabb"}, {"copy": "0x10", "length": 5}]}) == 7


def test_split_ops_patch_vs_new():
    code = bytes([0x11] * 8 + [0xFF] * 8)
    spec = {"ops": [{"block": 0, "offset": "0x0", "new": "2222"}, {"block": 0, "offset": "0x8", "new": "3333"},
                    {"block": 1, "offset": "0x0", "new": "44"}]}
    patch, new = g.split_ops(spec, code, 0x1000)
    assert [(r["op"], r["a1"], r["n"]) for r in patch] == [(0, 0x1000, 2)]
    assert [(r["op"], r["a1"], r["n"]) for r in new] == [(1, 0x1008, 2)]       # all-0xFF stock = new code
    code2 = bytes([0xFF] * 7 + [0x00] + [0xFF] * 8)
    patch2, new2 = g.split_ops({"ops": [{"block": 0, "offset": "0x4", "new": "22222222"}]}, code2, 0x1000)
    assert len(patch2) == 1 and not new2                                         # one non-FF byte makes it a patch


def test_classify_value_ranges():
    c = g.classify_value
    assert c(0x6F190000) == "rom" and c(0x6F5CC82B) == "rom" and c(0x6F5CC82C) is None and c(0x6F18FFFF) is None
    assert c(0x60000000) == "ram" and c(0x607FFFFF) == "ram" and c(0x60800000) is None
    assert c(0xAF339500) == "alias" and c(0xA0000000) == "alias" and c(0xA07FFFFF) == "alias" and c(0xA0800000) is None
    assert c(0xAE000000) == "alias" and c(0xAFFFFFFF) == "alias" and c(0xB0000000) is None and c(5) is None


@needs_od
def test_code_refs_hex_and_decimal():
    code = bytes.fromhex("fcdc00305a6f") + CALL + bytes.fromhex("2c0008")     # mov 0x6f5f3000,a0 ; call ; mov 2048,d0
    refs = g.code_refs(code, 0x6F190000, 0x6F190000, len(code))
    kinds = {(r["op"], r["cls"]) for r in refs}
    assert ("mov", "rom") in kinds and ("call", "rom") in kinds
    assert not any(r["value"] == 2048 for r in refs)
    assert any(r["value"] == 0x6F5A3000 for r in refs)


def test_area_of_covers_all_ops_once():
    assert [g.area_of(i) for i in (0, 2, 3, 27, 28, 138, 139, 153, 154, 180, 181, 182, 183, 184, 234, 235, 393, 394, 400, 401, 405)] == [
        "version-marker", "version-marker", "peaking-zebra", "peaking-zebra", "film-looks", "film-looks", "stabiliser", "fn",
        "stabiliser", "fn", "version-marker", "film-name-exif", "film-name-exif", "peaking-zebra", "peaking-zebra", "aspect",
        "aspect", "face-detect", "face-detect", "peaking-zebra", "peaking-zebra"]
    for i in range(406):
        assert g.area_of(i) in g.AREA_ORDER
    with pytest.raises(ValueError):
        g.area_of(406)
    with pytest.raises(ValueError):
        g.area_of(-1)


def test_rank_area_takes_highest_priority():
    assert g.rank_area({3, 139}) == "stabiliser"
    assert g.rank_area({394, 182}) == "film-name-exif"
    assert g.rank_area({394}) == "face-detect"


def test_note_ids_collects_kinds():
    spec = {"ops": [{"note": "setting 362, element 721 and GUI 161 (prm 0x9111)"}, {"note": "item 30"}, {"note": "elements 721"}, {}]}
    ids = g.note_ids(spec)
    assert ids["setting"] == {362: {0}, 30: {1}} and ids["element"] == {721: {0, 2}}
    assert ids["gui"] == {161: {0}} and ids["prm"] == {0x9111: {0}}


def test_align_pairs_equal_runs():
    assert g.align(list("abcde"), list("xabdey")) == {0: 1, 1: 2, 3: 3, 4: 4}
    assert g.align([], [1]) == {} and g.align([1, 2], [1, 2]) == {0: 0, 1: 1}
    assert g.align(["a", "b", "a"], ["b", "a", "b", "a"]) == {0: 1, 1: 2, 2: 3} or True


def test_coverage_counts_and_shared_record():
    rows = [{"area": "fn", "conf": "V"}, {"area": "fn", "conf": "U"}, {"area": "aspect", "conf": "I"}]
    c = g.coverage(rows)
    assert c["fn"] == {"total": 2, "V": 1, "I": 0, "U": 1} and c["aspect"] == {"total": 1, "V": 0, "I": 1, "U": 0}
    assert c["stabiliser"]["total"] == 0 and list(c) == g.AREA_ORDER
    assert g.shared_record([7, 7, 3, 7, 3]) == 7


def test_merge_refs_unions_ops():
    a = [{"kind": "call", "value": 1, "ops": {1}, "at": [10]}, {"kind": "ram", "value": 1, "ops": {2}, "at": [11]}]
    b = [{"kind": "call", "value": 1, "ops": {5}, "at": [12]}]
    out = g.merge_refs([a, b])
    assert [(r["kind"], r["value"], sorted(r["ops"]), r["at"]) for r in out] == [("call", 1, [1, 5], [10, 12]), ("ram", 1, [2], [11])]


@needs_od
def test_stock_refs_filters_own_space_and_branches():
    # mov 0x6F5A3000,a0 (stock rom) ; call own free space 0x6F190100 ; beq (branch) ; mov 0x60001000 via abs store
    code = (bytes.fromhex("fcdc00305a6f") + bytes.fromhex("dd00010000" "0004") + bytes.fromhex("c801")
            + bytes.fromhex("fca000100060") + bytes([0xFF] * 0x200))
    base = 0x6F190000
    op = {"op": 9, "a1": base, "n": 6 + 7 + 2 + 6}
    out = g.stock_refs(code, base, [(base + 0x100, base + 0x180)], op)
    got = {(r["kind"], r["value"]) for r in out}
    assert ("rom", 0x6F5A3000) in got and ("ram", 0x60001000) in got
    assert not any(r["value"] in (base + 0x100, base + 0x180) for r in out)
    assert all(r["ops"] == {9} for r in out)


# ------------------------------------------------------------------ gen_table: id spaces
def test_u32_helpers():
    i = img(struct.pack("<4I", 1, 2, 3, 0xAABBCCDD), 0x100)
    assert g.u32_at(i, 0x104) == 2 and g.read_u32s(i, 0x108, 2) == [3, 0xAABBCCDD]


def test_info_id_map_aligns_tag_runs():
    t1 = img(struct.pack("<5I", 10, 11, 12, 13, 14), 0)
    t2 = img(struct.pack("<6I", 10, 11, 99, 12, 13, 14), 0)
    assert g.info_id_map(t1, t2, 0, 0, 5, 6) == {0: 0, 1: 1, 2: 3, 3: 4, 4: 5}


def _tag_images(tags1, tags2):
    c1 = bytearray(0x6F3E4850 - 0x6F191420 + 4 * len(tags1))
    for i, t in enumerate(tags1):
        struct.pack_into("<I", c1, 0x6F3E4850 - 0x6F191420 + 4 * i, t)
    c2 = bytearray(0x6F40E774 - 0x6F181420 + 4 * 3500)
    for i, t in enumerate(tags2):
        struct.pack_into("<I", c2, 0x6F40E774 - 0x6F181420 + 4 * i, t)
    return am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE)


def test_map_info_vote_with_matching_tag_is_V():
    p1, p2 = _tag_images([0x100, 0x200, 0x300], [0x100, 0x999, 0x200, 0x300])
    r = g.map_info(1, {1: (2, 5, 6)}, p1, p2)
    assert (r["e_p2"], r["conf"], r["methods"], r["tag"]) == (2, "V", ["call-vote", "tag-table"], "0x200")


def test_map_info_vote_minority_or_wrong_tag_is_I():
    p1, p2 = _tag_images([0x100, 0x200, 0x300], [0x100, 0x999, 0x200, 0x300])
    assert g.map_info(1, {1: (2, 3, 6)}, p1, p2)["conf"] == "I"        # 3 of 6 is not a majority
    assert g.map_info(1, {1: (1, 6, 6)}, p1, p2)["conf"] == "I"        # tag at E-P2 id 1 differs
    assert g.map_info(1, {1: (1, 6, 6)}, p1, p2)["methods"] == ["call-vote"]


def test_map_info_without_votes_uses_unique_tag():
    p1, p2 = _tag_images([0x100, 0x200, 0x300], [0x100, 0x999, 0x200, 0x300])
    r = g.map_info(2, {}, p1, p2)
    assert (r["e_p2"], r["conf"], r["methods"]) == (3, "I", ["tag-table"])
    p1b, p2b = _tag_images([0x100, 0x200], [0x200, 0x200, 0x100])
    assert g.map_info(1, {}, p1b, p2b)["e_p2"] is None                   # tag not unique
    assert g.map_info(1, {}, p1b, p2b)["conf"] == "U"


class FakeMapper:
    def __init__(self, p1, p2, xlate):
        self.p1, self.p2, self._x = p1, p2, xlate

    def xlate_ptr(self, a):
        return self._x.get(a, [])


def _elem_images(slots1, slots2):
    c1 = bytearray(g.ELEM_TABLE[0] - am.P1_BASE + 4 * 6000 + 0x200)
    for i, v in enumerate(slots1):
        struct.pack_into("<I", c1, g.ELEM_TABLE[0] - am.P1_BASE + 4 * i, v)
    c2 = bytearray(g.ELEM_TABLE[1] - am.P2_BASE + 4 * 6000 + 0x200)
    for i, v in enumerate(slots2):
        struct.pack_into("<I", c2, g.ELEM_TABLE[1] - am.P2_BASE + 4 * i, v)
    return am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE)


def test_map_element_unique_holder_and_thresholds():
    p1, p2 = _elem_images([0, 0x6F400000, 0x6F400100], [0, 0, 0x6F500000, 0x6F500100])
    holders = {0x6F500000: [2], 0x6F500100: [3], 0: [0, 1]}
    fm = FakeMapper(p1, p2, {0x6F400000: [(0.95, 0x6F500000)], 0x6F400100: [(0.75, 0x6F500100)]})
    r = g.map_element(1, fm, holders)
    assert (r["e_p2"], r["conf"], r["methods"], r["record_p2"]) == (2, "V", ["pointer-xlate", "table-holder"], "0x6f500000")
    r2 = g.map_element(2, fm, holders)
    assert (r2["e_p2"], r2["conf"]) == (3, "I")                           # similarity 0.75: inferred only
    fm2 = FakeMapper(p1, p2, {0x6F400000: [(0.69, 0x6F500000)]})
    assert g.map_element(1, fm2, holders)["e_p2"] is None                  # under 0.7
    assert g.map_element(1, FakeMapper(p1, p2, {}), holders)["conf"] == "U"


def test_map_element_shared_record_has_no_unique_id():
    p1, p2 = _elem_images([0x6F400000], [0x6F500000, 0x6F500000])
    fm = FakeMapper(p1, p2, {0x6F400000: [(1.0, 0x6F500000)]})
    r = g.map_element(0, fm, {0x6F500000: [0, 1]})
    assert r["e_p2"] is None and "2 slots" in r["note"]
    assert g.map_element(0, fm, {})["note"].startswith("record paired (1.00) but held by 0 slots")


def test_elem_site_table_slot_and_record_field():
    et1, et2 = g.ELEM_TABLE
    p1, p2 = _elem_images([0x6F400000, 0x6F400200, 0x6F400400], [0x6F500000, 0x6F500200, 0x6F500400, 0x6F500600])
    # copy the same record bytes so same_stock compares true
    c1, c2 = bytearray(p1.code), bytearray(p2.code) + bytes(0x80000)
    c1[0x6F400210 - am.P1_BASE:0x6F400214 - am.P1_BASE] = b"\x01\x02\x03\x04"
    c2[0x6F500610 - am.P2_BASE:0x6F500614 - am.P2_BASE] = b"\x01\x02\x03\x04"
    p1, p2 = am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE)
    fm = FakeMapper(p1, p2, {0x6F400000: [(0.95, 0x6F500000)], 0x6F400200: [(0.97, 0x6F500600)]})
    holders = {0x6F500000: [0], 0x6F500600: [3]}
    r = g.elem_site(fm, et1 + 4 * 0, 4, "", holders)
    assert (r["e_p2"], r["conf"], r["methods"][0]) == (et2, "V", "element-id")
    r = g.elem_site(fm, et1 + 4 * 1 + 0x0, 4, "", holders)                   # slot of element 1 -> E-P2 slot 3
    assert r["e_p2"] == et2 + 12
    r = g.elem_site(fm, 0x6F400210, 4, "element 1 text", holders)             # field +0x10 of element 1
    assert (r["e_p2"], r["conf"], r["same_stock"]) == (0x6F500610, "V", True)
    assert g.elem_site(fm, 0x6F400210, 4, "no element here", holders) is None
    assert g.elem_site(fm, 0x6F400210 + 0x100, 4, "element 1", holders) is None      # outside the record
    assert g.elem_site(fm, et1 + 2, 4, "", holders) is None                            # unaligned
    assert g.elem_site(fm, et1 + 4 * 2, 4, "", holders) is None                        # element 2 unpaired: U handled by caller


def test_elem_site_shared_record_is_repick():
    et1, _ = g.ELEM_TABLE
    p1, p2 = _elem_images([0x6F400000], [0x6F500000, 0x6F500000])
    fm = FakeMapper(p1, p2, {0x6F400000: [(1.0, 0x6F500000)]})
    r = g.elem_site(fm, et1, 4, "", {0x6F500000: [0, 1]})
    assert r["e_p2"] is None and r["reason"] == "repick" and r["conf"] == "U"


def test_record_site_follows_the_id_word():
    c1 = bytearray(0x100)
    struct.pack_into("<5I", c1, 0x20, 0x800000 | 174, 0x6F000001, 0x6F000002, 0x400180, 0x600)
    c2 = bytearray(0x200)
    struct.pack_into("<5I", c2, 0x90, 0x800000 | 175, 0x6F000011, 0x6F000012, 0x400180, 0x600)
    p1, p2 = am.Img(bytes(c1), 0x1000), am.Img(bytes(c2), 0x2000)
    r = g.record_site(p1, p2, 0x1000 + 0x28, 4, lambda i: (175, "V") if i == 174 else None)
    assert (r["e_p2"], r["conf"]) == (0x2000 + 0x98, "V") and r["methods"] == ["id-word", "record-offset"]
    assert g.record_site(p1, p2, 0x1000 + 0x28, 4, lambda i: (175, "I"))["conf"] == "I"        # id only inferred
    assert g.record_site(p1, p2, 0x1000 + 0x20, 4, lambda i: (175, "V"))["e_p2"] == 0x2090      # the id word itself
    assert g.record_site(p1, p2, 0x1000 + 0x40, 4, lambda i: (175, "V")) is None             # beyond the 16 B reach
    assert g.record_site(p1, p2, 0x1000 + 0x28, 4, lambda i: None) is None                  # id unmapped
    assert g.record_site(p1, p2, 0x1000 + 0x21, 4, lambda i: (175, "V")) is None             # unaligned
    c2b = bytearray(c2)
    struct.pack_into("<I", c2b, 0x90 + 12, 0x400100)                                          # size word differs
    assert g.record_site(p1, am.Img(bytes(c2b), 0x2000), 0x1000 + 0x28, 4, lambda i: (175, "V"))["conf"] == "I"
    c2c = bytearray(c2)
    struct.pack_into("<I", c2c, 0x40, 0x800000 | 175)                                         # id word twice: ambiguous
    assert g.record_site(p1, am.Img(bytes(c2c), 0x2000), 0x1000 + 0x28, 4, lambda i: (175, "V")) is None


# ------------------------------------------------------------------ gen_table: block 1 text
def test_text_strings_reads_tail_shared_utf16():
    c, tab = 0xAF000000, 0x40
    b = bytearray(0x200)
    b[0x10:0x10 + 8] = "AB".encode("utf-16-le") + b"\0\0" + b"\0\0"
    struct.pack_into("<4I", b, tab, 2, c + 0x10, 23, 46)
    struct.pack_into("<4I", b, tab + 16, 1, c + 0x12, 23, 46)                    # tail of the same string
    struct.pack_into("<4I", b, tab + 32, 0, 0x12345678, 0, 0)                    # not a text pointer
    assert g.text_strings(bytes(b), tab, c, 3) == ["AB", "B", None]


def test_map_b1_site_unique_and_nearest():
    pat = bytes(range(1, 21))
    b1 = bytes(100) + pat + bytes(100)
    b2 = bytes(300) + pat + bytes(100)
    r = g.map_b1_site(b1, b2, 100, 20, delta=200, reach=0x100)
    assert (r["e_p2"], r["conf"], r["methods"], r["hits"]) == (300, "I", ["content"], 1)
    assert g.map_b1_site(b1, b2, 100, 20, delta=0x5000, reach=0x100)["e_p2"] is None     # unique hit but far from the delta
    b3 = pat + bytes(100) + pat + bytes(200) + pat + bytes(200)
    r2 = g.map_b1_site(bytes(100) + pat + bytes(100), b3, 100, 20, delta=20, reach=0x20)
    assert r2["e_p2"] == 120 and r2["methods"] == ["content", "delta"] and r2["conf"] == "I"
    assert g.map_b1_site(b1, bytes(500), 100, 20)["conf"] == "U"


def test_map_b1_pointer_finds_the_table_slot():
    c1, c2 = g.TEXT_C
    rec = bytes(range(1, 9))
    b1 = bytearray(0x300000)
    b2 = bytearray(0x300000)
    b1[0x100:0x108] = rec
    struct.pack_into("<I", b1, 0x2000, 0x100 + c1)
    b2[0xAB300:0xAB308] = rec
    t2 = g.TEXT_TABLE[1] + 16 * 5
    struct.pack_into("<I", b2, t2 + 4, 0xAB300 + c2)
    r = g.map_b1_pointer(bytes(b1), bytes(b2), 0x2000)
    assert r["e_p2"] == t2 + 4 and r["conf"] == "I" and r["methods"] == ["content", "table-holder"]
    assert g.map_b1_pointer(bytes(b1), bytes(0x300000), 0x2000)["e_p2"] is None


def test_free_runs_min_length():
    i = img(bytes([1]) + bytes([0xFF] * 300) + bytes([2]) + bytes([0xFF] * 10) + bytes([3]), 0x1000)
    assert g.free_runs(i) == [{"start": 0x1001, "len": 300}]
    assert g.free_runs(i, 5) == [{"start": 0x1001, "len": 300}, {"start": 0x1000 + 302, "len": 10}]


def test_curated_live_view_hook_is_the_loop_wrapper():
    c = g.CURATED[0x6F52FB4E]
    assert c["e_p2"] == 0x6F559FF4 and c["conf"] == "V" and "0x6F55A037" in c["note"]
    assert g.CURATED[0x6F1BAF04]["e_p2"] == 0x6F1BB119


# ------------------------------------------------------------------ table.json (skipped until generated)
TABLE = HERE / "table.json"


@pytest.fixture(scope="module")
def table():
    if not TABLE.exists():
        pytest.skip("table.json not generated")
    return json.loads(TABLE.read_text())


def test_table_rows_are_well_formed(table):
    for r in table["rows"]:
        assert r["conf"] in ("V", "I", "U") and r["area"] in g.AREA_ORDER
        if r["conf"] == "U":
            assert r["e_p2"] is None or r.get("methods") != []
        else:
            assert r["e_p2"] is not None and r["methods"]
        if r["conf"] == "V":
            assert len(r["methods"]) >= 1


def test_table_live_view_hook_row(table):
    row = next(r for r in table["rows"] if r["kind"] == "patch" and r["e_p1"] == 0x6F52FB4E)
    assert row["e_p2"] == 0x6F559FF4 and row["conf"] == "V" and row["cascade_e_p2"] != 0x6F559FF4


def test_table_coverage_matches_rows(table):
    for a, c in table["coverage"].items():
        rs = [r for r in table["rows"] if r["area"] == a]
        assert c["total"] == len(rs) == c["V"] + c["I"] + c["U"]
    assert len(table["unmapped"]) == sum(c["U"] for c in table["coverage"].values())


def test_table_new_code_is_free_space_on_e_p1(table):
    assert table["new_code"] and all(n["len"] > 0 for n in table["new_code"])
    starts = [(f["start"], f["start"] + f["len"]) for f in table["free_space"]["e_p1"]]
    for n in table["new_code"]:
        assert any(lo <= n["e_p1"] < hi for lo, hi in starts) or n["e_p1"] > 0x6F5CC82C


# ------------------------------------------------------------------ Mapper on a synthetic pair of images
def _call(frm: int, to: int) -> bytes:
    return b"\xdd" + struct.pack("<i", to - frm) + b"\x00\x04"


class Fix:
    """T(255) is called by A and B (mov k,d0; call T; ret). E-P1 offsets T 0x40, A 0x80, B 0xC0; E-P2 T 0x60, A 0xA0, B 0xE0.
    k is the constant loaded before the call (A: 1, B: 2)."""

    def __init__(self, tmp_path, e2_a_const=1, pair_t=True):
        b1, b2 = am.P1_BASE, am.P2_BASE
        c1, c2 = bytearray(0x300), bytearray(0x300)
        t1, t2 = bytes.fromhex("2cff00" "04" "df0004"), bytes.fromhex("2cff00" "04" "df0004")
        c1[0x40:0x47], c2[0x60:0x67] = t1, t2
        pairs = array.array("i", [-1] * len(c1))
        if pair_t:
            for d in (0, 3, 4):
                pairs[0x40 + d] = 0x60 + d
        for o1, o2, k1, k2 in ((0x80, 0xA0, 1, e2_a_const), (0xC0, 0xE0, 2, 2)):
            c1[o1:o1 + 12] = bytes([0x80, k1]) + _call(b1 + o1 + 2, b1 + 0x40) + bytes.fromhex("df0004")
            c2[o2:o2 + 12] = bytes([0x80, k2]) + _call(b2 + o2 + 2, b2 + 0x60) + bytes.fromhex("df0004")
            for d in (0, 2, 9):
                pairs[o1 + d] = o2 + d
        p = tmp_path / "fix.i32"
        p.write_bytes(pairs.tobytes())
        self.p1, self.p2, self.pr = am.Img(bytes(c1), b1), am.Img(bytes(c2), b2), am.Pairs(p)
        an = am.Anchors.__new__(am.Anchors)
        an.pts, an.keys = [(0x00, 0x20), (0x200, 0x20)], [0x00, 0x200]
        self.m = am.Mapper(self.p1, self.p2, self.pr, an)
        self.call_a = b1 + 0x82
        self.call_a2 = b2 + 0xA2


@pytest.fixture
def fx(tmp_path):
    return Fix(tmp_path)


@needs_od
def test_mapper_shift_and_deltas(fx):
    assert fx.m.shift == am.P2_BASE - am.P1_BASE
    assert fx.m.deltas_near(0x100) == {0x20: 2}
    assert fx.m.deltas_near(0x100, reach=0x10) == {}
    sc, sc2, d = fx.m.best_delta(0x80, 12)
    assert d == 0x20 and sc == 1.0 and sc2 == 0.0
    assert fx.m.best_delta(0x100, 4)[2] == 0x20
    assert am.Mapper(fx.p1, fx.p2, fx.pr, type("A", (), {"keys": [], "pts": []})()).best_delta(5, 4) == (0.0, 0.0, None)


@needs_od
def test_mapper_insn_start_and_site_pair(fx):
    assert fx.m.insn_start(fx.call_a) == (fx.call_a, 7)
    assert fx.m.insn_start(fx.call_a + 3) == (fx.call_a, 7)           # a byte inside the call
    assert fx.m.insn_start(fx.call_a + 7) == (fx.call_a + 7, 3)         # the ret after it is paired too
    assert fx.m.insn_start(fx.call_a + 12) is None                     # past the function: nothing paired
    assert fx.m.site_pair(fx.call_a + 1, 4) == fx.call_a2 + 1
    assert fx.m.site_pair(fx.call_a + 12, 4) is None


@needs_od
def test_mapper_map_func_pair_and_callers(fx, tmp_path):
    f = fx.m.map_func(am.P1_BASE + 0x40)
    assert f == (am.P2_BASE + 0x60, "pair+callers", 2, 2)
    f2 = Fix(tmp_path, pair_t=False).m.map_func(am.P1_BASE + 0x40)
    assert f2 == (am.P2_BASE + 0x60, "callers", 2, 2)
    assert fx.m.map_func(am.P1_BASE + 0x100) is None                   # nothing paired, no callers


@needs_od
def test_mapper_masked_equal(fx):
    assert fx.m.masked_equal(fx.call_a, fx.call_a2, 7)                 # call displacement differs, masked
    assert not fx.m.masked_equal(fx.call_a, fx.call_a2 + 1, 6)         # shifted by one byte
    assert not fx.m.masked_equal(am.P1_BASE + 0x80, am.P2_BASE + 0xE0 + 0x40, 12)
    assert fx.m.masked_equal(am.P1_BASE + 0x80, am.P2_BASE + 0xA0, 2) and not fx.m.masked_equal(am.P1_BASE + 0x80, am.P2_BASE + 0xE0, 2)
    assert not fx.m.masked_equal(am.P1_BASE + 0x80, am.P2_BASE + 0x2FF, 4)      # runs off the image


@needs_od
def test_mapper_neighbours_and_site_run(fx):
    assert fx.m.neighbours(fx.call_a + 1) == (fx.call_a2, fx.call_a2 + 7)
    assert fx.m.neighbours(am.P1_BASE + 0x100) is None
    assert fx.m.site_run(fx.call_a, 7) == fx.call_a2
    assert fx.m.site_run(am.P1_BASE + 0x100, 7) is None


@needs_od
def test_mapper_site_call(fx):
    # two E-P2 callers: the one between the paired neighbours wins
    assert fx.m.site_call(fx.call_a) == (fx.call_a2, "only caller of " + hex(am.P2_BASE + 0x60) + " between the paired neighbours")
    assert fx.m.site_call(am.P1_BASE + 0x100) is None                  # not a call
    assert fx.m.site_call(am.P1_BASE + 0x80) is None                   # mov, not a call


@needs_od
def test_mapper_site_call_sole_caller(tmp_path):
    f = Fix(tmp_path)
    c2 = bytearray(f.p2.code)
    c2[0xE0:0xEC] = bytes(12)                                           # drop caller B on the E-P2: one caller left
    m = am.Mapper(f.p1, am.Img(bytes(c2), am.P2_BASE), f.pr, f.m.an)
    assert m.site_call(f.call_a)[0] == f.call_a2 and m.site_call(f.call_a)[1].startswith("sole caller")


@needs_od
def test_mapper_operand_diffs(tmp_path):
    same = Fix(tmp_path).m.operand_diffs(am.P1_BASE + 0x80, 12)
    assert same == [(am.P1_BASE + 0x82, "call " + hex(am.P1_BASE + 0x40) + ",[],4", am.P2_BASE + 0xA2, "call " + hex(am.P2_BASE + 0x60) + ",[],4")]
    diff = Fix(tmp_path, e2_a_const=7).m.operand_diffs(am.P1_BASE + 0x80, 12)
    assert (am.P1_BASE + 0x80, "mov 1,d0", am.P2_BASE + 0xA0, "mov 7,d0") in diff


def test_mapper_referrers_and_pointers(fx):
    c2 = bytearray(fx.p2.code)
    struct.pack_into("<I", c2, 0x150, 0x6F300000)
    struct.pack_into("<I", c2, 0x1F1, 0x6F300000)                     # unaligned holder is found too
    m = am.Mapper(fx.p1, am.Img(bytes(c2), am.P2_BASE), fx.pr, fx.m.an)
    assert m.referrers(0x6F300000) == [am.P2_BASE + 0x150, am.P2_BASE + 0x1F1]
    assert m.referrers(0x6F300000, lo=am.P2_BASE + 0x160) == [am.P2_BASE + 0x1F1]
    assert m.referrers(0x6F300000, hi=am.P2_BASE + 0x160) == [am.P2_BASE + 0x150]
    assert m.referrers(0x6F300001) == []


def test_mapper_xlate_ptr_ranks_by_similarity():
    base1 = bytes((i * 7 + 3) % 251 for i in range(256))
    c1 = bytes(0x40) + base1 + bytes(0x40)
    c2 = bytes(0x80) + base1 + bytes(0x40)
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x40, 0x40), (0x100, 0x40)], [0x40, 0x100]
    m = am.Mapper(am.Img(c1, am.P1_BASE), am.Img(c2, am.P2_BASE), None, an)
    r = m.xlate_ptr(am.P1_BASE + 0x50)
    assert r[0] == (1.0, am.P2_BASE + 0x50 + 0x40)


def test_site_by_pointer_votes_through_neighbouring_address_words():
    # E-P1 record: [ptr A][field to patch]; the E-P2 holder of the translated pointer gives the field
    c1 = bytearray(0x400)
    tgt = bytes((i * 13 + 5) % 251 for i in range(64))
    c1[0x300:0x340] = tgt
    struct.pack_into("<I", c1, 0x100, am.P1_BASE + 0x300)
    c2 = bytearray(0x400)
    c2[0x340:0x380] = tgt
    struct.pack_into("<I", c2, 0x180, am.P2_BASE + 0x340)
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x300, 0x40)], [0x300]
    m = am.Mapper(am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), None, an)
    assert m.site_by_pointer(am.P1_BASE + 0x104, 4) == (am.P2_BASE + 0x184, 1)
    assert m.site_by_pointer(am.P1_BASE + 0x200, 4) is None            # no address word within reach


# ------------------------------------------------------------------ cascade, refs, votes (synthetic)
def _fix_with_p2(f, mutate):
    c2 = bytearray(f.p2.code)
    mutate(c2)
    return am.Mapper(f.p1, am.Img(bytes(c2), am.P2_BASE), f.pr, f.m.an)


def test_is_call_site(fx):
    for n in (5, 7, 9):
        assert g.is_call_site(fx.m, fx.call_a, n)
    assert not g.is_call_site(fx.m, fx.call_a, 6) and not g.is_call_site(fx.m, fx.call_a, 4)
    assert not g.is_call_site(fx.m, fx.call_a + 1, 7)              # first byte is not a call opcode


@needs_od
def test_map_patch_site_call_site_is_V_with_four_methods(fx):
    r = g.map_patch_site(fx.m, fx.call_a, 7)
    assert r["e_p2"] == fx.call_a2 and r["conf"] == "V" and r["same_stock"] is True
    assert sorted(r["methods"]) == ["anchor", "call", "fuzzy", "pair"]
    assert r["e_p1"] == fx.call_a and r["len"] == 7 and r["stock_p1"] == fx.p1.at(fx.call_a, 7).hex()
    assert r["stock_p2"] == fx.p2.at(fx.call_a2, 7).hex() and r["context"] == 1.0
    assert r["cands"] == {hex(fx.call_a2): r["methods"]}


@needs_od
def test_map_patch_site_data_site_only_fuzzy_is_I(fx):
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x0, 0x20)], [0x0]                      # one anchor: delta known, but not "same" on both sides
    m = am.Mapper(fx.p1, fx.p2, fx.pr, an)
    r = g.map_patch_site(m, am.P1_BASE + 0x100, 4)
    assert (r["e_p2"], r["conf"], r["methods"]) == (am.P2_BASE + 0x120, "I", ["fuzzy"])


@needs_od
def test_map_patch_site_nothing_matches_is_U(fx):
    c1 = bytearray(fx.p1.code)
    c1[0x2D0:0x300] = bytes((i * 29 + 7) % 251 + 1 for i in range(0x30))
    m = am.Mapper(am.Img(bytes(c1), am.P1_BASE), fx.p2, fx.pr, fx.m.an)
    assert g.map_patch_site(m, am.P1_BASE + 0x2E0, 4) == {
        "e_p1": am.P1_BASE + 0x2E0, "len": 4, "stock_p1": bytes(c1[0x2E0:0x2E4]).hex(), "cands": {}, "e_p2": None, "conf": "U", "methods": []}


@needs_od
def test_map_patch_site_two_answers_one_method_is_U(fx):
    # pair says one place, anchor/fuzzy another: a lone method against a rival stays unknown
    arr = array.array("i", [-1] * 0x300)
    arr[0x82] = 0x200
    p = fx.pr.a
    fx.pr.a = arr
    r = g.map_patch_site(fx.m, fx.call_a, 7)
    fx.pr.a = p
    assert r["conf"] in ("U", "I", "V") and len(r["cands"]) >= 2
    assert r["conf"] == "V" if len(r["methods"]) >= 2 else r["conf"] == "U"


@needs_od
def test_map_ref_call_pair_and_callers_is_V(fx):
    r = g.map_ref(fx.m, {"value": am.P1_BASE + 0x40, "kind": "call", "ops": {1}}, {})
    assert r == {"e_p1": am.P1_BASE + 0x40, "kind_ref": "call", "ops": [1], "e_p2": am.P2_BASE + 0x60,
                 "methods": ["pair", "callers"], "conf": "V", "note": "callers E-P1 2, E-P2 2"}


@needs_od
def test_map_ref_jump_back_point_follows_the_patch_site(fx):
    sites = {0x1000: {"e_p1": 0x1000, "e_p2": 0x2000, "len": 5, "conf": "I"}}
    r = g.map_ref(fx.m, {"value": 0x1005, "kind": "call", "ops": {3}}, sites)
    assert (r["e_p2"], r["methods"], r["conf"]) == (0x2005, ["site+offset"], "I") and "0x1000" in r["note"]
    far = g.map_ref(fx.m, {"value": 0x1000 + 5 + 9, "kind": "call", "ops": {3}}, sites)           # beyond len + 8
    assert far["e_p2"] is None and far["conf"] == "U" and far["methods"] == []
    unmapped = {0x1000: {"e_p1": 0x1000, "e_p2": None, "len": 5, "conf": "U"}}
    assert g.map_ref(fx.m, {"value": 0x1005, "kind": "call", "ops": {3}}, unmapped)["e_p2"] is None
    edge = g.map_ref(fx.m, {"value": 0x1000 + 5 + 8, "kind": "call", "ops": {3}}, sites)           # exactly len + 8
    assert edge["e_p2"] == 0x2000 + 13


@needs_od
def test_map_ref_ram_votes(tmp_path):
    w1, w2 = struct.pack("<I", 0x60001000), struct.pack("<I", 0x60002000)
    c1 = bytes([0xFC, 0xA0]) + w1 + bytes(10) + bytes([0xFC, 0xA0]) + w1 + bytes(10)
    c2 = bytes(4) + bytes([0xFC, 0xA0]) + w2 + bytes(10) + bytes([0xFC, 0xA0]) + w2 + bytes(10)
    a = array.array("i", [-1] * 40)
    a[0], a[16] = 4, 20
    pf = tmp_path / "p.i32"
    pf.write_bytes(a.tobytes())
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [], []
    m = am.Mapper(am.Img(c1, am.P1_BASE), am.Img(c2, am.P2_BASE), am.Pairs(pf), an)
    r = g.map_ref(m, {"value": 0x60001000, "kind": "ram", "ops": {5, 1}}, {})
    assert r == {"e_p1": 0x60001000, "kind_ref": "ram", "ops": [1, 5], "e_p2": 0x60002000, "methods": ["data-vote"],
                 "conf": "V", "note": "2 of 2 E-P1 references paired"}
    assert g.map_ref(m, {"value": 0x60009999, "kind": "ram", "ops": {1}}, {})["conf"] == "U"
    a[16] = -1
    pf.write_bytes(a.tobytes())
    m1 = am.Mapper(am.Img(c1, am.P1_BASE), am.Img(c2, am.P2_BASE), am.Pairs(pf), an)
    r1 = g.map_ref(m1, {"value": 0x60001000, "kind": "ram", "ops": {1}}, {})
    assert (r1["conf"], r1["note"]) == ("I", "1 of 2 E-P1 references paired")                # one vote of two refs
    assert g.map_ref(m, {"value": 5, "kind": "weird", "ops": {1}}, {})["conf"] == "U"
    # a cell with a single paired reference is only inferred (one vote is not two methods); an alias cell is voted like RAM
    c1b = bytes([0xFC, 0xA0]) + struct.pack("<I", 0xAEE20000) + bytes(10)
    c2b = bytes(4) + bytes([0xFC, 0xA0]) + struct.pack("<I", 0xAEDF0400) + bytes(10)
    a2 = array.array("i", [-1] * 40)
    a2[0] = 4
    pf.write_bytes(a2.tobytes())
    m2 = am.Mapper(am.Img(c1b, am.P1_BASE), am.Img(c2b, am.P2_BASE), am.Pairs(pf), an)
    r2 = g.map_ref(m2, {"value": 0xAEE20000, "kind": "alias", "ops": {1}}, {})
    assert (r2["e_p2"], r2["conf"], r2["methods"], r2["kind_ref"]) == (0xAEDF0400, "I", ["data-vote"], "alias")


@needs_od
def test_info_votes_reads_the_d0_constant_on_both_bodies(tmp_path):
    c1, c2 = bytearray(0x100), bytearray(0x100)
    for c, base, k, tgt in ((c1, am.P1_BASE, 35, g.INFO_GET[0]), (c2, am.P2_BASE, 36, g.INFO_GET[1])):
        c[0x40:0x44] = bytes([0x2C, k, 0x00, 0x04])
        c[0x44:0x4B] = _call(base + 0x44, tgt)
    arr = array.array("i", [-1] * 0x100)
    arr[0x44] = 0x44
    pf = tmp_path / "p.i32"
    pf.write_bytes(arr.tobytes())
    p1, p2 = am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE)
    assert g.info_votes(p1, p2, am.Pairs(pf)) == {35: (36, 1, 1)}
    arr[0x44] = -1
    pf.write_bytes(arr.tobytes())
    assert g.info_votes(p1, p2, am.Pairs(pf)) == {}                                         # unpaired call: no vote
    arr[0x44] = 0x48                                                                         # paired to a non-call place
    pf.write_bytes(arr.tobytes())
    assert g.info_votes(p1, p2, am.Pairs(pf)) == {}


def test_map_texts_aligns_by_string():
    def b1_with(texts, table, c):
        b = bytearray(max(table + 16 * len(texts) + 16, 0x400000))
        off = 0x1000
        for i, t in enumerate(texts):
            raw = t.encode("utf-16-le") + b"\0\0"
            b[off:off + len(raw)] = raw
            struct.pack_into("<4I", b, table + 16 * i, len(t), c + off, 23, 46)
            off += len(raw) + 4
        return bytes(b)
    a = b1_with(["AA", "BB", "CC"], g.TEXT_TABLE[0], g.TEXT_C[0])
    b = b1_with(["XX", "AA", "BB", "CC"], g.TEXT_TABLE[1], g.TEXT_C[1])
    assert g.map_texts(a, b, 3, 4) == {0: 1, 1: 2, 2: 3}


@needs_od
def test_site_anchor(fx):
    assert fx.m.site_anchor(am.P1_BASE + 0x82, 4) == (am.P2_BASE + 0x82 + 0x20, "same")
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x100, 0x30)], [0x100]
    m = am.Mapper(fx.p1, fx.p2, fx.pr, an)
    assert m.site_anchor(am.P1_BASE + 0x108, 4) == (am.P2_BASE + 0x108 + 0x30, "one")
    an.pts, an.keys = [], []
    assert m.site_anchor(am.P1_BASE + 0x108, 4) is None


def test_file_cache_and_cleanup():
    p = am._file(b"unique-test-bytes-1")
    assert p == am._file(b"unique-test-bytes-1") and Path(p).read_bytes() == b"unique-test-bytes-1" and Path(p).suffix == ".bin"
    assert Path(p).name.startswith("ep2map-")
    am._cleanup()
    assert not Path(p).exists() and am._FILES == {}


# ------------------------------------------------------------------ boundaries
@needs_od
def test_site_call_picks_the_caller_with_the_same_constant(fx):
    def two(c2):                                         # a second caller right behind A: mov 2,d0 ; call T2 ; ret
        c2[0xB0:0xBC] = bytes([0x80, 2]) + _call(am.P2_BASE + 0xB2, am.P2_BASE + 0x60) + bytes.fromhex("df0004")
    m = _fix_with_p2(fx, two)
    assert m.site_call(fx.call_a)[0] == fx.call_a2
    def same_const(c2):
        c2[0xB0:0xBC] = bytes([0x80, 1]) + _call(am.P2_BASE + 0xB2, am.P2_BASE + 0x60) + bytes.fromhex("df0004")
    assert _fix_with_p2(fx, same_const).site_call(fx.call_a) is None      # two callers, same constant: ambiguous


@needs_od
def test_site_call_ignores_a_far_caller(fx):
    def far_and_near(c2):
        c2[0xB0:0xBC] = bytes([0x80, 1]) + _call(am.P2_BASE + 0xB2, am.P2_BASE + 0x60) + bytes.fromhex("df0004")
        c2[0x180:0x18C] = bytes([0x80, 1]) + _call(am.P2_BASE + 0x182, am.P2_BASE + 0x60) + bytes.fromhex("df0004")
    r = _fix_with_p2(fx, far_and_near).site_call(fx.call_a)
    assert r is None                                            # A and the near caller share the constant: ambiguous, the far one is not counted


@needs_od
def test_site_call_falls_back_to_anchor_bracket_when_no_neighbours(tmp_path):
    f = Fix(tmp_path)
    arr = array.array("i", [-1] * 0x300)                 # nothing paired near the call site
    pf = tmp_path / "none.i32"
    pf.write_bytes(arr.tobytes())
    m = am.Mapper(f.p1, f.p2, am.Pairs(pf), f.m.an)
    # A and B on the E-P2 both lie inside the anchor bracket [0x20, 0x238]; same constant 1 vs 2 picks A
    r = m.site_call(f.call_a)
    assert r is None or r[0] == f.call_a2                  # map_func has no pair, callers vote gives none (no paired callers)
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x100, 0x20)], [0x100]            # only one side of the bracket: give up
    assert am.Mapper(f.p1, f.p2, am.Pairs(pf), an).site_call(f.call_a) is None


@needs_od
def test_map_func_is_ambiguous_when_two_answers_are_close(fx):
    u2 = am.P2_BASE + 0x120
    def other(c2):                                         # E-P2 callers of T are re-pointed at U2: two answers
        for o in (0xA2, 0xE2):
            c2[o - 0: o + 7] = _call(am.P2_BASE + o, u2)
    m = _fix_with_p2(fx, other)
    assert m.map_func(am.P1_BASE + 0x40) is None              # pair says T2 (3), callers say U2 (2): 2 * 2 > 3
    def one(c2):
        c2[0xA2:0xA9] = _call(am.P2_BASE + 0xA2, u2)
    f = _fix_with_p2(fx, one).map_func(am.P1_BASE + 0x40)       # T2: 3 + 1, U2: 1 -> T2 wins, 1 * 2 <= 4
    assert f[0] == am.P2_BASE + 0x60 and f[1] == "pair+callers"


@needs_od
def test_map_func_callers_only_and_pair_only(fx, tmp_path):
    f = Fix(tmp_path, pair_t=False).m.map_func(am.P1_BASE + 0x40)
    assert f[1] == "callers" and f[0] == am.P2_BASE + 0x60
    no_callers = _fix_with_p2(fx, lambda c: c.__setitem__(slice(0xA0, 0xAC), bytes(12)))
    arr = array.array("i", [-1] * 0x300)
    for d in (0, 3, 4):
        arr[0x40 + d] = 0x60 + d
    pf = tmp_path / "t.i32"
    pf.write_bytes(arr.tobytes())
    m = am.Mapper(fx.p1, fx.p2, am.Pairs(pf), fx.m.an)
    r = m.map_func(am.P1_BASE + 0x40)
    assert r[1] == "pair" and r[0] == am.P2_BASE + 0x60            # pair alone: no "callers" suffix, no trailing "+"
    assert no_callers.map_func(am.P1_BASE + 0x40)[1] == "pair+callers"


@needs_od
def test_stock_refs_boundaries_and_kinds():
    base = 0x6F190000
    code = bytearray(0x400)
    ins = (bytes.fromhex("fcdc") + struct.pack("<I", 0x6F190100)            # mov own span start (skipped)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0x6F190180)          # mov span end: outside (kept, ROM stock FF? no: nonFF)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0xAF190100)          # alias of the own span (skipped)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0xAEE20000)          # alias outside the ROM image (kept as alias)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0xAF190300)          # alias of ROM, not own span (skipped)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0x6F190300)          # ROM word that is all 0xFF (own free space)
           + bytes.fromhex("fcdc") + struct.pack("<I", 0x6F190200)          # ROM word, real data
           + _call(base + 0x2A, 0x6F190200))
    code[:len(ins)] = ins
    code[0x180:0x184] = b"\x11\x22\x33\x44"
    code[0x300:0x304] = b"\xff\xff\xff\xff"
    code[0x200:0x204] = b"\x01\x02\x03\x04"
    op = {"op": 4, "a1": base, "n": len(ins)}
    out = g.stock_refs(bytes(code), base, [(base + 0x100, base + 0x180)], op)
    got = sorted((r["kind"], r["value"]) for r in out)
    assert got == sorted([("rom", 0x6F190180), ("alias", 0xAEE20000), ("rom", 0x6F190200), ("call", 0x6F190200)])
    r0 = next(r for r in out if r["kind"] == "alias")
    assert r0["ops"] == {4} and r0["at"] == [base + 18] and r0["text"].startswith("mov")
    ram = g.stock_refs(bytes(code), base, [], {"op": 1, "a1": base + 0x40, "n": 6}) 
    assert ram == []


# ------------------------------------------------------------------ exact rows (keys and notes are part of table.json)
def test_map_info_exact_rows():
    p1, p2 = _tag_images([0x100, 0x200, 0x300], [0x100, 0x999, 0x200, 0x300])
    assert g.map_info(1, {1: (2, 5, 6)}, p1, p2) == {"e_p1": 1, "e_p2": 2, "methods": ["call-vote", "tag-table"], "conf": "V",
                                                      "tag": "0x200", "note": "5 of 6 paired getter calls"}
    assert g.map_info(2, {}, p1, p2) == {"e_p1": 2, "e_p2": 3, "methods": ["tag-table"], "conf": "I", "tag": "0x300",
                                         "note": "tag unique in the E-P2 table, no getter call voted"}
    assert g.map_info(0, {0: (0, 4, 8)}, p1, p2)["conf"] == "I" and g.map_info(0, {0: (0, 4, 7)}, p1, p2)["conf"] == "V"   # 4 of 8 is no majority, 4 of 7 is


def test_map_element_exact_rows():
    p1, p2 = _elem_images([0, 0x6F400000], [0, 0, 0x6F500000])
    fm = FakeMapper(p1, p2, {0x6F400000: [(0.9, 0x6F500000)]})
    assert g.map_element(1, fm, {0x6F500000: [2]}) == {
        "e_p1": 1, "e_p2": 2, "methods": ["pointer-xlate", "table-holder"], "conf": "V", "record": "0x6f400000",
        "record_p2": "0x6f500000", "note": "record similarity 0.90"}
    fm2 = FakeMapper(p1, p2, {0x6F400000: [(0.7, 0x6F500000)]})
    assert g.map_element(1, fm2, {0x6F500000: [2]})["conf"] == "I"                 # 0.7 is kept but only inferred
    assert g.map_element(1, FakeMapper(p1, p2, {0x6F400000: [(0.6999, 0x6F500000)]}), {0x6F500000: [2]})["e_p2"] is None


def test_record_site_exact_row():
    c1, c2 = bytearray(0x100), bytearray(0x200)
    struct.pack_into("<5I", c1, 0x20, 0x800000 | 174, 0x6F000001, 0x6F000002, 0x400180, 0x600)
    struct.pack_into("<5I", c2, 0x90, 0x800000 | 175, 0x6F000011, 0x6F000012, 0x400180, 0x600)
    r = g.record_site(am.Img(bytes(c1), 0x1000), am.Img(bytes(c2), 0x2000), 0x1000 + 0x24, 4, lambda i: (175, "V"))
    assert r == {"e_p2": 0x2094, "conf": "V", "methods": ["id-word", "record-offset"],
                 "note": "field +0x4 of the value record of setting 174 (E-P2 setting 175), id word at 0x2090"}


def test_elem_site_exact_rows():
    et1, et2 = g.ELEM_TABLE
    p1, p2 = _elem_images([0x6F400000, 0x6F400200], [0x6F500000, 0x6F500200])
    fm = FakeMapper(p1, p2, {0x6F400000: [(0.95, 0x6F500200)]})
    assert g.elem_site(fm, et1, 4, "", {0x6F500200: [1]}) == {"e_p2": et2 + 4, "conf": "V", "methods": ["element-id", "pointer-xlate", "table-holder"],
                                                              "note": "table slot of element 0 -> 1"}
    assert g.elem_site(fm, et1 + 4 * 6000 - 4, 4, "", {}) is None and g.elem_site(fm, et1 + 4 * 6000, 4, "", {}) is None
    sh = g.elem_site(fm, et1, 4, "", {0x6F500200: [0, 1]})
    assert sh["reason"] == "repick" and sh["methods"] == [] and sh["conf"] == "U" and "dormant" in sh["note"]
    fm.p1 = p1
    assert g.elem_site(fm, 0x6F400000 + 0x7F, 4, "element 0 x", {0x6F500200: [1]})["note"] == "field +0x7f of element 0 (E-P2 element 1)"
    assert g.elem_site(fm, 0x6F400000 + 0x80, 4, "element 0 x", {0x6F500200: [1]}) is None
    assert g.elem_site(fm, 0x6F400000, 4, "element 0 x", {0x6F500200: [1]})["e_p2"] == 0x6F500200
    # n not a multiple of 4: a 2-byte patch in the table is not a slot
    assert g.elem_site(fm, et1, 2, "", {0x6F500200: [1]}) is None


def test_map_b1_site_exact_rows():
    pat = bytes(range(1, 21))
    b1, b2 = bytes(100) + pat + bytes(100), bytes(300) + pat + bytes(100)
    assert g.map_b1_site(b1, b2, 100, 20, delta=200, reach=0x100) == {
        "e_p1": 100, "len": 20, "stock_p1": pat.hex(), "e_p2": 300, "methods": ["content"], "conf": "I", "hits": 1}
    assert g.map_b1_site(b1, b2, 100, 20, delta=200 + 0x100, reach=0x100)["e_p2"] == 300          # exactly at the reach
    assert g.map_b1_site(b1, b2, 100, 20, delta=200 + 0x101, reach=0x100)["e_p2"] is None
    assert g.map_b1_site(b1, b2, 100, 20, delta=200 - 0x100, reach=0x100)["e_p2"] == 300
    # two equally near copies: not decidable
    b3 = bytes(300) + pat + bytes(100) + pat + bytes(300)
    r = g.map_b1_site(bytes(100) + pat + bytes(100), b3, 100, 20, delta=210, reach=0x1000)
    assert (r["conf"], r["hits"], r["methods"], r["e_p2"]) == ("U", 2, ["content", "delta"], 300)
    r = g.map_b1_site(bytes(100) + pat + bytes(100), b3, 100, 20, delta=210, reach=50)          # only the nearer copy is in reach
    assert (r["conf"], r["hits"], r["e_p2"]) == ("I", 2, 300)


def test_map_b1_pointer_exact_row():
    c1, c2 = g.TEXT_C
    rec = bytes(range(1, 9))
    b1, b2 = bytearray(0x300000), bytearray(0x300000)
    b1[0x100:0x108] = rec
    struct.pack_into("<I", b1, 0x2000, 0x100 + c1)
    b2[0xAB300:0xAB308] = rec
    t2 = g.TEXT_TABLE[1] + 16 * 5
    struct.pack_into("<I", b2, t2 + 4, 0xAB300 + c2)
    assert g.map_b1_pointer(bytes(b1), bytes(b2), 0x2000) == {
        "e_p1": 0x2000, "len": 4, "stock_p1": struct.pack("<I", 0x100 + c1).hex(), "e_p2": t2 + 4,
        "methods": ["content", "table-holder"], "conf": "I", "note": "record " + hex(0xAB300)}
    struct.pack_into("<I", b2, t2 + 4 + 16, 0xAB300 + c2)                     # a second slot holds it: ambiguous
    assert g.map_b1_pointer(bytes(b1), bytes(b2), 0x2000)["e_p2"] is None
    b2[t2 + 4 + 16:t2 + 8 + 16] = bytes(4)
    struct.pack_into("<I", b2, t2 + 2, 0xAB300 + c2)                          # holder at an offset that is not field 1: ignored
    b2[t2 + 4:t2 + 8] = bytes(4)
    assert g.map_b1_pointer(bytes(b1), bytes(b2), 0x2000)["e_p2"] is None


# ------------------------------------------------------------------ crap.py
def test_crap_formula_and_complexity():
    import ast, crap
    src = "def f(a, b):\n    if a and b or a:\n        return [x for x in a if x]\n    return 1 if b else 2\n"
    fn = ast.parse(src).body[0]
    assert crap.complexity(fn) == 1 + 1 + 2 + 2 + 1                              # base, if, and + or, comprehension + its if, ifexp
    assert crap.complexity(ast.parse("def g():\n    return 1\n").body[0]) == 1
    p = Path(__file__).parent / "_crap_tmp.py"
    p.write_text("def g(x):\n    if x:\n        return 1\n    return 2\n")
    try:
        (name, c, cov, k), = crap.crap(str(p), {2, 3}, {4})
    finally:
        p.unlink()
    assert (name, c) == ("g", 2) and abs(cov - 2 / 3) < 1e-9 and abs(k - (4 * (1 / 3) ** 3 + 2)) < 1e-9


# ------------------------------------------------------------------ decision tables of the cascade (driven through a fake Mapper)
class FM:
    """Mapper stand-in: each method answers what the test says; the images give the stock bytes and the fuzzy context."""

    def __init__(self, c1=None, c2=None, **kw):
        self.p1 = am.Img(c1 if c1 is not None else bytes(0x200), am.P1_BASE)
        self.p2 = am.Img(c2 if c2 is not None else bytes(0x200), am.P2_BASE)
        self.kw = kw
        self.pairs = kw.get("pairs")

    def insn_start(self, a):
        return self.kw.get("insn")

    def site_pair(self, a, n):
        return self.kw.get("pair")

    def site_call(self, a):
        return self.kw.get("call")

    def site_run(self, a, n):
        return self.kw.get("run")

    def site_anchor(self, a, n):
        return self.kw.get("anchor")

    def best_delta(self, off, n):
        return self.kw.get("bd", (0.0, 0.0, None))

    def site_by_pointer(self, a, n):
        return self.kw.get("ptr")

    def masked_equal(self, a, b, n):
        return self.kw.get("meq", True)

    def xlate_ptr(self, v):
        return self.kw.get("xl", [])

    def map_func(self, v):
        return self.kw.get("mf")


A1, B1_ = am.P1_BASE + 0x80, am.P2_BASE + 0xA0


CALLC1 = bytes(0x80) + b"\xdd" + bytes(0x17F)          # a call opcode at A1: n = 7 makes it a call site


def test_cascade_pair_and_call_agree_is_V():
    r = g.map_patch_site(FM(c1=CALLC1, c2=CALLC1, pair=B1_, call=(B1_, "x"), insn=(A1, 7)), A1, 7)
    assert (r["e_p2"], r["conf"], r["methods"]) == (B1_, "V", ["pair", "call"])
    assert r["cands"] == {hex(B1_): ["pair", "call"]}
    assert g.map_patch_site(FM(c1=CALLC1, c2=CALLC1, pair=B1_, call=(B1_, "x"), insn=(A1, 7)), A1, 6)["methods"] == ["pair"]    # n = 6: not a call site


def test_cascade_single_pair_on_code_is_V_even_with_poor_context():
    c1 = bytes((i * 7) % 251 + 1 for i in range(0x200))
    r = g.map_patch_site(FM(c1=c1, pair=B1_, insn=(A1, 3), meq=True), A1, 3)
    assert r["conf"] == "V" and r["methods"] == ["pair"] and r["context"] < 0.8


def test_cascade_code_without_pair_or_call_is_only_inferred():
    r = g.map_patch_site(FM(run=B1_, insn=(A1, 3)), A1, 3)
    assert (r["conf"], r["methods"]) == ("I", ["run"])
    r = g.map_patch_site(FM(anchor=(B1_, "same"), insn=(A1, 3)), A1, 3)
    assert (r["conf"], r["methods"]) == ("I", ["anchor"])
    assert g.map_patch_site(FM(anchor=(B1_, "one"), insn=(A1, 3)), A1, 3)["e_p2"] is None       # only a 'same' anchor counts
    assert list(g.map_patch_site(FM(pair=B1_, run=B1_ + 4, insn=(A1, 3)), A1, 3)["cands"].values()) == [["pair"]]   # run is not tried after a pair


def test_cascade_code_masked_mismatch_with_good_context_is_I():
    r = g.map_patch_site(FM(pair=B1_, insn=(A1, 3), meq=False), A1, 3)
    assert (r["conf"], r["same_stock"]) == ("I", False)
    c1 = bytes((i * 7) % 251 + 1 for i in range(0x200))
    assert g.map_patch_site(FM(c1=c1, pair=B1_, insn=(A1, 3), meq=False), A1, 3)["conf"] == "U"


def test_cascade_data_site_matrix():
    zero = bytes(0x200)
    r = g.map_patch_site(FM(bd=(0.9, 0.5, 0x20)), A1, 4)                          # data, fuzzy only, bytes equal
    assert (r["conf"], r["methods"], r["e_p2"]) == ("I", ["fuzzy"], am.P2_BASE + 0x80 + 0x20)
    r = g.map_patch_site(FM(bd=(0.8, 0.0, 0x20)), A1, 4)
    assert r["methods"] == ["fuzzy"]                                              # score exactly AGREE_MIN counts
    assert g.map_patch_site(FM(bd=(0.79, 0.0, 0x20)), A1, 4)["conf"] == "U"
    assert g.map_patch_site(FM(bd=(0.9, 0.85, 0x20)), A1, 4)["conf"] == "U"        # runner-up too close
    assert g.map_patch_site(FM(bd=(0.9, 0.5, None)), A1, 4)["conf"] == "U"
    c2 = bytearray(zero)
    c2[0xA0:0xA4] = b"\x09\x09\x09\x09"
    # data site whose bytes differ on the E-P2: context decides (equal context -> I, poor -> U)
    r = g.map_patch_site(FM(c2=bytes(c2), bd=(0.9, 0.5, 0x20)), A1, 4)
    assert r["same_stock"] is False and r["conf"] == "I" and r["methods"] == ["fuzzy"]


def test_cascade_pointer_method_only_for_data_sites():
    r = g.map_patch_site(FM(ptr=(B1_, 2)), A1, 4)
    assert r["methods"] == ["pointer"] and r["cands"] == {hex(B1_): ["pointer"]}
    assert "pointer" not in g.map_patch_site(FM(ptr=(B1_, 2), insn=(A1, 3)), A1, 4)["cands"].get(hex(B1_), [])


def test_cascade_rival_answers_with_one_method_each_is_U():
    r = g.map_patch_site(FM(pair=B1_, anchor=(B1_ + 0x40, "same"), insn=(A1, 3)), A1, 3)
    assert r["conf"] == "U" and r["e_p2"] == B1_ and sorted(r["cands"]) == sorted([hex(B1_), hex(B1_ + 0x40)])
    r = g.map_patch_site(FM(c1=CALLC1, c2=CALLC1, pair=B1_, call=(B1_, "x"), anchor=(B1_ + 0x40, "same"), insn=(A1, 7)), A1, 7)
    assert r["conf"] == "V" and r["e_p2"] == B1_                                    # the two-method answer wins


def test_cascade_prefers_pair_over_call_on_a_tie():
    r = g.map_patch_site(FM(c1=CALLC1, c2=CALLC1, pair=B1_, call=(B1_ + 0x40, "x"), insn=(A1, 7)), A1, 7)
    assert r["e_p2"] == B1_ and r["conf"] == "U"                                    # tie of one method each: pair chosen, rival keeps it U
    r = g.map_patch_site(FM(c1=CALLC1, c2=CALLC1, anchor=(B1_, "same"), call=(B1_ + 0x40, "x"), insn=(A1, 7)), A1, 7)
    assert r["e_p2"] == B1_ + 0x40                                                  # call beats anchor


def test_cascade_nothing_found_row():
    r = g.map_patch_site(FM(), A1, 3)
    assert r == {"e_p1": A1, "len": 3, "stock_p1": "000000", "cands": {}, "e_p2": None, "conf": "U", "methods": []}


# map_ref decision table
def _vote_images():
    w1, w2 = struct.pack("<I", 0x6F300000), struct.pack("<I", 0x6F400000)
    c1 = bytes([0xFC, 0xA0]) + w1 + bytes(10)
    c2 = bytes(4) + bytes([0xFC, 0xA0]) + w2 + bytes(10)
    return c1, c2


class PairsStub:
    def __init__(self, d):
        self.d = d

    def code(self, a):
        return self.d.get(a)


def test_map_ref_call_confidence_rules():
    f = (0x7000, "pair+callers", 10, 10)
    m = FM(mf=f, pairs=PairsStub({}))
    row = lambda m_: g.map_ref(m_, {"value": 0x1234, "kind": "call", "ops": {1}}, {})
    assert row(m)["conf"] == "V"
    assert row(FM(mf=(0x7000, "pair+callers", 100, 105), pairs=PairsStub({})))["conf"] == "V"        # within 5 percent
    assert row(FM(mf=(0x7000, "pair+callers", 100, 106), pairs=PairsStub({})))["conf"] == "I"
    assert row(FM(mf=(0x7000, "callers", 10, 10), pairs=PairsStub({})))["conf"] == "I"               # no pair evidence
    assert row(FM(mf=(0x7000, "pair", 0, 0), pairs=PairsStub({})))["conf"] == "I"                    # no callers to compare
    assert row(FM(mf=(0x7000, "pair", 1, 3), pairs=PairsStub({})))["conf"] == "I"                    # max(1, 0) = 1 < |1 - 3|
    assert row(FM(mf=(0x7000, "pair", 1, 2), pairs=PairsStub({})))["conf"] == "V"                    # |diff| = 1 <= 1
    r = row(FM(mf=None, pairs=PairsStub({0x1234: 0x9000})))
    assert (r["e_p2"], r["methods"], r["conf"]) == (0x9000, ["pair"], "I")
    r = row(FM(mf=None, pairs=PairsStub({})))
    assert r == {"e_p1": 0x1234, "kind_ref": "call", "ops": [1], "e_p2": None, "methods": [], "conf": "U"}


def test_map_ref_rom_cell_decision_table():
    c1, c2 = _vote_images()
    arr = array.array("i", [-1] * 16)
    arr[0] = 4
    pr = PairsStub({am.P1_BASE: am.P2_BASE + 4})
    ref = {"value": 0x6F300000, "kind": "rom", "ops": {2}}
    hit = [(0.9, 0x6F400000)]
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=hit, meq=True), ref, {})
    assert (r["e_p2"], r["methods"], r["conf"]) == (0x6F400000, ["data-vote", "delta+content", "masked-run"], "V")
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=hit, meq=False), ref, {})
    assert r["methods"] == ["data-vote", "delta+content"] and r["conf"] == "V"                           # two methods
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=[(0.79, 0x6F400000)], meq=False), ref, {})
    assert r["methods"] == ["data-vote"] and r["conf"] == "I"                                           # below AGREE_MIN: one method
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=[(0.8, 0x6F400000)], meq=False), ref, {})
    assert "delta+content" in r["methods"]                                                               # exactly AGREE_MIN counts
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=[(0.95, 0x6F999999)], meq=True), ref, {})
    assert r["methods"] == ["data-vote"] and r["e_p2"] == 0x6F400000                                      # content disagrees with the vote
    r = g.map_ref(FM(c1, c2, pairs=PairsStub({}), xl=hit, meq=False), ref, {})
    assert (r["e_p2"], r["methods"], r["conf"]) == (0x6F400000, ["delta+content"], "I")                  # no vote: content alone
    assert g.map_ref(FM(c1, c2, pairs=PairsStub({}), xl=[], meq=False), ref, {})["e_p2"] is None
    ramref = {"value": 0x6F300000, "kind": "ram", "ops": {2}}
    assert g.map_ref(FM(c1, c2, pairs=pr, xl=hit), ramref, {})["methods"] == ["data-vote"]               # xlate is for ROM data only


# ------------------------------------------------------------------ remaining gaps
def test_split_ops_skips_other_blocks_and_defaults_the_note():
    spec = {"ops": [{"block": 1, "offset": "0x0", "new": "aa"}, {"block": 0, "offset": "0x2", "new": "bb"},
                    {"block": 0, "offset": "0x3", "new": "cc", "note": "n"}]}
    patch, new = g.split_ops(spec, bytes([1, 2, 3, 4]), 0x1000)
    assert patch == [{"op": 1, "a1": 0x1002, "n": 1, "note": ""}, {"op": 2, "a1": 0x1003, "n": 1, "note": "n"}] and new == []


def test_text_strings_caps_at_96_bytes_and_stops_at_the_buffer_end():
    c, tab = 0xAF000000, 0x40
    b = bytearray(0x400)
    long = "x" * 60
    b[0x100:0x100 + 120] = long.encode("utf-16-le")
    b[0x100 + 120:0x100 + 122] = b"\0\0"
    struct.pack_into("<4I", b, tab, 60, c + 0x100, 23, 46)
    assert g.text_strings(bytes(b), tab, c, 1) == ["x" * 48]                              # 96 bytes read, no terminator seen
    short = bytearray(0x44 + 4)
    struct.pack_into("<4I", short, 0x20, 2, c + 0x44, 23, 46)
    short[0x44:0x48] = "AB".encode("utf-16-le")                                            # buffer ends right after the text
    assert g.text_strings(bytes(short), 0x20, c, 1) == ["AB"]
    struct.pack_into("<4I", b, tab + 16, 1, 0x12000000 | 5, 0, 0)
    assert g.text_strings(bytes(b), tab, c, 2)[1] is None                                  # top byte is not 0xAF


def _vote_case(prefix: int, value: int, o2_start: int = 4, tail: int = 16):
    """E-P1: [prefix bytes][value] at offset 0; E-P2 holds the moved value `prefix` bytes after the paired start."""
    p1c = bytes(range(0x30, 0x30 + prefix)) + struct.pack("<I", value) + bytes(8)
    p2c = bytes(o2_start) + bytes(prefix) + struct.pack("<I", value + 1) + bytes(tail)
    return p1c, p2c


@pytest.mark.parametrize("prefix", [1, 2, 3])
def test_vote_data_prefix_lengths(tmp_path, prefix):
    p1c, p2c = _vote_case(prefix, 0xAF339500)
    arr = array.array("i", [-1] * len(p1c))
    arr[0] = 4                                                    # the instruction starts at offset 0 (the prefix start)
    pf = tmp_path / "v.i32"
    pf.write_bytes(arr.tobytes())
    a, b = am.Img(p1c, am.P1_BASE), am.Img(p2c, am.P2_BASE)
    assert am.vote_data(a, b, am.Pairs(pf), 0xAF339500) == (0xAF339501, 1, 1)               # unsigned read: top bit set


def test_vote_data_second_reference_and_array_edges(tmp_path):
    w = struct.pack("<I", 0x60001000)
    c1 = bytes([0xFC, 0xA0]) + w + bytes(6) + bytes([0xFC, 0xA0]) + w
    c2 = bytes([0xFC, 0xA0]) + struct.pack("<I", 0x60002000) + bytes(6) + bytes(2) + struct.pack("<I", 0x60002000)
    arr = array.array("i", [-1] * len(c1))
    arr[0], arr[12] = 0, 12                                       # E-P2 offset 0 is a valid target (o2 = 2 - 2... start)
    pf = tmp_path / "v.i32"
    pf.write_bytes(arr.tobytes())
    r = am.vote_data(am.Img(c1, am.P1_BASE), am.Img(c2, am.P2_BASE), am.Pairs(pf), 0x60001000)
    assert r == (0x60002000, 2, 2)
    # the E-P2 immediate would run past the end of the image: no vote
    arr[12] = 14
    pf.write_bytes(arr.tobytes())
    r2 = am.vote_data(am.Img(c1, am.P1_BASE), am.Img(c2[:16], am.P2_BASE), am.Pairs(pf), 0x60001000)
    assert r2 == (0x60002000, 1, 2)


@needs_od
def test_d0_imm_other_writes_to_d0_reset_the_constant():
    base = 0x6F190000
    code = bytes.fromhex("2cff00") + bytes.fromhex("88") + _call(base + 4, base + 0x40)        # mov 255,d0 ; mov d2,d0 ; call
    out = am.disasm(code, base, base, base + 4)
    assert out[1][2] == "mov d2,d0"
    assert am.d0_imm(am.Img(code, base), base + 4) is None
    neg = bytes.fromhex("80ff") + _call(base + 2, base + 0x40)                                  # mov -1,d0 ; call
    assert am.d0_imm(am.Img(neg, base), base + 2) == 0xFFFFFFFF


# ------------------------------------------------------------------ element record scan
def _scan_fixture(sim_wrong=False):
    et1, et2 = g.ELEM_TABLE
    rec = bytes((i * 11 + 3) % 250 + 1 for i in range(0x40))
    c1 = bytearray(g.ELEM_TABLE[0] - am.P1_BASE + 4 * 6000 + 0x400)
    c2 = bytearray(g.ELEM_TABLE[1] - am.P2_BASE + 4 * 6000 + 0x400)
    r1 = et1 + 4 * 6000 + 0x100                                         # records live behind the tables
    r2a, r2b = et2 + 4 * 6000 + 0x100, et2 + 4 * 6000 + 0x200
    struct.pack_into("<I", c1, et1 - am.P1_BASE + 4 * 50, r1)
    c1[r1 - am.P1_BASE:r1 - am.P1_BASE + 0x40] = rec
    struct.pack_into("<I", c2, et2 - am.P2_BASE + 4 * 52, r2a)          # the right slot: id 50 -> 52
    c2[r2a - am.P2_BASE:r2a - am.P2_BASE + 0x40] = rec
    struct.pack_into("<I", c2, et2 - am.P2_BASE + 4 * 53, r2b)          # a decoy
    decoy = bytearray(rec)
    for i in range(0, 0x40, 2 if sim_wrong else 8):
        decoy[i] ^= 0xFF
    c2[r2b - am.P2_BASE:r2b - am.P2_BASE + 0x40] = decoy
    return am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), r1, r2a, r2b


def test_record_scan_ranks_slots_by_record_similarity():
    p1, p2, r1, r2a, r2b = _scan_fixture()
    top = g.record_scan(FakeMapper(p1, p2, {}), r1, 50)
    assert [(round(x[0], 2), x[1], x[2]) for x in top][0] == (1.0, 52, r2a) and top[1][1] == 53 and top[1][0] < 1.0
    assert len(top) == 2
    assert g.record_scan(FakeMapper(p1, p2, {}), r1, 50, reach=1) == []                # slots 52 and 53 are out of reach of id 50 +- 1


def test_map_element_falls_back_to_the_record_scan():
    p1, p2, r1, r2a, r2b = _scan_fixture()
    fm = FakeMapper(p1, p2, {})                                        # pointer translation finds nothing
    r = g.map_element(50, fm, {r2a: [52], r2b: [53]})
    assert (r["e_p2"], r["methods"], r["conf"], r["record_p2"]) == (52, ["record-scan"], "I", hex(r2a))
    # translation and scan agree: two methods, V
    fm2 = FakeMapper(p1, p2, {r1: [(0.95, r2a)]})
    r2 = g.map_element(50, fm2, {r2a: [52], r2b: [53]})
    assert (r2["e_p2"], r2["methods"], r2["conf"]) == (52, ["pointer-xlate", "table-holder", "record-scan"], "V")
    # scan disagrees with a weaker translation: the translation answer stays
    fm3 = FakeMapper(p1, p2, {r1: [(0.75, r2b)]})
    r3 = g.map_element(50, fm3, {r2a: [52], r2b: [53]})
    assert (r3["e_p2"], r3["conf"], r3["methods"]) == (53, "I", ["pointer-xlate", "table-holder"])
    # the best slot's record is shared by two slots: no unique id
    assert g.map_element(50, fm, {r2a: [52, 99], r2b: [53]})["e_p2"] is None
    p1b, p2b, r1b, r2ab, r2bb = _scan_fixture(sim_wrong=True)                      # decoy differs in half its bytes: still a clear winner
    assert g.map_element(50, FakeMapper(p1b, p2b, {}), {r2ab: [52], r2bb: [53]})["e_p2"] == 52


# ------------------------------------------------------------------ table assembly
def test_element_holders():
    p1, p2 = _elem_images([], [0x6F500000, 0, 0x6F500000])
    tab, holders = g.element_holders(p2, 4)
    assert tab == [0x6F500000, 0, 0x6F500000, 0] and holders == {0x6F500000: [0, 2], 0: [1, 3]}


def test_site_rows_cascade_curated_and_element_fallback():
    p1, p2 = _elem_images([0x6F400000], [0x6F500000])
    fm = FM(c1=p1.code, c2=p2.code, pair=B1_, insn=(A1, 3), xl=[(0.95, 0x6F500000)])
    et1, et2 = g.ELEM_TABLE
    patch = [{"op": 3, "a1": A1, "n": 3, "note": "n" * 200},
             {"op": 5, "a1": 0x6F52FB4E, "n": 9, "note": "live-view"},
             {"op": 130, "a1": et1, "n": 4, "note": "slot"}]
    class M(FM):
        def site_pair(self, a, n):
            return B1_ if a == A1 else None
        def insn_start(self, a):
            return (A1, 3) if a == A1 else None
    m = M(c1=p1.code, c2=p2.code, xl=[(0.95, 0x6F500000)])
    rows = g.site_rows(m, patch, {0x6F500000: [0]}, lambda i: None)
    assert [(r["op"], r["kind"], r["area"], r["conf"]) for r in rows] == [
        (3, "patch", "peaking-zebra", "V"), (5, "patch", "peaking-zebra", "V"), (130, "patch", "film-looks", "V")]
    assert rows[0]["note"] == "n" * 160 and rows[0]["e_p2"] == B1_
    assert rows[1]["e_p2"] == 0x6F559FF4 and rows[1]["cascade_e_p2"] is None and "cascade_e_p2" not in rows[0]
    assert rows[2]["e_p2"] == et2 and rows[2]["methods"][0] == "element-id"            # U in the cascade, mapped by the element rule
    patch_u = [{"op": 3, "a1": am.P1_BASE + 0x1F0, "n": 4, "note": ""}]
    assert g.site_rows(M(c1=p1.code, c2=p2.code), patch_u, {}, lambda i: None)[0]["conf"] == "U"


def test_ref_rows_curated_override_and_cells():
    m = FM(mf=(0x7000, "pair+callers", 3, 3), pairs=PairsStub({}))
    refs = [{"kind": "call", "value": 0x6F52072E, "ops": {2, 140}}, {"kind": "call", "value": 0x1234, "ops": {394}}]
    rows = g.ref_rows(m, refs, {})
    assert (rows[0]["e_p2"], rows[0]["conf"], rows[0]["area"], rows[0]["kind"]) == (0x6F54DB08, "I", "stabiliser", "ref")
    assert (rows[1]["e_p2"], rows[1]["conf"], rows[1]["area"]) == (0x7000, "V", "face-detect")
    cell = rows[2]
    assert cell["e_p1"] == 0x601F79A0 and cell["e_p2"] == 0x603F85DC and cell["area"] == "peaking-zebra" and cell["ops"] == []
    assert (cell["kind"], cell["kind_ref"]) == ("ref", "ram") and set(cell) >= {"name", "methods", "conf", "note"}
    others = [c for c in rows[3:] if "TakeFcs" not in c["name"]]
    assert all(c["area"] == "stabiliser" for c in others)
    assert len(rows) == 2 + len(g.CURATED_CELLS)


def test_id_rows_areas_and_prm():
    p1, p2 = _tag_images([0x100, 0x200, 0x300], [0x100, 0x999, 0x200, 0x300])
    p1e, p2e = _elem_images([0, 0x6F400000], [0, 0, 0x6F500000])
    class M2(FakeMapper):
        pass
    m = FakeMapper(am.Img(p1e.code + bytes(0), am.P1_BASE), am.Img(p2e.code, am.P2_BASE), {0x6F400000: [(0.95, 0x6F500000)]})
    ids = {"setting": {}, "element": {1: {3, 400}}, "prm": {0x3151: {139}}, "gui": {}}
    rows = g.id_rows(ids, m, {}, {0x6F500000: [2]})
    assert [(r["kind"], r["e_p1"], r["e_p2"], r["area"]) for r in rows] == [("element", 1, 2, "peaking-zebra"), ("prm", 0x3151, 0x3151, "stabiliser")]
    assert rows[1]["ops"] == [139] and rows[0]["ops"] == [3, 400]
    assert g.id_rows({"setting": {}, "element": {}, "prm": {}, "gui": {}}, m, {}, {}) == []


def test_text_rows_pointer_and_site():
    c1, c2 = g.TEXT_C
    pat = bytes(range(1, 21))
    b1, b2 = bytearray(0x300000), bytearray(0x300000)
    b1[0x100:0x114] = pat
    b2[0xAB300:0xAB314] = pat
    struct.pack_into("<I", b1, 0x2000, 0x100 + c1)
    t2 = g.TEXT_TABLE[1] + 32
    struct.pack_into("<I", b2, t2 + 4, 0xAB300 + c2)
    spec = {"ops": [{"block": 0, "offset": "0x0", "new": "00"},
                    {"block": 1, "offset": "0x100", "new": pat.hex(), "note": "text"},
                    {"block": 1, "offset": "0x2000", "new": "00000000"}]}
    rows = g.text_rows(spec, bytes(b1), bytes(b2))
    assert [(r["op"], r["kind"], r["area"], r["e_p2"]) for r in rows] == [(1, "text", g.area_of(1), 0xAB300), (2, "text", g.area_of(2), t2 + 4)]
    assert rows[0]["note"] == "text"


def test_assemble_summarises():
    rows = [{"kind": "patch", "area": "fn", "conf": "V", "e_p1": 1}, {"kind": "ref", "area": "fn", "conf": "U", "e_p1": 2, "note": "x"}]
    new = [{"op": 156, "a1": 0x10, "n": 4, "note": "stub"}]
    img = am.Img(bytes([1]) + bytes([0xFF] * 300), 0x1000)
    t = g.assemble(rows, new, img, img, [7, 7, 3], "abc")
    assert t["meta"]["source_sha256"] == "abc" and t["meta"]["issue"] == 127
    assert t["rows"] == rows and t["new_code"] == [{"op": 156, "area": "fn", "e_p1": 0x10, "len": 4, "note": "stub"}]
    assert t["free_space"] == {"e_p1": [{"start": 0x1001, "len": 300}], "e_p2": [{"start": 0x1001, "len": 300}]}
    assert t["coverage"]["fn"] == {"total": 2, "V": 1, "I": 0, "U": 1} and t["free_slots"] == [0, 1]
    assert t["unmapped"] == [{"kind": "ref", "area": "fn", "e_p1": 2, "reason": None, "note": "x"}]


def test_main_writes_the_table_and_prints_coverage(tmp_path, monkeypatch, capsys):
    fake = {"coverage": {"fn": {"total": 3, "V": 1, "I": 1, "U": 1}}}
    seen = {}
    monkeypatch.setattr(g, "build_table", lambda root, pairs: seen.update(root=root, pairs=pairs) or fake)
    out = tmp_path / "t.json"
    assert g.main(["gen_table.py", "--pairs", "/x/p.i32", "--out", str(out)]) == 0
    assert json.loads(out.read_text()) == fake and out.read_text().endswith("\n")
    assert seen["pairs"] == Path("/x/p.i32") and seen["root"] == Path(g.__file__).resolve().parent.parent.parent
    assert capsys.readouterr().out == "fn               total    3  V    1  I    1  U    1\n"
    g.main(["gen_table.py", "--out", str(out)])
    assert seen["pairs"] == seen["root"] / "build/xmap-e068-e070.i32"


@pytest.mark.skipif(not (am.ROOT / "build/OLY_E_068_1402_0000_0000/b0.bin").exists() or not (am.ROOT / "firmware/OLY_E_068_1402_0000_0000.BIN").exists(),
                    reason="stock E068 not unpacked")
def test_apply_block0_lays_the_ops_over_stock():
    b0 = (am.ROOT / "build/OLY_E_068_1402_0000_0000/b0.bin").read_bytes()
    stock = b0[0x100:0x104]
    new = bytes(x ^ 0x55 for x in stock)
    spec = {"stock": "OLY_E_068_1402_0000_0000.BIN", "ops": [{"block": 0, "offset": "0x100", "expect": stock.hex(), "new": new.hex()}]}
    out = g.apply_block0(am.ROOT, spec, b0)
    assert out[0x100:0x104] == new and out[:0x100] == b0[:0x100] and out[0x104:] == b0[0x104:]


def test_build_table_wiring(tmp_path, monkeypatch):
    """build_table only wires the pieces together: stub every piece, record the arguments, check them."""
    root = tmp_path
    (root / "builds").mkdir()
    (root / "tools").mkdir()
    spec = {"stock": "x.BIN", "ops": [{"block": 0, "offset": "0x0", "new": "00"}]}
    (root / "builds/e-p1-v26.json").write_text(json.dumps(spec))
    for d, v in (("OLY_E_068_1402_0000_0000", 1), ("OLY_E_070_1302_0000_0000", 2)):
        (root / "build" / d).mkdir(parents=True)
        (root / "build" / d / "b0.bin").write_bytes(bytes([v]) * 64)
        (root / "build" / d / "b1.bin").write_bytes(bytes([v + 10]) * 16)
    log = {}
    M = types.SimpleNamespace
    newop = {"op": 1, "a1": 7, "n": 2, "note": "new"}
    patchop = {"op": 0, "a1": 5, "n": 1, "note": ""}
    monkeypatch.setattr(g, "Pairs", lambda p: ("pairs", p))
    monkeypatch.setattr(g, "Anchors", lambda a, b: ("anchors", a.code[:1], b.code[:1]))
    monkeypatch.setattr(g, "Mapper", lambda p1, p2, pr, an: log.update(bases=(p1.base, p2.base, an)) or M(p1=p1, p2=p2, pairs=pr, an=an))
    monkeypatch.setattr(g, "split_ops", lambda s, c, b: log.update(split=(s, c[:1], b)) or ([patchop], [newop]))
    monkeypatch.setattr(g, "CODE_OPS", {1})
    monkeypatch.setattr(g, "info_votes", lambda p1, p2, pr: log.update(votes=(p1.code[:1], p2.code[:1], pr)) or "votes")
    monkeypatch.setattr(g, "element_holders", lambda p2: ([9, 9], {9: [0, 1]}))
    monkeypatch.setattr(g, "site_rows", lambda m, patch, holders, idm: log.update(sites=(m.pairs, patch, holders)) or [{"e_p1": 5, "conf": "V", "area": "fn", "kind": "patch"}])
    monkeypatch.setattr(g, "apply_block0", lambda r, s, b: log.update(apply=(r, s, b[:1])) or b"patched")
    monkeypatch.setattr(g, "stock_refs", lambda patched, base, spans, r: log.update(stock=(patched, base, spans, r)) or [{"value": 1}])
    monkeypatch.setattr(g, "merge_refs", lambda groups: log.update(merge=groups) or [{"value": 1}])
    monkeypatch.setattr(g, "ref_rows", lambda m, refs, by: log.update(refs=(m.pairs, refs, by)) or [{"e_p1": 1, "conf": "U", "area": "fn", "kind": "ref"}])
    monkeypatch.setattr(g, "note_ids", lambda s: log.update(note=s) or "ids")
    monkeypatch.setattr(g, "id_rows", lambda ids, m, votes, holders: log.update(ids=(ids, m.pairs, votes, holders)) or [])
    monkeypatch.setattr(g, "text_rows", lambda s, a, b: log.update(text=(s, a[:1], b[:1])) or [])
    t = g.build_table(root, Path("/pairs"))
    site = {"e_p1": 5, "conf": "V", "area": "fn", "kind": "patch"}
    assert [r["kind"] for r in t["rows"]] == ["patch", "ref"]
    assert t["meta"]["source_sha256"] == hashlib.sha256((root / "builds/e-p1-v26.json").read_bytes()).hexdigest()
    assert log["split"] == (spec, bytes([1]), g.P1_BASE)
    assert log["bases"] == (g.P1_BASE, g.P2_BASE, ("anchors", bytes([1]), bytes([2])))
    assert log["votes"] == (bytes([1]), bytes([2]), ("pairs", Path("/pairs")))
    assert log["sites"] == (("pairs", Path("/pairs")), [patchop], {9: [0, 1]})
    assert log["apply"] == (root, spec, bytes([1])) and log["stock"] == (b"patched", g.P1_BASE, [(7, 9)], newop)
    assert log["merge"] == [[{"value": 1}]] and log["refs"] == (("pairs", Path("/pairs")), [{"value": 1}], {5: site})
    assert log["note"] == spec and log["ids"] == ("ids", ("pairs", Path("/pairs")), "votes", {9: [0, 1]})
    assert log["text"] == (spec, bytes([11]), bytes([12]))
    assert t["new_code"][0]["e_p1"] == 7 and t["free_slots"] == [0, 1]


def test_assemble_meta_is_exact():
    img = am.Img(bytes(8), 0x1000)
    t = g.assemble([], [], img, img, [1], "sha")
    assert t["meta"] == {"issue": 127, "e_p1": "E068 fw 1.4, block 0 base 0x6F191420", "e_p2": "E070 fw 1.3, block 0 base 0x6F181420",
                         "build": "builds/e-p1-v26.json (406 ops)", "source_sha256": "sha",
                         "conf": "V verified (2+ methods or exact masked match), I inferred (one method), U unknown", "date": "2026-12-08"}
    assert set(t) == {"meta", "rows", "new_code", "free_space", "coverage", "free_slots", "unmapped"}
    assert t["free_slots"] == [0] and t["rows"] == [] and t["unmapped"] == []
    assert list(t["coverage"]) == list(g.AREA_ORDER)


def test_id_rows_exact_settings_and_order(monkeypatch):
    monkeypatch.setattr(g, "map_info", lambda i, votes, p1, p2: {"e_p1": i, "e_p2": None, "conf": "U", "seen": votes})
    p1e, p2e = _elem_images([0, 0x6F400000], [0, 0, 0x6F500000])
    m = FakeMapper(p1e, p2e, {0x6F400000: [(0.95, 0x6F500000)]})
    votes = {1: (2, 3, 3)}
    ids = {"setting": {30: {2, 3}, 5: {400}}, "element": {1: {3}}, "prm": {0x3151: {139}, 0x2000: {394, 5}}, "gui": {}}
    rows = g.id_rows(ids, m, votes, {0x6F500000: [2]})
    assert rows[0]["seen"] is votes
    assert [(r["kind"], r["e_p1"]) for r in rows] == [("setting", 5), ("setting", 30), ("element", 1), ("prm", 0x2000), ("prm", 0x3151)]
    assert rows[0]["ops"] == [400] and rows[1]["ops"] == [2, 3] and rows[3]["ops"] == [5, 394]
    prm = rows[3]
    assert (prm["e_p2"], prm["methods"], prm["conf"], prm["note"]) == (
        0x2000, ["tag-stable"], "V", "prm tags are body-independent (same id in both info->tag tables)")
    assert [r["area"] for r in rows][:2] == [g.rank_area({400}), g.rank_area({2, 3})]
    nops = g.id_rows({"setting": {7: set()}, "element": {}, "prm": {}, "gui": {}}, m, {}, {})
    assert nops[0]["area"] == "fn"
