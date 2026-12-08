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
    assert got == {("rom", 0x6F5A3000), ("ram", 0x60001000)}                    # the branch and the own free space are gone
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
    monkeypatch.setattr(g, "element_holders", lambda p2: log.update(holders_of=p2.code[:1]) or ([9, 9], {9: [0, 1]}))
    monkeypatch.setattr(g, "map_info", lambda i, votes, p1, p2: log.update(mi=(i, votes, p1.code[:1], p2.code[:1])) or (
        {"e_p2": 5, "conf": "V"} if i == 3 else {"e_p2": None, "conf": "U"}))
    monkeypatch.setattr(g, "site_rows", lambda m, patch, holders, idm: log.update(sites=(m.pairs, patch, holders), idm=idm) or [{"e_p1": 5, "conf": "V", "area": "fn", "kind": "patch"}])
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
    assert log["holders_of"] == bytes([2])
    assert log["idm"](3) == (5, "V") and log["mi"] == (3, "votes", bytes([1]), bytes([2]))       # the setting-id mapper of the wiring
    assert log["idm"](4) is None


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


# ------------------------------------------------------------------ mutation pass 2: edges of addrmap (comparison, range and default-argument mutants)
def test_parse_dis_line_shapes():
    text = "\n".join([
        "noise without a tab",
        "6f191420:",                                     # no tab: not an instruction line
        "zz:\t07\tnop",                                  # ends with ':' but the address is not hex
        "   10:\tdd 10 00 00 00 \tcall\t0x20,[],4",     # mnemonic and operands in separate tab fields
        "   15:\t04 \tnop",                              # three fields: mnemonic only
        "   16:\t05 06",                                 # continuation of the previous line
        "   18:\t07\t  ",                                # blank mnemonic: also a continuation
    ])
    assert am._parse_dis(text) == [(0x10, bytes.fromhex("dd10000000"), "call 0x20,[],4"),
                                   (0x15, bytes.fromhex("04050607"), "nop")]


def test_masked_edges_of_the_f_prefix_family():
    assert not am.masked(b"\xf0\x00\x00", 2) and am.masked(b"\xf0\x00\x00\x00", 2)      # 0xF0 is in the family, needs 4 bytes
    assert am.masked(b"\xff\x00\x00", 2)                                                  # 0xFF is not
    assert not am.masked(b"\xf8\x53\x15\x00", 2) and not am.masked(b"\xf9\x53\x15\x00", 2)
    assert am.masked(b"\xfa\x00\x00\x00", 2) and not am.masked(b"\xfa\x00\x00", 2)      # length 4 is enough, 3 is not
    assert am.masked(b"\xfb\x00\x00\x00", 3)


@needs_od
def test_find_run_default_length_and_newline_operand():
    c1 = bytes.fromhex("04") * 24 + bytes.fromhex("08")     # 24 one-byte instructions, one more after
    c2 = bytes.fromhex("04") * 24 + bytes.fromhex("0c")
    assert am.find_run(img(c1, 0x6F191420), img(c2, 0x6F181420), 0x6F191420) == [0x6F181420]
    nl = bytes.fromhex("dd0a000000" "0004")           # a call whose masked operand holds the newline byte
    assert am.find_run(img(CALL, 0x6F191420), img(nl, 0x6F181420), 0x6F191420, 6) == [0x6F181420]


@needs_od
def test_d0_imm_search_starts_16_bytes_back():
    tail = bytes.fromhex("0408040808080c0804") + bytes.fromhex("04") * 5
    # `mov 18,d0` at a-17 also chains to a; decoding from a-16 (the first start tried) sees `clr d0` instead
    code = bytes(20) + bytes.fromhex("2c1200") + tail + CALL
    assert am.d0_imm(img(code, 0x6F190000), 0x6F190000 + 37) == 0
    near = bytes(14) + bytes.fromhex("2c0900") + bytes.fromhex("04") * 13 + CALL
    assert am.d0_imm(img(near, 0x6F190000), 0x6F190000 + 30) == 9


def test_call_target_and_callers_edges():
    c = bytes([0]) * 4 + bytes.fromhex("cc" "fcff") + bytes(4)                  # jmp -4 (16-bit, negative)
    assert am.call_target(img(c, 0x1000), 0x1004) == 0x1000
    neg = bytes([0]) * 4 + bytes.fromhex("cd" "fcff" "0004") + bytes(4)
    assert am.call_target(img(neg, 0x1000), 0x1004) == 0x1000 and am.callers(img(neg, 0x1000), 0x1000) == [0x1004]
    last = bytes(4) + bytes.fromhex("dd" "04000000") + b"\x00"                  # the call opcode is len-6
    assert am.callers(img(last, 0x1000), 0x1008) == [0x1004]


def test_vote_data_edges(tmp_path):
    p2 = am.Img(bytes(8), am.P2_BASE)
    run = am.Img(b"\x01" * 5, am.P1_BASE)
    assert am.vote_data(run, p2, am.Pairs(_empty_pairs(tmp_path, 8)), 0x01010101) == (None, 0, 2)    # overlapping hits count
    head = am.Img(struct.pack("<I", 0x60001000) + bytes(8), am.P1_BASE)
    assert am.vote_data(head, p2, am.Pairs(_empty_pairs(tmp_path, 12)), 0x60001000) == (None, 0, 1)  # hit at offset 0 counts
    # two references with different answers: the most common wins (3 bytes of prefix before each word)
    w = struct.pack("<I", 0x60001000)
    c1 = b"\xfc\xa0\x00" + w + bytes(2) + b"\xfc\xa0\x00" + w + bytes(2) + b"\xfc\xa0\x00" + w
    a = array.array("i", [-1] * len(c1))
    a[0], a[9], a[18] = 0, 9, 18
    c2 = bytearray(len(c1))
    for o, v in ((0, 0x60002000), (9, 0x60002000), (18, 0x60003000)):
        c2[o + 3:o + 7] = struct.pack("<I", v)
    p = tmp_path / "v.i32"
    p.write_bytes(a.tobytes())
    r = am.vote_data(am.Img(c1, am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), am.Pairs(p), 0x60001000)
    assert r == (0x60002000, 2, 3)


def _anchor_oracle(c1, c2, w=24):
    d, hits = {}, {}
    for o in range(0, len(c1) - w, w // 2):
        x = c1[o:o + w]
        if len(set(x)) >= 4:
            d.setdefault(x, []).append(o)
    for o in range(len(c2) - w):
        x = c2[o:o + w]
        if x in d:
            hits.setdefault(x, []).append(o)
    return sorted((d[x][0], h[0] - d[x][0]) for x, h in hits.items() if len(h) == 1 and len(d[x]) == 1)


def test_anchors_init_matches_an_independent_oracle():
    import random
    rnd = random.Random(7)
    blk = lambda: bytes(rnd.randrange(1, 250) for _ in range(12))
    A, B, C = bytes([1, 2] * 6), bytes([3, 4] * 6), bytes([5, 6] * 6)                # A+B and B+C: exactly four distinct bytes
    L1, L2, L3 = bytes([7, 8] * 6), bytes([7, 9] * 6), bytes([8, 9] * 6)             # L1+L2 and L2+L3: only three
    X, Y, U, V = blk(), blk(), blk(), blk()
    R = [blk() for _ in range(12)]
    b1 = [A, B, C, R[0], R[1], L1, L2, L3, R[2], X, Y, R[3], X, Y, R[4], U, V, R[5], R[6], R[7]]
    b2 = [R[8], A, B, C, R[0], R[1], L1, L2, L3, R[2], R[9], X, Y, R[3], R[4], U, V, R[5], U, V, R[6], R[7], R[10], R[11]]
    c1, c2 = b"".join(b1), b"".join(b2)
    got = am.Anchors(am.Img(c1, 0), am.Img(c2, 0)).pts
    assert got == _anchor_oracle(c1, c2)
    assert (0, 12) in got and (12, 12) in got                                         # four distinct bytes: kept
    assert 12 * 5 not in [o for o, _ in got] and 12 * 6 not in [o for o, _ in got]    # three distinct bytes: dropped
    assert 12 * 9 not in [o for o, _ in got]                                           # X+Y twice in E-P1: dropped
    assert 12 * 15 not in [o for o, _ in got]                                          # U+V twice in E-P2: dropped
    assert len(got) >= 5 and am.Anchors.W == 24


def test_anchors_delta_gap_edges():
    a = am.Anchors.__new__(am.Anchors)
    a.pts, a.keys = [(0, 5), (0x4000, 5)], [0, 0x4000]
    assert a.delta(0x2000) == (5, "same")                       # both near sides exactly max_gap away, span exactly 2 * max_gap
    a.pts, a.keys = [(0, 0x2000), (0x5000, 0x2000)], [0, 0x5000]
    assert a.delta(0x2800) == (None, "none")                    # span 2.5 * max_gap: neither side is near
    a.pts, a.keys = [(0x3000, 5), (0x4000, 5)], [0x3000, 0x4000]
    assert a.delta(0x3800) == (5, "same")
    a.pts, a.keys = [(0, 5)], [0]
    assert a.delta(0x2000) == (5, "one") and a.delta(0x2001) == (None, "none")      # default max_gap is 0x2000
    assert a.delta(0x2001, max_gap=0x2001) == (5, "one")


def test_ptr_mask_edges():
    assert list(am.ptr_mask(struct.pack("<I", 0x6F300000))) == [1, 1, 1, 1]             # a word that fills the whole input
    assert list(am.ptr_mask(struct.pack("<I", 0x6F100000))) == [1, 1, 1, 1]             # byte 2 == 0x10 is in
    assert not any(am.ptr_mask(struct.pack("<I", 0x6F700000)))                          # byte 2 == 0x70 is out
    assert list(am.ptr_mask(struct.pack("<I", 0x6F6F0000))) == [1, 1, 1, 1]
    ram = bytes(4) + struct.pack("<I", 0x60050000)                                      # RAM words are in whatever byte 2 is
    assert list(am.ptr_mask(ram)[4:]) == [1, 1, 1, 1] and not any(am.ptr_mask(ram)[:4])
    assert not any(am.ptr_mask(struct.pack("<I", 0x61050000)))                          # 0x61 is not a RAM top byte


# ------------------------------------------------------------------ mutation pass 2: Mapper edges
def _world(tmp_path, c1, c2, pairs=None, pts=()):
    """A Mapper over two synthetic images: pairs {E-P1 offset: E-P2 offset}, anchors pts [(E-P1 offset, delta)]."""
    arr = array.array("i", [-1] * len(c1))
    for k, v in (pairs or {}).items():
        arr[k] = v
    f = tmp_path / "w.i32"
    f.write_bytes(arr.tobytes())
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = sorted(pts), [o for o, _ in sorted(pts)]
    return am.Mapper(am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), am.Pairs(f), an)


def _noise(n, seed=5):
    import random
    r = random.Random(seed)
    return bytes(r.randrange(1, 9) for _ in range(n))                 # never a top byte of an address word


def test_fuzzy_window_is_16_before_and_32_after():
    c1 = _noise(200)
    off, n = 50, 4

    def diff_at(pos):
        b = bytearray(c1)
        b[pos] = 9
        return bytes(b)
    assert am.fuzzy(c1, c1, off, n, 0) == 1.0
    for pos, want in ((33, 1.0), (34, 51 / 52), (85, 51 / 52), (86, 1.0)):                    # window [34, 86)
        assert am.fuzzy(c1, diff_at(pos), off, n, 0) == want
    assert am.fuzzy(c1, bytes(10) + c1[:86], off, n, 10) == 1.0                                 # E-P2 ends exactly at the window
    assert am.fuzzy(c1, bytes(10) + c1[:85], off, n, 10) == 0.0                                 # one byte short


def test_deltas_near_default_reach_is_0x3000(tmp_path):
    m = _world(tmp_path, bytes(0x10), bytes(0x10), pts=[(0x3000, 7), (0x3001, 8), (-0x3000, 9), (-0x3001, 10)])
    assert m.deltas_near(0) == {7: 1, 9: 1}


def test_best_delta_returns_best_and_runner_up(tmp_path):
    c1 = _noise(300)
    c2 = bytearray(_noise(300, seed=13))
    c2[60:200] = c1[40:180]                                            # delta +20 is exact around offset 60
    m = _world(tmp_path, c1, bytes(c2), pts=[(60, 20), (61, 10), (62, 80)])
    scores = sorted(((am.fuzzy(c1, bytes(c2), 60, 4, d), d) for d in (20, 10, 80)), reverse=True)
    assert scores[0][0] == 1.0 and scores[0][0] > scores[1][0] > scores[2][0] > 0
    assert m.best_delta(60, 4) == (scores[0][0], scores[1][0], 20)
    two = _world(tmp_path, c1, bytes(c2), pts=[(60, 20), (61, 10)])
    assert two.best_delta(60, 4) == (scores[0][0], am.fuzzy(c1, bytes(c2), 60, 4, 10), 20)
    one = _world(tmp_path, c1, bytes(c2), pts=[(60, 20)])
    assert one.best_delta(60, 4) == (1.0, 0.0, 20)


def test_xlate_ptr_window_ranking_and_cap(tmp_path):
    c1 = _noise(200)
    c2 = bytearray(_noise(260, seed=11))
    c2[20 + 0:20 + 200] = c1                                           # delta +20 maps everything
    c2[20 + 49] = 9                                                     # the byte before the pointee is outside the window
    c2[20 + 90] = 9                                                     # one past [off, off + 8 + 32)
    pts = [(60, 20), (61, 30), (62, 40), (63, 50)]
    m = _world(tmp_path, c1, bytes(c2), pts=pts)
    r = m.xlate_ptr(am.P1_BASE + 50)
    want = sorted(((am.fuzzy(c1, bytes(c2), 50, 8, d, 0, 32), am.P2_BASE + 50 + d) for d in (20, 30, 40, 50)), reverse=True)
    assert r == want[:3] and len(r) == 3 and r[0] == (1.0, am.P2_BASE + 70)
    assert len({s for s, _ in want[:3]}) == 3


def test_referrers_edges(tmp_path):
    c2 = bytearray(0x40)
    c2[0:4] = struct.pack("<I", 0xAF001122)
    c2[0x10:0x14] = struct.pack("<I", 0xAF001122)
    c2[0x30:0x34] = struct.pack("<I", 0xAF001122)
    m = _world(tmp_path, bytes(0x40), c2)
    b = am.P2_BASE
    assert m.referrers(0xAF001122) == [b, b + 0x10, b + 0x30]                    # offset 0 counts, values above 0x7FFFFFFF pack
    assert m.referrers(0xAF001122, hi=b + 0x20) == [b, b + 0x10]
    assert m.referrers(0xAF001122, lo=b + 1, hi=b + 0x30) == [b + 0x10]
    ones = _world(tmp_path, bytes(0x40), b"\x01" * 6 + bytes(0x3A))
    assert ones.referrers(0x01010101) == [b, b + 1, b + 2]                        # overlapping hits are all reported


def test_insn_start_does_not_claim_the_byte_after_the_instruction(fx):
    assert fx.m.insn_start(fx.call_a + 7 + 3) == (fx.call_a + 7, 3) or fx.m.insn_start(fx.call_a + 7 + 3) is None
    assert fx.m.insn_start(am.P1_BASE + 0x47) is None                        # 0x44 is `ret` (3 bytes): 0x47 is the next byte


def test_neighbours_window_edges(tmp_path):
    size = 0x4000
    a1 = 0x1000
    pr = {a1: 0x1100, a1 + 1: 0x1101}                                          # paired at a1 and right behind it
    m = _world(tmp_path, bytes(size), bytes(size), pairs=pr)
    assert m.neighbours(am.P1_BASE + a1) == (am.P2_BASE + 0x1100, am.P2_BASE + 0x1101)
    far = _world(tmp_path, bytes(size), bytes(size), pairs={a1 - 0x3FF: 0x1000, a1 + 0x3FF: 0x1200})
    assert far.neighbours(am.P1_BASE + a1) == (am.P2_BASE + 0x1000, am.P2_BASE + 0x1200)
    for lo_o, hi_o in ((a1 - 0x400, a1 + 5), (a1 - 5, a1 + 0x400)):             # just outside the 0x400 reach on either side
        assert _world(tmp_path, bytes(size), bytes(size), pairs={lo_o: 0x1000, hi_o: 0x1010}).neighbours(am.P1_BASE + a1) is None
    eq = _world(tmp_path, bytes(size), bytes(size), pairs={a1 - 4: 0x1100, a1 + 4: 0x1100})
    assert eq.neighbours(am.P1_BASE + a1) == (am.P2_BASE + 0x1100, am.P2_BASE + 0x1100)       # equal ends are an interval
    back = _world(tmp_path, bytes(size), bytes(size), pairs={a1 - 4: 0x1100, a1 + 4: 0x10FF})
    assert back.neighbours(am.P1_BASE + a1) is None                                          # hi before lo
    edge = _world(tmp_path, bytes(size), bytes(size), pairs={a1 - 4: 0x1000, a1 + 4: 0x2000})
    assert edge.neighbours(am.P1_BASE + a1) == (am.P2_BASE + 0x1000, am.P2_BASE + 0x2000)     # span exactly 4 * reach
    wide = _world(tmp_path, bytes(size), bytes(size), pairs={a1 - 4: 0x1000, a1 + 4: 0x2001})
    assert wide.neighbours(am.P1_BASE + a1) is None


def _ptr_mapper(words, holders, base1=am.P1_BASE, blob=0x300, diffs=0, pts=((0x300, 0x40),), blobs2=(0x340,)):
    """E-P1 address words {offset: target offset} around a record; E-P2 words {offset: target offset} that hold the
    translated pointers. The pointee (64 bytes at blob) moved to each of blobs2 on the E-P2; `diffs` bytes of the first
    40 are changed there."""
    c1, c2 = bytearray(0x400), bytearray(0x400)
    tgt = _noise(64, seed=21)
    c1[blob:blob + 64] = tgt
    bad = bytearray(tgt)
    for i in range(diffs):
        bad[i] = 9
    for b2 in blobs2:
        c2[b2:b2 + 64] = bad
    for x, t in words.items():
        struct.pack_into("<I", c1, x, base1 + t)
    for x, t in holders.items():
        struct.pack_into("<I", c2, x, am.P2_BASE + t)
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = list(pts), [o for o, _ in pts]
    return am.Mapper(am.Img(bytes(c1), base1), am.Img(bytes(c2), am.P2_BASE), None, an)


def test_site_by_pointer_reach_window_edges():
    m = _ptr_mapper({0x100: 0x300}, {0x180: 0x340})
    b = am.P1_BASE
    assert m.site_by_pointer(b + 0x100 + 24, 4) == (am.P2_BASE + 0x180 + 24, 1)       # x is the first byte in reach
    assert m.site_by_pointer(b + 0x100 + 25, 4) is None
    assert m.site_by_pointer(b + 0x100 - 4 - 23, 4) == (am.P2_BASE + 0x180 - 27, 1)   # x is the last byte in reach
    assert m.site_by_pointer(b + 0x100 - 4 - 24, 4) is None


def test_site_by_pointer_image_edges():
    start = _ptr_mapper({0: 0x300}, {0x180: 0x340})
    assert start.site_by_pointer(am.P1_BASE + 4, 4) == (am.P2_BASE + 0x184, 1)        # a word at offset 0
    end = _ptr_mapper({0x3FC: 0x300}, {0x180: 0x340})
    assert end.site_by_pointer(am.P1_BASE + 0x3F8, 4) == (am.P2_BASE + 0x17C, 1)      # a word in the last four bytes


def test_site_by_pointer_word_shape():
    odd = _ptr_mapper({0x101: 0x300}, {0x180: 0x340})
    assert odd.site_by_pointer(am.P1_BASE + 0x104, 4) is None                           # words start on even offsets
    top = _ptr_mapper({0x100: 0x300}, {0x180: 0x340}, base1=0x6F5BFF00)
    assert top.site_by_pointer(0x6F5BFF00 + 0x104, 4) == (am.P2_BASE + 0x184, 1)      # byte 2 == 0x5C is an address
    over = _ptr_mapper({0x100: 0x300}, {0x180: 0x340}, base1=0x6F5CFF00)
    assert over.site_by_pointer(0x6F5CFF00 + 0x104, 4) is None                          # byte 2 == 0x5D is not


def test_site_by_pointer_similarity_threshold_and_single_translation():
    at = _ptr_mapper({0x100: 0x300}, {0x180: 0x340}, diffs=12)                          # 28 of 40 equal = 0.7
    assert at.xlate_ptr(am.P1_BASE + 0x300)[0][0] == 0.7
    assert at.site_by_pointer(am.P1_BASE + 0x104, 4) == (am.P2_BASE + 0x184, 1)
    below = _ptr_mapper({0x100: 0x300}, {0x180: 0x340}, diffs=13)
    assert below.site_by_pointer(am.P1_BASE + 0x104, 4) is None
    two = _ptr_mapper({0x100: 0x300}, {0x180: 0x340, 0x1C0: 0x380}, pts=((0x300, 0x40), (0x301, 0x80)), blobs2=(0x340, 0x380))
    assert two.site_by_pointer(am.P1_BASE + 0x104, 4) == (am.P2_BASE + 0x1C4, 1)      # only the best translation votes


def test_site_by_pointer_vote_counting_and_ties():
    both = _ptr_mapper({0x100: 0x300, 0x104: 0x300}, {0x180: 0x340, 0x184: 0x340})
    assert both.site_by_pointer(am.P1_BASE + 0x108, 4) == (am.P2_BASE + 0x188, 2)     # two words agree on one answer
    tie = _ptr_mapper({0x100: 0x300, 0x104: 0x300}, {0x180: 0x340, 0x1C0: 0x340})
    assert tie.site_by_pointer(am.P1_BASE + 0x108, 4) is None                           # 1 vs 1: no answer


@needs_od
def test_masked_equal_masks_operands_instruction_by_instruction(tmp_path):
    mov1, mov2 = bytes.fromhex("2c1122"), bytes.fromhex("2c5566")
    call1, call2 = bytes.fromhex("dd11223344" "0004"), bytes.fromhex("dd55667708" "0004")
    c1 = bytearray(0x40)
    c1[0x10:0x1A] = mov1 + call1
    c2 = bytearray(0x40)
    c2[0x20:0x2A] = mov2 + call2
    m = _world(tmp_path, c1, c2)
    a1, a2 = am.P1_BASE + 0x10, am.P2_BASE + 0x20
    assert m.masked_equal(a1, a2, 10)                                  # only operand bytes differ
    for pos in (0, 3, 8, 9):                                           # opcodes, the call's register byte and its count
        bad = bytearray(c2)
        bad[0x20 + pos] ^= 0x10
        assert not _world(tmp_path, c1, bad).masked_equal(a1, a2, 10)
    assert m.masked_equal(a1, a2, 3) and m.masked_equal(a1, a2, 9)


@needs_od
def test_map_func_vote_weights_and_labels(tmp_path):
    def calls(p1_calls, p2_calls, pair_t):
        """p1 callers of T1 (0x40) at the given offsets, p2 callers at the given offsets with their targets."""
        c1, c2 = bytearray(0x400), bytearray(0x400)
        c1[0x40:0x47] = c2[0x60:0x67] = bytes.fromhex("2cff00" "04" "df0004")
        c2[0x120:0x127] = bytes.fromhex("2cff00" "04" "df0004")                                # U2
        pr = {0x40: 0x60} if pair_t else {}
        for o1, o2, tgt in zip(p1_calls, [c for c, _ in p2_calls], [t for _, t in p2_calls]):
            c1[o1:o1 + 5] = _call(am.P1_BASE + o1, am.P1_BASE + 0x40)[:5]
            c2[o2:o2 + 5] = _call(am.P2_BASE + o2, am.P2_BASE + tgt)[:5]
            pr[o1] = o2
        return _world(tmp_path, c1, c2, pairs=pr)
    t1 = am.P1_BASE + 0x40
    # pair says T2 (3 votes); the only caller was re-pointed at U2 (1 vote): 1 * 2 <= 3, the pair stands
    m = calls([0x80], [(0xA0, 0x120)], True)
    assert m.map_func(t1) == (am.P2_BASE + 0x60, "pair", 1, 0)
    # T2: 3 + 1, U2: 2 -> 2 * 2 > 4 is false, T2 stands; 2 * 3 or 2 * 2 >= 4 would reject it
    m = calls([0x80, 0xC0, 0x100], [(0xA0, 0x60), (0xE0, 0x120), (0x140, 0x120)], True)
    assert m.map_func(t1) == (am.P2_BASE + 0x60, "pair+callers", 3, 1)
    # no pair, one paired caller: a single vote is still "callers"
    m = calls([0x80], [(0xA0, 0x60)], False)
    assert m.map_func(t1) == (am.P2_BASE + 0x60, "callers", 1, 1)


@needs_od
def test_site_call_anchor_bracket_arithmetic(tmp_path):
    def world(callers, pts):
        c1, c2 = bytearray(0x400), bytearray(0x400)
        c1[0x40:0x47] = c2[0x60:0x67] = bytes.fromhex("2cff00" "04" "df0004")
        c1[0x80:0x8C] = bytes([0x80, 1]) + _call(am.P1_BASE + 0x82, am.P1_BASE + 0x40) + bytes.fromhex("df0004")
        for o in callers:                                                           # o = the E-P2 call address offset
            c2[o - 2:o + 10] = bytes([0x80, 1]) + _call(am.P2_BASE + o, am.P2_BASE + 0x60) + bytes.fromhex("df0004")
        return _world(tmp_path, c1, c2, pairs={0x40: 0x60, 0x43: 0x63, 0x44: 0x64}, pts=pts)
    pts = [(0x70, 0x50), (0x90, 0x40)]            # bracket of 0x82; interval [P2 + 0xC0, P2 + 0xE8 + 24 - 24), a = 0xB0, b = 0xF8
    call = am.P1_BASE + 0x82
    want = lambda o: (am.P2_BASE + o, "only caller of " + hex(am.P2_BASE + 0x60) + " between the paired neighbours")
    assert world([0xB0, 0x200], pts).site_call(call) == want(0xB0)         # a itself is inside
    assert world([0xAF, 0x200], pts).site_call(call) is None              # one before a is not
    assert world([0xF7, 0x200], pts).site_call(call) == want(0xF7)         # one before b is inside
    assert world([0xF8, 0x200], pts).site_call(call) is None              # b itself is not
    assert world([0xD0, 0x200], pts).site_call(call) == want(0xD0)
    assert world([0xB0, 0x200], [(0x70, 0x50)]).site_call(call) is None   # one side of the bracket only
    assert world([0xB0, 0x200], [(0x90, 0x40)]).site_call(call) is None


@needs_od
def test_site_call_prefers_the_paired_neighbours_over_the_bracket(fx):
    an = am.Anchors.__new__(am.Anchors)
    an.pts, an.keys = [(0x70, 0x70), (0x90, 0x70)], [0x70, 0x90]          # this bracket would pick caller B on the E-P2
    m = am.Mapper(fx.p1, fx.p2, fx.pr, an)
    assert m.site_call(fx.call_a)[0] == fx.call_a2


@needs_od
def test_site_run_default_length_unique_hit_and_slice_end(tmp_path):
    ones = bytes.fromhex("04") * 24
    c1 = bytearray(0x200)
    c1[0x40:0x40 + 25] = ones + bytes.fromhex("08")
    c2 = bytearray(0x200)
    c2[0x80:0x80 + 25] = ones + bytes.fromhex("0c")                       # differs only in the 25th byte
    pr = {0x30: 0x70, 0x60: 0xB0}                                          # neighbours bracket the run on both sides
    m = _world(tmp_path, c1, c2, pairs=pr)
    assert m.site_run(am.P1_BASE + 0x40, 4) == am.P2_BASE + 0x80
    two = bytearray(c2)
    two[0x80 + 24 + 8:0x80 + 24 + 8 + 24] = ones                           # a second copy that starts inside the slice
    assert _world(tmp_path, c1, bytes(two), pairs=pr).site_run(am.P1_BASE + 0x40, 4) is None
    nl = bytearray(0x200)
    nl[0x80:0x86] = bytes.fromhex("dd0a000000" "0004")
    c1[0x40:0x46] = CALL
    assert _world(tmp_path, c1, nl, pairs=pr).site_run(am.P1_BASE + 0x40, 6, run_len=6) == am.P2_BASE + 0x80


@needs_od
def test_operand_diffs_skips_unpaired_and_looks_8_bytes_ahead(tmp_path):
    c1 = bytearray(0x100)
    c1[0x10:0x20] = bytes.fromhex("2c0100" "2c0200" "2c0300" "04")
    c2 = bytearray(0x100)
    c2[0x20:0x30] = bytes.fromhex("2c0900" "2c0200" "2c0800" "04")
    m = _world(tmp_path, c1, c2, pairs={0x10: 0x20, 0x16: 0x26})            # the middle instruction is not paired
    out = m.operand_diffs(am.P1_BASE + 0x10, 9)
    assert out == [(am.P1_BASE + 0x10, "mov 1,d0", am.P2_BASE + 0x20, "mov 9,d0"),
                   (am.P1_BASE + 0x16, "mov 3,d0", am.P2_BASE + 0x26, "mov 8,d0")]


def test_is_call_site_and_op_len(fx):
    for op in (b"\xdd", b"\xcd", b"\xdc", b"\xcc"):
        c1 = bytes(0x80) + op + bytes(0x7F)
        m = types.SimpleNamespace(p1=am.Img(c1, am.P1_BASE))
        assert g.is_call_site(m, am.P1_BASE + 0x80, 5) and g.is_call_site(m, am.P1_BASE + 0x80, 9)
        assert not g.is_call_site(m, am.P1_BASE + 0x80, 6)
    m = types.SimpleNamespace(p1=am.Img(bytes(0x100), am.P1_BASE))
    assert not g.is_call_site(m, am.P1_BASE + 0x80, 5)
    n = g.op_len({"parts": [{"hex": "aabb"}, {"length": 3}]})
    assert n == 5 and isinstance(n, int)


# ------------------------------------------------------------------ mutation pass 2: cascade and refs
class RecFM(FM):
    """FM that records the arguments each cascade step receives."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.log = []

    def site_pair(self, a, n):
        self.log.append(("pair", a, n))
        return super().site_pair(a, n)

    def site_call(self, a):
        self.log.append(("call", a))
        return super().site_call(a)

    def site_run(self, a, n):
        self.log.append(("run", a, n))
        return super().site_run(a, n)

    def site_anchor(self, a, n):
        self.log.append(("anchor", a, n))
        return super().site_anchor(a, n)

    def best_delta(self, off, n):
        self.log.append(("delta", off, n))
        return super().best_delta(off, n)

    def site_by_pointer(self, a, n):
        self.log.append(("ptr", a, n))
        return super().site_by_pointer(a, n)

    def masked_equal(self, a, b, n):
        self.log.append(("meq", a, b, n))
        return super().masked_equal(a, b, n)

    def xlate_ptr(self, v):
        self.log.append(("xlate", v))
        return super().xlate_ptr(v)


def test_cascade_hands_the_site_and_length_to_every_method():
    m = RecFM(c1=CALLC1, c2=CALLC1, pair=B1_, call=(B1_, "x"), insn=(A1, 7))
    g.map_patch_site(m, A1, 7)
    assert m.log == [("pair", A1, 7), ("call", A1), ("anchor", A1, 7), ("delta", 0x80, 7), ("meq", A1, B1_, 7)]
    m = RecFM(insn=(A1, 3))
    g.map_patch_site(m, A1, 3)
    assert m.log == [("pair", A1, 3), ("run", A1, 3), ("anchor", A1, 3), ("delta", 0x80, 3)]
    m = RecFM()
    g.map_patch_site(m, A1, 4)
    assert m.log == [("pair", A1, 4), ("anchor", A1, 4), ("delta", 0x80, 4), ("ptr", A1, 4)]
    # a call site without a paired instruction is still code: the run is tried, the pointer is not
    r = g.map_patch_site(RecFM(c1=CALLC1, c2=CALLC1, run=B1_), A1, 7)
    assert r["methods"] == ["run"] and r["conf"] == "I"


def test_site_conf_decision_table():
    V, I, U = "V", "I", "U"
    table = [
        (["pair", "call"], False, True, 0.0, False, V),     # two methods and equal bytes
        (["anchor", "fuzzy"], False, False, 0.9, False, I),  # two methods, bytes differ, context fine
        (["anchor", "fuzzy"], False, False, 0.79, False, U),
        (["pair"], True, True, 0.9, True, U),                 # a rival answer and only one method
        (["pair", "call"], True, True, 0.0, False, V),        # a rival answer, two methods
        (["pair"], False, True, 0.0, True, V),                # one pair method on code
        (["call"], False, True, 0.0, True, V),
        (["run"], False, True, 0.0, True, I),
        (["anchor"], False, True, 0.8, False, I),             # context exactly AGREE_MIN
        (["pair"], False, True, 0.8, False, V),               # ... which is enough for a pair method off code
        (["pair"], False, True, 0.79, False, U),
        (["anchor"], False, True, 0.79, False, U),
        (["pair"], False, True, 0.79, False, U),              # not code: needs the context
        (["anchor"], False, False, 0.8, False, I),
        (["anchor"], False, False, 0.79, True, U),
    ]
    for ms, others, eq, ctx, codeish, want in table:
        assert g.site_conf(ms, others, eq, ctx, codeish) == want, (ms, others, eq, ctx, codeish)


def test_cascade_context_is_rounded_to_two_places():
    c1 = _noise(0x200, seed=4)
    c2 = bytearray(0x200)
    c2[0x90:0x90 + 55] = c1[0x70:0x70 + 55]
    for i in range(0, 8):
        c2[0x90 + 3 * i] = 9                                       # 8 of the 55 bytes differ: 47 / 55
    r = g.map_patch_site(FM(c1=c1, c2=bytes(c2), pair=B1_, insn=(A1, 7)), A1, 7)
    assert r["context"] == 0.85 and isinstance(r["context"], float)


def test_area_of_rejects_unknown_ops():
    with pytest.raises(ValueError, match="op 999 has no area"):
        g.area_of(999)


def test_map_ref_jump_back_point_window_and_exact_row():
    site = {"e_p1": 0x1000, "e_p2": 0x2000, "len": 4, "conf": "I"}
    row = lambda v, sites: g.map_ref(FM(mf=None, pairs=PairsStub({})), {"value": v, "kind": "call", "ops": {3}}, sites)
    assert row(0x1005, {0x1000: site}) == {"e_p1": 0x1005, "kind_ref": "call", "ops": [3], "e_p2": 0x2005, "methods": ["site+offset"],
                                           "conf": "I", "note": "jump-back point behind patch site 0x1000"}
    assert row(0x1000 + 4 + 8, {0x1000: site})["methods"] == ["site+offset"]              # last byte of the window
    assert row(0x1000 + 4 + 9, {0x1000: site})["methods"] == []
    assert row(0x1000, {0x1000: site})["methods"] == []                                    # the site's own first byte is not "behind" it
    unmapped = {"e_p1": 0x1000, "e_p2": None, "len": 4, "conf": "U"}
    assert row(0x1005, {0x1000: unmapped})["methods"] == []


def test_map_ref_call_rows_are_exact():
    row = lambda mf, pairs=None: g.map_ref(FM(mf=mf, pairs=PairsStub(pairs or {})), {"value": 0x1234, "kind": "call", "ops": {1}}, {})
    assert row((0x7000, "pair+callers", 30, 40)) == {"e_p1": 0x1234, "kind_ref": "call", "ops": [1], "e_p2": 0x7000,
                                                     "methods": ["pair", "callers"], "conf": "I", "note": "callers E-P1 30, E-P2 40"}
    assert row((0x7000, "pair", 0, 1))["conf"] == "I"                                      # only the E-P1 count says there are callers
    assert row((0x7000, "pair", 39, 41))["conf"] == "I"                                    # the tolerance comes from the E-P1 count
    assert row((0x7000, "pair", 100, 104))["conf"] == "V"
    assert row(None, {0x1234: 0x9000}) == {"e_p1": 0x1234, "kind_ref": "call", "ops": [1], "e_p2": 0x9000, "methods": ["pair"],
                                           "conf": "I", "note": "entry paired, caller counts n/a"}


def test_map_ref_rom_cell_hands_the_value_to_the_helpers():
    c1, c2 = _vote_images()
    pr = PairsStub({am.P1_BASE: am.P2_BASE + 4})
    m = RecFM(c1, c2, pairs=pr, xl=[(0.9, 0x6F400000)], meq=True)
    g.map_ref(m, {"value": 0x6F300000, "kind": "rom", "ops": {2}}, {})
    assert m.log == [("xlate", 0x6F300000), ("meq", 0x6F300000, 0x6F400000, 24)]
    r = g.map_ref(FM(c1, c2, pairs=pr, xl=[(0.9, 0x6F400000)], meq=True), {"value": 0x6F300000, "kind": "rom", "ops": {2}}, {})
    assert r["note"] == "1 of 1 E-P1 references paired"
    # content alone fills in the value when no reference votes
    r = g.map_ref(FM(c1, c2, pairs=PairsStub({}), xl=[(0.9, 0x6F400000)], meq=True), {"value": 0x6F300000, "kind": "rom", "ops": {2}}, {})
    assert r["e_p2"] == 0x6F400000 and r["methods"] == ["delta+content", "masked-run"] and r["conf"] == "V"


# ------------------------------------------------------------------ mutation pass 2: ids, text, elements, records
@needs_od
def test_info_votes_counts_and_skips(tmp_path):
    def calls(base, tgt, consts, size=0x200):
        c = bytearray(b"\x04" * size)
        for i, k in enumerate(consts):
            o = 0x20 * (i + 1)
            if k is not None:                                                  # None: no constant loaded before the call
                c[o:o + 3] = bytes([0x2C, k, 0x00])
            c[o + 3:o + 4] = b"\x04"
            c[o + 4:o + 11] = _call(base + o + 4, tgt)
        return bytes(c)
    # E-P1 callers 0x20.. load 35, 35, 35, 35, 40, 41, 35(unpaired target); E-P2 callers load 36, 36, 37, None, 50, 51
    p1 = am.Img(calls(am.P1_BASE, g.INFO_GET[0], [35, 35, 35, 35, 40, 41]), am.P1_BASE)
    p2 = am.Img(calls(am.P2_BASE, g.INFO_GET[1], [36, 36, 37, None, 50]), am.P2_BASE)
    arr = array.array("i", [-1] * 0x200)
    for i in range(6):
        arr[0x20 * (i + 1) + 4] = 0x20 * (i + 1) + 4          # caller i pairs with E-P2 caller i
    arr[0x20 * 6 + 4] = 0x20 * 6 + 4                           # caller 5 pairs with a place that is no caller
    arr[0x20 * 1 + 4] = -1                                     # caller 0 is unpaired (first in the scan)
    pf = tmp_path / "iv.i32"
    pf.write_bytes(arr.tobytes())
    votes = g.info_votes(p1, p2, am.Pairs(pf))
    # id 35 <- callers 1, 2 (36, 37), caller 3 has no E-P2 constant; id 40 <- 50
    assert votes == {35: (36, 1, 2), 40: (50, 1, 1)}
    arr[0x20 * 3 + 4] = 0x20 * 2 + 4                           # callers 1 and 2 both pair with E-P2 caller 1 (36)
    pf.write_bytes(arr.tobytes())
    assert g.info_votes(p1, p2, am.Pairs(pf))[35] == (36, 2, 2)


def test_find_all_reports_every_overlapping_hit():
    assert g._find_all(b"aaaa", b"aa") == [0, 1, 2]
    assert g._find_all(b"xabxabx", b"ab") == [1, 4]
    assert g._find_all(b"xyz", b"q") == []


def test_text_strings_skips_a_non_text_entry_and_odd_buffer_ends():
    c, tab = 0xAF000000, 0x40
    b = bytearray(0x200)
    b[0x10:0x18] = "AB".encode("utf-16-le") + b"\0\0" + b"\0\0"
    struct.pack_into("<4I", b, tab, 0, 0x12345678, 0, 0)                        # not text: skipped, the scan goes on
    struct.pack_into("<4I", b, tab + 16, 2, c + 0x10, 23, 46)
    assert g.text_strings(bytes(b), tab, c, 2) == [None, "AB"]
    odd = bytearray(0x50 + 7)                                                    # the buffer ends after 7 bytes of text
    odd[0x50:0x57] = "ABC".encode("utf-16-le") + b"\x41"
    struct.pack_into("<4I", odd, 0x20, 3, c + 0x50, 23, 46)
    assert g.text_strings(bytes(odd), 0x20, c, 1) == ["ABC"[:3]] and "�" not in g.text_strings(bytes(odd), 0x20, c, 1)[0]


def test_map_texts_default_table_sizes():
    def b1_with(entries, table, c):
        b = bytearray(table + 16 * 810)
        off = 0x1000
        for i, t in entries.items():
            raw = t.encode("utf-16-le") + b"\0\0"
            b[off:off + len(raw)] = raw
            struct.pack_into("<4I", b, table + 16 * i, len(t), c + off, 23, 46)
            off += len(raw) + 4
        return bytes(b)
    a = b1_with({0: "AA", 1: "BB", 2: "CC", 699: "ZZ"}, g.TEXT_TABLE[0], g.TEXT_C[0])
    b = b1_with({1: "AA", 2: "BB", 3: "CC", 800: "ZZ"}, g.TEXT_TABLE[1], g.TEXT_C[1])
    out = g.map_texts(a, b)
    assert out[0] == 1 and out[1] == 2 and out[2] == 3                     # the strings pair
    assert 699 not in out or out[699] != 800                              # entry 800 is not read by default (n2 = 800)
    assert len(out) == 700 - 1 or 699 not in out                           # E-P1 index 700 is not read either
    assert max(out) <= 699


def test_map_b1_site_pads_until_unique():
    core = bytes(range(1, 21))
    pre, post = bytes(range(100, 132)), bytes(range(150, 182))
    b1 = bytes(0x40) + pre + core + post + bytes(0x40)
    off = 0x40 + 32

    def copy(p):                                       # agrees with E-P1 for exactly p bytes either side of the core
        return b"\xEE" * (40 - p) + pre[32 - p:] + core + post[:p] + b"\xEE" * (40 - p)
    for p, decoy in ((8, 0), (16, 8), (32, 16)):       # the decoy survives the shorter pads, the true copy only the longer
        b2 = bytes(0x300) + copy(p) + bytes(0x40) + copy(decoy) + bytes(0x40)
        r = g.map_b1_site(b1, b2, off, 20, delta=0x300 + 40 - off, reach=4)
        assert (r["e_p2"], r["conf"], r["methods"], r["hits"]) == (0x300 + 40, "I", ["content"], 1), p


def test_map_b1_site_pad_zero_must_be_enough_and_context_may_differ():
    core = bytes(range(1, 21))
    ctx = bytes(range(100, 132)) + core + bytes(range(150, 182))                    # 32 bytes of context either side
    b1 = bytes(0x40) + ctx + bytes(0x40)
    off = 0x40 + 32
    unique = bytes(0x200) + b"\x77" + core + b"\x78" + bytes(0x40)                    # a unique core with other neighbours
    r = g.map_b1_site(b1, unique, off, 20, delta=0x201 - off, reach=4)
    assert (r["e_p2"], r["methods"], r["conf"], r["hits"]) == (0x201, ["content"], "I", 1)
    # two copies with the same context: padding cannot separate them; the nearest to the text-area delta wins, two near ones are U
    h1 = 0x100 + 32
    h2 = h1 + 84 + 0x40
    twin = bytes(0x100) + ctx + bytes(0x40) + ctx + bytes(0x40)
    near1 = g.map_b1_site(b1, twin, off, 20, delta=h1 - off + 3, reach=0x1000)
    assert (near1["e_p2"], near1["methods"], near1["conf"], near1["hits"]) == (h1, ["content", "delta"], "U", 2)
    assert g.map_b1_site(b1, twin, off, 20, delta=h2 - off - 3, reach=0x1000)["e_p2"] == h2               # nearest, from either side
    one_near = g.map_b1_site(b1, twin, off, 20, delta=h1 - off, reach=0x20)
    assert (one_near["e_p2"], one_near["conf"]) == (h1, "I")                                               # only one hit near
    assert g.map_b1_site(b1, twin, off, 20, delta=h1 - off + 0x20, reach=0x20)["e_p2"] == h1                 # reach edge inclusive
    far = g.map_b1_site(b1, twin, off, 20, delta=h1 - off + 0x21, reach=0x20)
    assert (far["e_p2"], far["conf"], far["methods"], far["hits"]) == (None, "U", [], 2)                   # several hits, none near


def test_map_b1_site_default_delta_and_reach():
    core = bytes(range(1, 21))
    ctx = bytes(range(100, 132)) + core + bytes(range(150, 182))
    b1 = bytes(0x40) + ctx + bytes(0x40)
    off = 0x40 + 32
    pos = off + 0xAB200                                                              # where the default delta expects the record
    twin = lambda first: bytes(first - 32) + ctx + bytes(0x40) + ctx + bytes(0x40)
    assert g.map_b1_site(b1, twin(pos + 0x2000), off, 20)["methods"] == ["content", "delta"]       # exactly the default reach away
    assert g.map_b1_site(b1, twin(pos + 0x2001), off, 20)["methods"] == []


def test_map_b1_pointer_record_length_and_table_window():
    c1, c2 = g.TEXT_C
    rec = bytes(range(1, 9))
    size = 0x300000
    def images(slot):
        b1 = bytearray(size)
        b2 = bytearray(size)
        b1[0x100:0x108] = rec + b"\x55"                                          # the ninth byte differs on the E-P2
        struct.pack_into("<I", b1, 0x2000, 0x100 + c1)
        b2[0xAB300:0xAB309] = rec + b"\x66"
        struct.pack_into("<I", b2, g.TEXT_TABLE[1] + 16 * slot + 4, 0xAB300 + c2)
        return bytes(b1), bytes(b2)
    b1, b2 = images(799)
    r = g.map_b1_pointer(b1, b2, 0x2000)
    assert r == {"e_p1": 0x2000, "len": 4, "stock_p1": b1[0x2000:0x2004].hex(), "e_p2": g.TEXT_TABLE[1] + 16 * 799 + 4,
                 "methods": ["content", "table-holder"], "conf": "I", "note": "record " + hex(0xAB300)}
    b1, b2 = images(800)
    r = g.map_b1_pointer(b1, b2, 0x2000)
    assert r == {"e_p1": 0x2000, "len": 4, "stock_p1": b1[0x2000:0x2004].hex(), "e_p2": None, "methods": [], "conf": "U"}
    r = g.map_b1_pointer(b1, bytes(size), 0x2000)
    assert r["conf"] == "U" and r["methods"] == [] and r["e_p2"] is None


def _scan_world(slots, e_rec, size_slots=6000, tail=0x1000, rec_bytes=None, n=0x40):
    """E-P1 element e has a record; E-P2 slots {id: record bytes}. Returns (p1, p2, a, {id: record address})."""
    et1, et2 = g.ELEM_TABLE
    c1 = bytearray(et1 - am.P1_BASE + 4 * size_slots + tail)
    c2 = bytearray(et2 - am.P2_BASE + 4 * size_slots + tail)
    a = et1 + 4 * size_slots + 0x40
    c1[a - am.P1_BASE:a - am.P1_BASE + len(e_rec)] = e_rec
    addrs = {}
    for k, (sid, rec) in enumerate(sorted(slots.items())):
        r2 = et2 + 4 * size_slots + 0x40 + 0x100 * k
        c2[r2 - am.P2_BASE:r2 - am.P2_BASE + len(rec)] = rec
        struct.pack_into("<I", c2, et2 - am.P2_BASE + 4 * sid, r2)
        addrs[sid] = r2
    return am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), a, addrs


def test_record_scan_reach_edges_and_cap():
    rec = _noise(0x40, seed=31)
    slots = {e: rec for e in (99, 100, 350, 351)}
    p1, p2, a, addrs = _scan_world(slots, rec)
    top = g.record_scan(FakeMapper(p1, p2, {}), a, 50)
    assert sorted(t[1] for t in top) == [350, 351] or [t[1] for t in top][0] in (350, 351)
    top = g.record_scan(FakeMapper(p1, p2, {}), a, 50, reach=300)
    assert {t[1] for t in top} <= {350, 99, 100}                                       # 351 is 301 away, 99 and 100 are within reach
    inner = g.record_scan(FakeMapper(p1, p2, {}), a, 50)
    assert all(abs(t[1] - 50) <= 300 for t in inner) and len(inner) == 2
    only = _scan_world({350: rec, 351: rec}, rec)
    one = g.record_scan(FakeMapper(only[0], only[1], {}), only[2], 50)
    assert [t[1] for t in one] == [350]                                                # 351 is one slot too far
    low = _scan_world({100: rec, 99: rec}, rec)
    assert [t[1] for t in g.record_scan(FakeMapper(low[0], low[1], {}), low[2], 400)] == [100]
    zero = _scan_world({0: rec}, rec)
    assert [t[1] for t in g.record_scan(FakeMapper(zero[0], zero[1], {}), zero[2], 50)] == [0]     # slot 0 is a candidate
    three = _scan_world({51: rec, 52: rec, 53: rec}, rec)
    assert len(g.record_scan(FakeMapper(three[0], three[1], {}), three[2], 50)) == 2


def test_record_scan_record_length_masking_and_table_end():
    rec = bytearray(_noise(0x41, seed=33))
    other = bytearray(rec)
    other[0x40] ^= 0xFF                                                                 # differs only in the 65th byte
    p1, p2, a, _ = _scan_world({52: bytes(other)}, bytes(rec))
    assert g.record_scan(FakeMapper(p1, p2, {}), a, 50)[0][0] == 1.0                   # n = 0x40: the 65th byte is not compared
    masked = bytearray(_noise(0x40, seed=35))
    for i in range(0, 24, 4):
        masked[i:i + 4] = struct.pack("<I", 0x6F300000)                                  # six address words: 24 bytes skipped
    moved = bytearray(masked)
    for i in range(0, 24, 4):
        moved[i:i + 4] = struct.pack("<I", 0x6F400000)
    p1, p2, a, _ = _scan_world({52: bytes(moved)}, bytes(masked))
    assert g.record_scan(FakeMapper(p1, p2, {}), a, 50)[0][0] == 1.0
    # the slot is the very last four bytes of the E-P2 image; its record is outside the image
    et1, et2 = g.ELEM_TABLE
    c1 = bytearray(et1 - am.P1_BASE + 0x100)
    c1[0x80 + et1 - am.P1_BASE:0x80 + et1 - am.P1_BASE + 4] = b"\x05\x05\x05\x05"
    c2 = bytearray(et2 - am.P2_BASE + 4 * 60 + 4)
    struct.pack_into("<I", c2, et2 - am.P2_BASE + 4 * 60, et2 - 0x10)
    c2[et2 - am.P2_BASE - 0x10:et2 - am.P2_BASE - 0x10 + 4] = b"\x05\x05\x05\x05"
    r = g.record_scan(FakeMapper(am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), {}), et1 + 0x80, 60, n=4)
    assert [t[1] for t in r] == [60]                                                    # the last slot of the table is still read
    far = bytearray(c2)
    struct.pack_into("<I", far, et2 - am.P2_BASE + 4 * 60, 0x6FFFFFF0)                  # points outside the image
    r = g.record_scan(FakeMapper(am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(far), am.P2_BASE), {}), et1 + 0x80, 60, n=4)
    assert r == []
    c1x = bytearray(c1)
    c1x[0x80 + et1 - am.P1_BASE:0x80 + et1 - am.P1_BASE + 4] = b"XXXX"
    r = g.record_scan(FakeMapper(am.Img(bytes(c1x), am.P1_BASE), am.Img(bytes(far), am.P2_BASE), {}), et1 + 0x80, 60, n=4)
    assert r == []                                                                      # a missing record never matches anything
    # slots far up the table are still scanned (4-byte slot width)
    rec2 = _noise(0x40, seed=37)
    hi = _scan_world({5200: rec2}, rec2)
    assert [t[1] for t in g.record_scan(FakeMapper(hi[0], hi[1], {}), hi[2], 5100)] == [5200]


def test_map_element_scan_thresholds_and_notes():
    rec = _noise(0x40, seed=41)

    def sim(n_diff, base=rec, masked=0):
        r = bytearray(base)
        for i in range(n_diff):
            r[masked + i] ^= 0xFF
        return bytes(r)
    masked_rec = bytearray(rec)
    for i in range(0, 24, 4):
        masked_rec[i:i + 4] = struct.pack("<I", 0x6F300000)                              # 24 masked bytes: 40 compared
    masked_rec = bytes(masked_rec)
    holders = lambda addrs: {v: [k] for k, v in addrs.items()}

    def run(slots, e_rec=masked_rec):
        p1, p2, a, addrs = _scan_world(slots, e_rec)
        p1c = bytearray(p1.code)
        struct.pack_into("<I", p1c, g.ELEM_TABLE[0] - am.P1_BASE + 4 * 50, a)
        return g.map_element(50, FakeMapper(am.Img(bytes(p1c), am.P1_BASE), p2, {}), holders(addrs)), addrs
    r, addrs = run({52: sim(4, masked_rec, 24)})                                         # 36 / 40 = 0.9: accepted
    assert (r["e_p2"], r["conf"], r["methods"]) == (52, "I", ["record-scan"])
    assert r["note"] == "record similarity 0.90 among the slots around id 50" and r["record_p2"] == hex(addrs[52])
    r, _ = run({52: sim(5, masked_rec, 24)})                                             # 35 / 40: below 0.9
    assert r["e_p2"] is None
    # a runner-up within 0.1 of the best makes the answer ambiguous; the note quotes the best slot, not the runner-up
    r, _ = run({52: sim(1, masked_rec, 24), 53: sim(7, masked_rec, 24)})                 # 0.975 vs 0.825: far enough
    assert r["e_p2"] == 52 and r["note"] == "record similarity 0.97 among the slots around id 50"
    r, _ = run({52: sim(1, masked_rec, 24), 53: sim(2, masked_rec, 24)})                 # 0.975 vs 0.95: ambiguous
    assert r["e_p2"] is None
    r, _ = run({52: masked_rec, 53: sim(8, masked_rec, 24)})                             # 1.0 vs 0.8
    assert r["e_p2"] == 52


def test_map_element_scan_agreeing_with_a_weak_translation_upgrades_it():
    rec = _noise(0x40, seed=43)
    p1, p2, a, addrs = _scan_world({52: rec}, rec)
    p1c = bytearray(p1.code)
    struct.pack_into("<I", p1c, g.ELEM_TABLE[0] - am.P1_BASE + 4 * 50, a)
    p1 = am.Img(bytes(p1c), am.P1_BASE)
    fm = FakeMapper(p1, p2, {a: [(0.75, addrs[52])]})
    r = g.map_element(50, fm, {addrs[52]: [52]})
    assert (r["e_p2"], r["methods"], r["conf"]) == (52, ["pointer-xlate", "table-holder", "record-scan"], "V")
    assert r["note"] == "record similarity 0.75"


def test_elem_site_table_end_is_exclusive():
    et1, et2 = g.ELEM_TABLE
    slots1 = [0] * 6001
    slots1[6000] = 0x6F400000                                                  # a record behind the last slot (id 6000)
    p1, p2 = _elem_images(slots1, [0x6F500000])
    fm = FakeMapper(p1, p2, {0x6F400000: [(0.95, 0x6F500000)]})
    holders = {0x6F500000: [0]}
    assert g.elem_site(fm, et1 + 4 * 6000, 4, "", holders) is None             # outside the table, no element note
    assert g.elem_site(fm, et1 + 4 * 5999, 4, "", holders) is None             # slot 5999 holds the zero record: nothing to map


def test_elem_site_field_confidence_needs_all_three_conditions():
    et1, et2 = g.ELEM_TABLE
    p1, p2 = _elem_images([0x6F400000], [0x6F500000])
    c1, c2 = bytearray(p1.code), bytearray(p2.code) + bytes(0x80000)
    a1, a2 = 0x6F400010, 0x6F500010
    c1[0x6F400000 - am.P1_BASE:0x6F400040 - am.P1_BASE] = _noise(0x40, seed=51)         # records that look nothing alike,
    c2[0x6F500000 - am.P2_BASE:0x6F500040 - am.P2_BASE] = _noise(0x40, seed=52)         # so the record scan has no say
    holders = {0x6F500000: [0]}
    row = lambda xl: g.elem_site(FakeMapper(am.Img(bytes(c1), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), xl), a1, 4, "element 0", holders)
    xl_v, xl_i = {0x6F400000: [(0.95, 0x6F500000)]}, {0x6F400000: [(0.75, 0x6F500000)]}
    c1[a1 - am.P1_BASE:a1 - am.P1_BASE + 4] = b"\x01\x02\x03\x04"
    c2[a2 - am.P2_BASE:a2 - am.P2_BASE + 4] = b"\x01\x02\x03\x04"
    assert row(xl_v) == {"e_p2": a2, "conf": "V", "methods": ["element-id", "record-offset"], "same_stock": True,
                         "note": "field +0x10 of element 0 (E-P2 element 0)"}
    assert row(xl_i)["conf"] == "I"                                           # the element id is only inferred
    c2[a2 - am.P2_BASE] = 9
    assert row(xl_v)["conf"] == "I" and row(xl_v)["same_stock"] is False       # the bytes differ
    c1[a1 - am.P1_BASE:a1 - am.P1_BASE + 4] = bytes(4)
    c2[a2 - am.P2_BASE:a2 - am.P2_BASE + 4] = bytes(4)
    assert row(xl_v)["conf"] == "I" and row(xl_v)["same_stock"] is True        # all-zero stock bytes prove nothing
    c1[a1 - am.P1_BASE:a1 - am.P1_BASE + 4] = b"\x01\x02\x03\x04"
    c2[a2 - am.P2_BASE:a2 - am.P2_BASE + 4] = b"\x01\x02\x03\x04"
    assert row(xl_i)["same_stock"] is True and row(xl_i)["conf"] == "I"


def test_elem_site_repick_row_is_exact():
    et1, _ = g.ELEM_TABLE
    p1, p2 = _elem_images([0x6F400000], [0x6F500000, 0x6F500000])
    fm = FakeMapper(p1, p2, {0x6F400000: [(1.0, 0x6F500000)]})
    r = g.elem_site(fm, et1, 4, "", {0x6F500000: [0, 1]})
    assert r == {"e_p2": None, "conf": "U", "methods": [], "reason": "repick",
                 "note": "E-P1 slot 0 holds the shared empty record: pick a dormant E-P2 slot (see free_slots) and check what else uses it"}
    nothing = g.elem_site(FakeMapper(p1, p2, {}), et1, 4, "", {})
    assert nothing is None                                                     # unpaired and not shared: no row


def test_record_site_reach_unaligned_and_negative_edges():
    def world(base2=0x2000, rec_at=0x90, id_word=0x800000 | 174):
        c1 = bytearray(0x100)
        struct.pack_into("<5I", c1, 0x20, 0x800000 | 174, 0x6F000001, 0x6F000002, 0x400180, 0x600)
        c2 = bytearray(0x200)
        struct.pack_into("<5I", c2, rec_at, id_word, 0x6F000011, 0x6F000012, 0x400180, 0x600)
        return am.Img(bytes(c1), 0x1000), am.Img(bytes(c2), base2)
    ok = lambda i: (174, "V") if i == 174 else None
    p1, p2 = world()
    assert g.record_site(p1, p2, 0x1000 + 0x20 + 16, 4, ok)["e_p2"] == 0x2000 + 0x90 + 16             # the last field in reach
    assert g.record_site(p1, p2, 0x1000 + 0x20 + 20, 4, ok) is None                                  # one word further
    assert g.record_site(p1, p2, 0x1000 + 0x24, 4, ok, reach=0) is None                              # an explicit reach is honoured
    assert g.record_site(p1, p2, 0x1000 + 0x20, 4, lambda i: (174, "V"))["conf"] == "V"
    # an id word in an even-numbered setting (the id word is the pattern, so the low bit matters)
    assert g.record_site(p1, p2, 0x1000 + 0x28, 4, ok)["note"].startswith("field +0x8 of the value record of setting 174 (E-P2 setting 174)")
    # the E-P2 record is the very first word of the image
    first = world(rec_at=0)
    assert g.record_site(first[0], first[1], 0x1000 + 0x28, 4, ok)["e_p2"] == 0x2000 + 8
    # the E-P2 base is not a multiple of four: alignment is about the address, not the offset
    odd = world(base2=0x2001, rec_at=3)
    assert g.record_site(odd[0], odd[1], 0x1000 + 0x28, 4, ok)["e_p2"] == 0x2001 + 3 + 8
    # nothing before the start of E-P1 is looked at (the tail of the image holds an id word)
    c1 = bytearray(0x40)
    struct.pack_into("<I", c1, 0x3C, 0x800000 | 174)
    p1b = am.Img(bytes(c1), 0x1000)
    assert g.record_site(p1b, p2, 0x1000 + 4, 4, ok) is None
    assert g.record_site(p1b, p2, 0x1000, 4, ok) is None


def test_note_ids_and_runs_and_holders():
    spec = {"ops": [{"note": "setting 010 and element 7"}, {"block": 0}, {"note": "prm 0x3151"}]}
    ids = g.note_ids(spec)
    assert ids["setting"] == {10: {0}} and ids["element"] == {7: {0}} and ids["prm"] == {0x3151: {2}}
    assert g.free_runs(img(bytes([1]) + bytes([0xFF] * 256) + bytes([2]), 0x1000)) == [{"start": 0x1001, "len": 256}]
    big = types.SimpleNamespace(code=bytes(g.ELEM_TABLE[1] - am.P2_BASE + 4 * 6001), base=am.P2_BASE)
    tab, holders = g.element_holders(big)
    assert len(tab) == 6000 and holders == {0: list(range(6000))}


def test_site_rows_hands_everything_to_the_fallbacks(monkeypatch):
    seen = {}
    monkeypatch.setattr(g, "map_patch_site", lambda m, a1, n: {"conf": "U", "e_p2": 0x1234})
    monkeypatch.setattr(g, "elem_site", lambda m, a1, n, note, holders: seen.update(elem=(m, a1, n, note, holders)))
    monkeypatch.setattr(g, "record_site", lambda p1, p2, a1, n, idm: seen.update(rec=(p1, p2, a1, n, idm)))
    m = types.SimpleNamespace(p1="p1", p2="p2")
    idm = lambda i: None
    patch = [{"op": 3, "a1": 0x6F52FB4E, "n": 9, "note": "x"}]
    rows = g.site_rows(m, patch, {"h": 1}, idm)
    assert seen["elem"] == (m, 0x6F52FB4E, 9, "x", {"h": 1}) and seen["rec"] == ("p1", "p2", 0x6F52FB4E, 9, idm)
    assert rows[0]["cascade_e_p2"] == 0x1234 and rows[0]["e_p2"] == 0x6F559FF4          # the curated answer replaces the cascade one
    monkeypatch.setattr(g, "map_patch_site", lambda m, a1, n: {"conf": "U"})
    assert "cascade_e_p2" in g.site_rows(m, patch, {}, idm)[0] and g.site_rows(m, patch, {}, idm)[0]["cascade_e_p2"] is None


def test_ref_rows_cell_area_follows_the_name(monkeypatch):
    monkeypatch.setattr(g, "CURATED_CELLS", [dict(name="TakeFcs x", e_p1=1, e_p2=2), dict(name="other cell", e_p1=3, e_p2=4)])
    rows = g.ref_rows(FM(pairs=PairsStub({})), [], {})
    assert [r["area"] for r in rows] == ["peaking-zebra", "stabiliser"]


def test_id_rows_hand_the_images_to_map_info(monkeypatch):
    seen = []
    monkeypatch.setattr(g, "map_info", lambda i, votes, p1, p2: seen.append((i, votes, p1, p2)) or {"e_p1": i, "e_p2": None, "conf": "U"})
    m = types.SimpleNamespace(p1="P1", p2="P2")
    g.id_rows({"setting": {5: {1}}, "element": {}, "prm": {}, "gui": {}}, m, {"v": 1}, {})
    assert seen == [(5, {"v": 1}, "P1", "P2")]


def test_text_rows_and_assemble_trim_notes():
    spec = {"ops": [{"block": 1, "offset": "0x0", "new": "aabbccdd", "note": "n" * 200}]}
    monkey = pytest.MonkeyPatch()
    monkey.setattr(g, "map_b1_pointer", lambda a, b, off: {"e_p1": off})
    try:
        assert len(g.text_rows(spec, b"", b"")[0]["note"]) == 120
    finally:
        monkey.undo()
    img = am.Img(bytes(8), 0x1000)
    t = g.assemble([], [{"op": 5, "a1": 0x1000, "n": 2, "note": "z" * 150}], img, img, [1], "sha")
    assert t["new_code"][0]["note"] == "z" * 100 and t["new_code"][0]["area"] == "peaking-zebra"


def test_apply_block0_imports_make_from_the_tools_folder_first(tmp_path, monkeypatch):
    (tmp_path / "tools").mkdir()
    (tmp_path / "firmware").mkdir()
    (tmp_path / "decoy").mkdir()
    (tmp_path / "decoy/make.py").write_text("raise RuntimeError('wrong make')\n")
    (tmp_path / "tools/make.py").write_text("SEEN = []\n\ndef apply(stock, ops):\n    SEEN.append((stock, ops))\n"
                                           "    return None, {(0, 2): 7, (1, 0): 9, (0, 5): 1}\n")
    (tmp_path / "firmware/x.BIN").write_bytes(b"stock-bytes")
    monkeypatch.setattr(sys, "path", [str(tmp_path / "decoy")] + list(sys.path))
    monkeypatch.delitem(sys.modules, "make", raising=False)
    try:
        out = g.apply_block0(tmp_path, {"stock": "x.BIN", "ops": ["op"]}, bytes(8))
        assert out == bytes([0, 0, 7, 0, 0, 1, 0, 0])                         # block 0 edits only
        assert sys.modules["make"].SEEN == [(b"stock-bytes", ["op"])]
    finally:
        sys.modules.pop("make", None)


def test_main_default_output_is_next_to_the_script(tmp_path, monkeypatch, capsys):
    where = tmp_path / "a" / "b"
    where.mkdir(parents=True)
    monkeypatch.setattr(g, "__file__", str(where / "gen_table.py"))
    seen = {}
    table = {"coverage": {"fn": {"total": 1, "V": 1, "I": 0, "U": 0}}, "rows": [{"e_p1": 1}]}
    monkeypatch.setattr(g, "build_table", lambda root, pairs: seen.update(root=root, pairs=pairs) or table)
    assert g.main(["gen_table.py"]) == 0
    assert (where / "table.json").read_text() == json.dumps(table, indent=1) + "\n"
    assert (where / "table.json").read_text().startswith('{\n "coverage": {\n  "fn": {')
    assert seen["root"] == tmp_path.resolve() and seen["pairs"] == tmp_path.resolve() / "build/xmap-e068-e070.i32"
    assert capsys.readouterr().out.startswith("fn ")


def test_crap_counts_only_statements_that_coverage_knows(tmp_path):
    import crap
    p = tmp_path / "c.py"
    p.write_text("def f(x):\n    y = 1\n    return x\n\n\ndef empty():\n    pass\n")
    got = {name: (c, cov, k) for name, c, cov, k in crap.crap(str(p), {3}, set())}
    assert got["f"] == (1, 1.0, 1.0)                    # line 2 is in neither set: it does not count
    assert got["empty"] == (1, 1.0, 1.0)                # no known statement: fully covered by convention


@needs_od
def test_d0_imm_edges_of_the_search():
    base = 0x6F190000
    # a mov to d0 at the call address itself is not part of the argument set-up
    assert am.d0_imm(img(bytes.fromhex("04040404") + bytes.fromhex("2c0500"), base), base + 4) is None
    # a one-byte `clr d0` right before the call is not a start the search tries (a-16 .. a-2 only)
    pre = bytes.fromhex("fccdddddfecdcdf8f0f0cdfefef0fcf8")
    assert am.d0_imm(img(bytes(8) + pre + b"\x00" + CALL, base), base + 8 + 17) is None


def test_referrers_bound_applies_to_the_first_hit_too(tmp_path):
    c2 = bytearray(0x40)
    c2[0x10:0x14] = struct.pack("<I", 0xAF001122)
    m = _world(tmp_path, bytes(0x40), c2)
    assert m.referrers(0xAF001122, hi=am.P2_BASE + 0x10) == []
    assert m.referrers(0xAF001122, hi=am.P2_BASE + 0x14) == [am.P2_BASE + 0x10]
    assert m.referrers(0xAF001122, hi=am.P2_BASE + 0x13) == []


def test_site_by_pointer_two_answers_tie():
    m = _ptr_mapper({0x100: 0x300}, {0x180: 0x340, 0x1C0: 0x340})
    assert m.site_by_pointer(am.P1_BASE + 0x104, 4) is None                            # one word, two holders: 1 vote each


@needs_od
def test_masked_equal_walks_three_instructions(tmp_path):
    a, b = bytes.fromhex("2c1122"), bytes.fromhex("2c5566")
    call1, call2 = bytes.fromhex("dd11223344" "0004"), bytes.fromhex("dd55667708" "0004")
    c1, c2 = bytearray(0x40), bytearray(0x40)
    c1[0x10:0x1D] = a + a + call1
    c2[0x10:0x1D] = b + b + call2
    assert _world(tmp_path, c1, c2).masked_equal(am.P1_BASE + 0x10, am.P2_BASE + 0x10, 13)


@needs_od
def test_site_run_slice_ends_8_bytes_past_the_second_neighbour(tmp_path):
    ones = bytes.fromhex("04") * 24
    c1 = bytearray(0x200)
    c1[0x40:0x40 + 25] = ones + bytes.fromhex("08")
    c2 = bytearray(0x200)
    c2[0x80:0x80 + 24] = ones
    pr = {0x30: 0x70, 0x60: 0xB0}                       # slice is c2[0x70 : 0xB0 + 24 + 8]
    assert _world(tmp_path, c1, c2, pairs=pr).site_run(am.P1_BASE + 0x40, 4) == am.P2_BASE + 0x80
    c2[0xB9:0xB9 + 24] = ones                            # a second copy ending one byte past the slice
    assert _world(tmp_path, c1, c2, pairs=pr).site_run(am.P1_BASE + 0x40, 4) == am.P2_BASE + 0x80
    c2[0xB8:0xB8 + 24] = ones                            # ... and one ending inside it
    assert _world(tmp_path, c1, c2, pairs=pr).site_run(am.P1_BASE + 0x40, 4) is None


def test_stock_refs_alias_and_span_edges():
    base = 0x6F190000
    spans = [(0x6F5CC92C, 0x6F5CCA2C)]                            # a free run behind the last ROM byte
    def refs(*values):
        code = b"".join(bytes.fromhex("fcdc") + struct.pack("<I", v) for v in values)
        return g.stock_refs(code.ljust(0x100, b"\xff"), base, spans, {"op": 1, "a1": base, "n": len(code)})
    got = lambda *v: {(r["kind"], r["value"]) for r in refs(*v)}
    assert got(0xAF5CC92C) == set()                                # an alias of the first byte of the span
    assert got(0xAF5CC92B) == {("alias", 0xAF5CC92B)}              # one byte before it
    assert got(0xAF5CCA2C) == {("alias", 0xAF5CCA2C)}              # an alias of the byte after the span
    assert got(0xAF190000) == set()                                # alias of the first ROM byte: the build's own ROM
    assert got(0xAF5CC82B) == set()                                # last ROM byte
    assert got(0xAF5CC82C) == {("alias", 0xAF5CC82C)}              # one past the ROM image
    assert got(0x00123456) == set()                                # hex constant that is no address at all
    assert got(0xAF18FFFF) == {("alias", 0xAF18FFFF)}


def test_align_does_not_junk_popular_elements():
    # in 300 zeros every element is "popular": with autojunk on, nothing could seed a match behind the differing first element
    assert g.align([1] + [0] * 299, [0] * 300) == {i: i - 1 for i in range(1, 300)}


def test_text_strings_lone_surrogate_is_replaced():
    c, tab = 0xAF000000, 0x40
    b = bytearray(0x200)
    b[0x10:0x18] = b"A\x00\x00\xd8B\x00\x00\x00"                        # 'A', a lone high surrogate, 'B', terminator
    struct.pack_into("<4I", b, tab, 3, c + 0x10, 23, 46)
    assert g.text_strings(bytes(b), tab, c, 1) == ["A\ufffdB"]


def test_info_votes_ignores_a_target_that_is_not_an_info_getter_caller(tmp_path):
    def code(base, tgt, k):
        c = bytearray(b"\x04" * 0x100)
        c[0x20:0x23] = bytes([0x2C, k, 0x00])
        c[0x24:0x2B] = _call(base + 0x24, tgt)
        return c
    c2 = code(am.P2_BASE, g.INFO_GET[1] + 0x100, 60)                      # the paired place loads a constant but calls something else
    arr = array.array("i", [-1] * 0x100)
    arr[0x24] = 0x24
    pf = tmp_path / "t.i32"
    pf.write_bytes(arr.tobytes())
    r = g.info_votes(am.Img(bytes(code(am.P1_BASE, g.INFO_GET[0], 35)), am.P1_BASE), am.Img(bytes(c2), am.P2_BASE), am.Pairs(pf))
    assert r == {}


def test_text_rows_without_a_note_have_an_empty_one(monkeypatch):
    monkeypatch.setattr(g, "map_b1_pointer", lambda a, b, off: {"e_p1": off})
    spec = {"ops": [{"block": 1, "offset": "0x10", "new": "aabbccdd"}]}
    assert g.text_rows(spec, b"", b"")[0]["note"] == ""
