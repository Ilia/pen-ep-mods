"""Unit tests of menu.py on the synthetic world (test/world.py): fast, every behaviour of the contract (T1, T4-T6, merge, allocation).
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 menu contract/test/test_menu.py"
"""
import struct, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world as W
from world import world, put, element
import menu
import build_menu as bm
from menu import AllocError, P16, P32, B


# ---- allocation table (A2) ----

def test_alloc_table_is_ordered_disjoint_and_starts_after_the_stock_table():
    ids = menu.ALLOC
    assert ids[0][0] == 4708 and ids[-1][1] == menu.ID_LIMIT - 1 < menu.TABLE_SLOTS
    for (lo, hi, _, _), (lo2, _, _, _) in zip(ids, ids[1:]):
        assert lo <= hi and hi + 1 == lo2


@pytest.mark.parametrize("owner, eid", [("#89", 4708), ("#28", 4709), ("#28", 4739), ("#27", 4740), ("#27", 4779), ("rows", 4780), ("rows", 4807)])
def test_check_id_accepts_the_owner_of_every_range_edge(owner, eid):
    menu.check_id(owner, eid)


@pytest.mark.parametrize("owner, eid", [("#28", 4708), ("#89", 4709), ("#27", 4739), ("#28", 4740), ("rows", 4779), ("#27", 4780), ("rows", 4808), ("rows", 4707), ("#89", 0)])
def test_check_id_refuses_an_id_that_is_not_the_callers(owner, eid):
    with pytest.raises(AllocError):
        menu.check_id(owner, eid)


# ---- text records ----

def test_text_record_is_six_plus_two_per_char():
    assert menu.text_record("AB") == bytes.fromhex("020001004100420000" "00")
    assert len(menu.text_record("MIN SHUTTER")) == 28 and len(menu.text_record("")) == 6


# ---- Image ----

def test_write_outside_the_claim_must_name_a_site():
    img = world()
    with pytest.raises(AllocError):
        img.wr(menu.ELEM_CELL, P32(1), "x")
    img.wr(menu.ELEM_CELL, P32(1), "x", site="cell")
    assert img.u32(menu.ELEM_CELL) == 1 and img.sites == {"cell"}
    img.wr(menu.CLAIM[0], b"\x01", "inside")           # in the claim: no site needed
    img.wr(menu.CLAIM[1] - 1, b"\x01", "last byte of the claim")
    with pytest.raises(AllocError):
        img.wr(menu.CLAIM[1] - 1, b"\x01\x02", "one byte over")
    with pytest.raises(AllocError):
        img.wr(menu.CLAIM[0] - 1, b"\x01\x02", "one byte below")


def test_equal_write_is_not_journalled_and_a_changed_one_is():
    img = world()
    img.wr(menu.END_IMM, P32(menu.OLD_END), "same", site="s")
    assert img.j == []
    img.wr(menu.END_IMM, P32(5), "diff", site="s")
    assert img.j == [(0, menu.END_IMM - B, 4, "diff", None)]
    assert img.sites == {"s"}


def test_block_one_writes_need_no_site():
    img = world()
    img.wr(0x1000, b"\x07", "text byte", blk=1)
    assert img.rd(0x1000, 1, 1) == b"\x07" and img.j[0][0] == 1


def test_rd_and_integers():
    img = world()
    assert img.rd(menu.ELEM_CELL, 4) == P32(W.TBL) and img.u32(menu.ELEM_CELL) == W.TBL and img.u16(menu.ELEM_COUNT) == W.N_EL


def test_alloc_hands_out_aligned_consecutive_arena_bytes():
    img = world()
    a = img.alloc(10, 2)
    b = img.alloc(5, 4)
    c = img.alloc(1, 1)
    assert a == menu.ARENA[0] and b == a + 12 and c == b + 5
    assert img.arena == c + 1


def test_alloc_refuses_when_full_and_when_not_free():
    img = world()
    img.alloc(menu.ARENA[1] - menu.ARENA[0] - 1, 1)
    img.alloc(1, 1)
    with pytest.raises(AllocError, match="full"):
        img.alloc(1, 1)
    img = world()
    img.c[0][menu.ARENA[0] - B] = 0
    with pytest.raises(AllocError, match="not free"):
        img.alloc(4)
    img = world()
    img.p[0] = bytes(len(img.p[0]))                     # free in the image now, but not in the base
    with pytest.raises(AllocError, match="not free"):
        img.alloc(4)


# ---- stage 0 ----

def test_relocate_elements_copies_every_slot_and_empties_the_rest():
    img = world()
    old = [img.u32(W.TBL + 4 * i) for i in range(W.N_EL)]
    assert menu.relocate_elements(img) == W.N_EL
    assert img.u32(menu.ELEM_CELL) == menu.TABLE_NEW and img.u32(menu.ELEM_COUNT) == menu.TABLE_SLOTS
    assert [img.u32(menu.TABLE_NEW + 4 * i) for i in range(W.N_EL)] == old
    assert {img.u32(menu.TABLE_NEW + 4 * i) for i in range(W.N_EL, menu.TABLE_SLOTS)} == {menu.EMPTY}
    assert img.sites == {"element table cell", "element count"}
    assert menu.elem_addr(img, 7) == old[7]


def test_relocate_elements_keeps_slots_changed_by_earlier_ops():
    img = world()
    img.c[0][W.TBL - B + 12:W.TBL - B + 16] = P32(0x6F450000)    # a slot the base moved
    menu.relocate_elements(img)
    assert img.u32(menu.TABLE_NEW + 12) == 0x6F450000


def test_raise_seg_a_end_writes_the_new_end_and_refuses_a_moved_site():
    img = world()
    menu.raise_seg_a_end(img)
    assert img.u32(menu.END_IMM) == menu.NEW_END == 0x6F4D0000 and img.sites == {"seg A copy end"}
    img = world()
    img.c[0][menu.END_IMM - B] ^= 1
    with pytest.raises(AssertionError):
        menu.raise_seg_a_end(img)


# ---- elements (T1) ----

def reloc():
    img = world()
    menu.relocate_elements(img)
    return img


def test_read_element_returns_records_up_to_the_zero_end():
    img = reloc()
    r = menu.read_element(img, 5)
    assert len(r) == 1 + 5 % 3 + 1 and r[-1] == bytes(24) and all(len(x) == 24 for x in r) and not any(x == bytes(24) for x in r[:-1])


def test_read_element_without_an_end_record_is_an_error():
    img = reloc()
    a = menu.elem_addr(img, 1)
    img.c[0][a - B:a - B + 24 * 300] = b"\x01" * (24 * 300)
    with pytest.raises(AllocError, match="no end record"):
        menu.read_element(img, 1)


def test_put_element_writes_records_end_record_and_slot():
    img = reloc()
    recs = [bytes([8, 1]) + bytes(22), bytes([8, 2]) + bytes(22)]
    a = menu.put_element(img, "#89", 4708, recs)
    assert a == menu.ARENA[0] and a % 4 == 0
    assert img.rd(a, 72) == b"".join(recs) + bytes(24)
    assert img.u32(menu.TABLE_NEW + 4 * 4708) == a
    assert menu.read_element(img, 4708) == recs + [bytes(24)]
    b = menu.put_element(img, "rows", 4780, recs[:1])
    assert b == a + 72 and img.u32(menu.TABLE_NEW + 4 * 4780) == b


def test_put_element_refuses_wrong_owner_bad_records_and_an_unrelocated_table():
    img = reloc()
    with pytest.raises(AllocError):
        menu.put_element(img, "#28", 4708, [bytes([8]) + bytes(23)])
    with pytest.raises(AssertionError):
        menu.put_element(img, "#89", 4708, [bytes(23)])
    with pytest.raises(AssertionError):
        menu.put_element(img, "#89", 4708, [bytes(24)])
    with pytest.raises(AssertionError):
        menu.put_element(world(), "#89", 4708, [bytes([8]) + bytes(23)])


def test_clone_element_is_an_exact_copy_under_the_new_id():
    img = reloc()
    menu.clone_element(img, "#89", 6, 4708)
    assert menu.read_element(img, 4708) == menu.read_element(img, 6)
    assert menu.elem_addr(img, 4708) != menu.elem_addr(img, 6)
    assert menu.elem_addr(img, 6) == W.EL_AT + 0x600           # the source is untouched


# ---- stage 1 tables (T4) ----

def test_pairs_lists_until_the_sentinel():
    assert menu.pairs(world()) == [(264, 5), (399, 7), (273, 9)]


def test_relocate_tables_copies_adds_and_repoints():
    img = world()
    extra = P32(0x100 | 9, 0x6F001234, 2, 0)
    menu.relocate_tables(img, [extra], [(500, 4781)])
    assert img.rd(menu.OP52_NEW, 16 * 4) == img.rd(W.OP52_OLD, 48) + extra
    assert img.rd(menu.OP52_REF, 4) == P32(menu.OP52_NEW) and img.rd(menu.OP52_COUNT, 1) == b"\x04"
    assert img.rd(menu.ITEMS_NEW, 20) == P16(264, 5, 399, 7, 273, 9, 500, 4781, 2000, 0)
    assert all(img.u32(r) == menu.ITEMS_NEW for r in menu.ITEMS_REFS)
    assert menu.pairs(img) == [(264, 5), (399, 7), (273, 9), (500, 4781)]
    assert img.sites == {"op-52 reference", "op-52 count", "item table reference"}


def test_relocate_tables_without_extras_is_an_exact_copy():
    img = world()
    menu.relocate_tables(img)
    assert img.rd(menu.OP52_NEW, 48) == img.rd(W.OP52_OLD, 48) and img.rd(menu.OP52_COUNT, 1) == b"\x03"
    assert menu.pairs(img) == [(264, 5), (399, 7), (273, 9)] and img.rd(menu.ITEMS_NEW + 12, 4) == P16(2000, 0)


def test_relocate_tables_limits():
    img = world()
    with pytest.raises(AllocError, match="op-52"):
        menu.relocate_tables(img, [bytes(16)] * (menu.OP52_CAP - 3 + 1))
    img = world()
    menu.relocate_tables(img, [bytes(16)] * (menu.OP52_CAP - 3))             # exactly full is fine
    assert img.rd(menu.OP52_COUNT, 1)[0] == menu.OP52_CAP
    img = world()
    with pytest.raises(AllocError, match="item"):
        menu.relocate_tables(img, extra_pairs=[(1, 1)] * (menu.ITEMS_CAP - 3 + 1))
    img = world()
    menu.relocate_tables(img, extra_pairs=[(1, 1)] * (menu.ITEMS_CAP - 3))
    assert len(menu.pairs(img)) == menu.ITEMS_CAP
    with pytest.raises(AssertionError):
        menu.relocate_tables(world(), [bytes(15)])


def test_set_pair_changes_only_the_element_of_the_first_match():
    img = world()
    img.wr(W.ITEMS_OLD + 12, P16(264, 99, 2000, 0), "dup", site="t")              # a later pair for 264 (the scan never reaches it first)
    menu.set_pair(img, 264, 4708)
    assert menu.pairs(img) == [(264, 4708), (399, 7), (273, 9), (264, 99)]
    menu.set_pair(img, 273, 4780)
    assert [e for _, e in menu.pairs(img)] == [4708, 7, 4780, 99]
    with pytest.raises(AllocError):
        menu.set_pair(img, 1234, 1)


# ---- groups (T5) ----

def test_read_group():
    img = world()
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 273, 176], [1, 1, 1])
    assert menu.read_group(img, menu.GROUPS["A"]) == ([36, 264, 399], [1, 1, 1])


def test_set_group_shorter_is_in_place_and_leaves_other_groups():
    img = world()
    before = {g: menu.read_group(img, r) for g, r in menu.GROUPS.items()}
    rec = img.rd(menu.GROUPS["F"], 16)
    menu.set_group(img, menu.GROUPS["F"], [24, 176], [1, 0])
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 176], [1, 0])
    assert img.rd(menu.GROUPS["F"], 4) == rec[:4] and img.rd(menu.GROUPS["F"] + 4, 4) == rec[4:8] and img.rd(menu.GROUPS["F"] + 12, 4) == rec[12:]
    assert img.arena == menu.ARENA[0]
    for g in "AE":
        assert menu.read_group(img, menu.GROUPS[g]) == before[g]
    assert img.sites == {"group record", "group list"}


def test_set_group_same_length_is_in_place():
    img = world()
    menu.set_group(img, menu.GROUPS["E"], [175, 90], [1, 1])
    assert menu.read_group(img, menu.GROUPS["E"]) == ([175, 90], [1, 1]) and img.arena == menu.ARENA[0]


def test_set_group_longer_moves_the_lists_into_the_arena():
    img = world()
    old_items = img.u32(menu.GROUPS["E"] + 4)
    old_bytes = img.rd(old_items, 8)
    menu.set_group(img, menu.GROUPS["E"], [90, 175, 777], [1, 1, 1])
    assert menu.read_group(img, menu.GROUPS["E"]) == ([90, 175, 777], [1, 1, 1])
    pi, pf = img.u32(menu.GROUPS["E"] + 4), img.u32(menu.GROUPS["E"] + 12)
    assert pi == menu.ARENA[0] and pf == pi + 6 and img.arena == pf + 6
    assert img.rd(old_items, 8) == old_bytes                                      # the packed old lists are not touched
    assert img.sites == {"group record"}


def test_set_group_needs_equal_lengths():
    with pytest.raises(AssertionError):
        menu.set_group(world(), menu.GROUPS["F"], [1, 2], [1])


# ---- screen 5 states (the row move) ----

def invariants(img, tabs=("A", "E", "F")):
    sc = menu.Screen(img)
    inv = {v: k for k, v in sc.p3.items()}
    for t in tabs:
        rows = sc.tab_rows(menu.TAB[t])
        items, _ = menu.read_group(img, menu.GROUPS[t])
        assert [inv[s] for s in rows] == items
        assert [sc.m(s) >> 8 & 0xFF for s in rows] == list(range(1, len(rows) + 1))
        assert all(sc.w(rows[i], 2) == rows[i + 1] and sc.w(rows[i + 1], 0) == rows[i] for i in range(len(rows) - 1))
        assert all(sc.w(s, 4) == menu.TAB[t] for s in rows)
        for it, r in zip(items, rows):
            if it in sc.p4:
                assert sc.m(sc.p4[it]) == sc.m(r) + 1


def test_screen_reads_the_world():
    sc = menu.Screen(world())
    assert sc.n == W.NSTATES and sc.p3[264] == 2 and sc.p4[264] == 4 and sc.p3[2107] == 0
    assert sc.tab_rows(0) == [1, 2, 3] and sc.tab_rows(4) == [7, 8] and sc.tab_rows(5) == [11, 12, 13]
    invariants(world())


def test_screen_first_entry_wins_for_a_repeated_item():
    img = world()
    img.wr(W.P3_AT + 4 * 20, P32(5 << 16 | 36, 2000), "x", site="t")         # a second entry for item 36 behind the first
    img.wr(W.P3_AT + 4 * 12, P32(5 << 16 | 36), "y", site="t")
    sc = menu.Screen(img)
    assert sc.p3[36] == 1


def test_move_in_the_middle_relinks_and_renumbers_both_tabs():
    img = world()
    menu.Screen(img).move(273, "F", "E")
    sc = menu.Screen(img)
    assert sc.tab_rows(4) == [7, 8, 12] and sc.tab_rows(5) == [11, 13]
    assert sc.w(8, 2) == 12 and sc.w(12, 0) == 8 and sc.w(12, 2) == 11 and sc.w(11, 0) == 12      # E.last -> row -> old next (F's first)
    assert sc.w(11, 2) == 13 and sc.w(13, 0) == 11
    assert sc.w(12, 4) == 4 and sc.m(12) == 5 << 16 | 3 << 8 and sc.m(14) == 5 << 16 | 3 << 8 | 1
    assert sc.m(13) == 6 << 16 | 2 << 8 and sc.m(15) == 6 << 16 | 2 << 8 | 1
    assert img.sites == {"screen 5 state table", "screen 5 state map"}


def test_move_to_the_end_of_a_tab_and_back():
    img = world()
    menu.Screen(img).move(399, "A", "F")
    sc = menu.Screen(img)
    assert sc.tab_rows(0) == [1, 2] and sc.tab_rows(5) == [11, 12, 13, 3]
    assert sc.w(2, 2) == 7 and sc.w(7, 0) == 2                                     # A's old successor is E's first row
    assert sc.w(13, 2) == 3 and sc.w(3, 0) == 13 and sc.w(3, 2) == 1 and sc.w(1, 0) == 3     # the world wraps F.last -> A.first
    assert sc.m(3) == 6 << 16 | 4 << 8 and sc.m(5) == 6 << 16 | 4 << 8 | 1
    sc.move(399, "F", "A")
    sc = menu.Screen(img)
    assert sc.tab_rows(0) == [1, 2, 3] and sc.m(3) == 1 << 16 | 3 << 8
    assert img.sites == {"screen 5 state table", "screen 5 state map"}


def test_move_a_row_without_a_list_state():
    img = world()
    menu.Screen(img).move(24, "F", "A")
    sc = menu.Screen(img)
    assert sc.tab_rows(0) == [1, 2, 3, 11] and sc.m(11) == 1 << 16 | 4 << 8
    assert sc.tab_rows(5) == [12, 13] and sc.m(12) == 6 << 16 | 1 << 8 and sc.m(14) == 6 << 16 | 1 << 8 | 1


def test_move_refuses_a_row_that_is_not_in_the_source_tab():
    img = world()
    with pytest.raises(AllocError, match="not E"):
        menu.Screen(img).move(273, "E", "A")


def test_move_item_updates_groups_and_states_together():
    img = world()
    menu.move_item(img, 273, "F", "E")
    assert menu.read_group(img, menu.GROUPS["E"]) == ([90, 175, 273], [1, 1, 1])
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 176], [1, 1])
    invariants(img)
    menu.move_item(img, 399, "A", "F")
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 176, 399], [1, 1, 1])
    assert menu.read_group(img, menu.GROUPS["A"]) == ([36, 264], [1, 1])
    invariants(img)


def test_move_item_keeps_the_flag_of_the_moved_row():
    img = world()
    menu.set_group(img, menu.GROUPS["F"], [24, 273, 176], [1, 0, 1])
    menu.move_item(img, 273, "F", "E")
    assert menu.read_group(img, menu.GROUPS["E"]) == ([90, 175, 273], [1, 1, 0])
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 176], [1, 1])


def test_move_item_refuses_a_missing_or_duplicate_item():
    img = world()
    with pytest.raises(AllocError):
        menu.move_item(img, 36, "F", "E")                  # not in F
    with pytest.raises(AllocError):
        menu.move_item(img, 175, "E", "E")                 # already in the target
    assert menu.read_group(img, menu.GROUPS["F"]) == ([24, 273, 176], [1, 1, 1]) and img.j == []


# ---- text (T6) ----

def test_rename_text_fits_the_record_exactly_and_rewrites_it():
    img = world()
    menu.rename_text(img, 1, "ABCD")                       # SLOW is 14 B, ABCD 14 B: exactly full
    at = struct.unpack("<I", img.rd(menu.TEXT_TABLE + 16, 4, 1))[0] - menu.TEXT_BASE
    assert img.rd(at, 14, 1) == menu.text_record("ABCD")
    menu.rename_text(img, 1, "OK")                         # shorter: the rest of the old record is left
    assert img.rd(at, 10, 1) == menu.text_record("OK")


def test_rename_text_refuses_a_text_that_is_one_char_too_long():
    img = world()
    with pytest.raises(AllocError, match="do not fit"):
        menu.rename_text(img, 1, "ABCDE")
    assert img.rd(0x1000, 2, 1) == b"\x02\x00" and img.j == []


def test_rename_text_the_room_is_up_to_the_next_record():
    img = world()
    menu.rename_text(img, 0, "AB")                         # first record, next record starts 10 B later
    with pytest.raises(AllocError):
        menu.rename_text(img, 0, "ABC")



def test_rename_text_reads_the_first_1500_entries_only():
    """entry 1500 is past the English text table: a record start it seems to give is not a neighbour"""
    img = world()
    at = struct.unpack("<I", img.rd(menu.TEXT_TABLE + 16, 4, 1))[0]
    img.c[1][menu.TEXT_TABLE + 16 * 1500:menu.TEXT_TABLE + 16 * 1500 + 4] = struct.pack("<I", at + 8)
    menu.rename_text(img, 1, "ABCD")                       # the whole 14 B record, not 8


# ---- ops: merge_ops ----

FREE = 0x6F4A0000                                        # 0xFF in the synthetic world, outside the claim

def final(img, base_ops):
    ops = menu.merge_ops(base_ops, img)
    c0, c1 = W.apply_ops(img.p[0], img.p[1], img.stock[0], img.stock[1], ops)
    assert c0 == bytes(img.c[0]) and c1 == bytes(img.c[1])
    return ops


def test_merge_with_no_writes_returns_the_base_ops():
    img = world()
    base = [{"block": 0, "offset": "0x10", "expect": "ff", "new": "01", "note": "b"}]
    assert menu.merge_ops(base, img) == base


def test_merge_new_ops_expect_the_base_bytes_and_quote_long_ones_by_hash():
    img = world()
    menu.relocate_elements(img)
    img.wr(menu.CLAIM[0] + 0x2000 + 4 * 5000 // 4, b"\x05" * 40, "forty bytes") if False else None
    img.wr(menu.ARENA[0], b"\x05" * 40, "forty bytes")
    ops = final(img, [])
    short = [o for o in ops if o["offset"] == hex(menu.ELEM_CELL - B)][0]
    assert short["expect"] == P32(W.TBL).hex() and short["new"] == P32(menu.TABLE_NEW).hex() and short["note"].startswith("#89: ")
    big = [o for o in ops if o["offset"] == hex(menu.ARENA[0] - B)][0]
    assert "expect" not in big and len(big["expect_sha256"]) == 64 and big["new"] == (b"\x05" * 40).hex()
    one = [o for o in ops if o["offset"] == hex(menu.ELEM_COUNT - B)][0]
    assert len(one["expect"]) == 8


def test_merge_a_thirty_two_byte_expect_is_quoted_and_thirty_three_is_hashed():
    img = world()
    img.p[0] = img.p[0][:menu.ARENA[0] - B] + b"\x01" * 33 + img.p[0][menu.ARENA[0] - B + 33:]
    img.c[0][menu.ARENA[0] - B:menu.ARENA[0] - B + 33] = b"\x01" * 33
    img.wr(menu.ARENA[0], b"\x02" * 32, "a")
    img.wr(menu.ARENA[0] + 64, b"\x02" * 33, "b")
    ops = menu.merge_ops([], img)
    assert "expect" in ops[0] and "expect_sha256" in ops[1]


def test_merge_copy_hints_become_parts_and_unmatched_pieces_hex():
    img = world()
    menu.relocate_elements(img)
    ops = final(img, [])
    table = [o for o in ops if o["offset"] == hex(menu.TABLE_NEW - B)][0]
    assert "parts" in table and "new" not in table
    assert table["parts"][0] == {"copy": hex(W.TBL - B), "length": 4 * W.N_EL} or table["parts"][0]["copy"] == hex(W.TBL - B)
    assert sum(len(bytes.fromhex(p["hex"])) if "hex" in p else p["length"] for p in table["parts"]) == 4 * menu.TABLE_SLOTS


def test_merge_a_short_hinted_write_stays_hex():
    img = world()
    img.wr(menu.ARENA[0], b"\x01" * 32, "short", src=0x100)
    ops = menu.merge_ops([], img)
    assert "new" in ops[0] and "parts" not in ops[0]


def test_merge_does_not_join_adjacent_writes_of_different_places():
    img = world()
    img.wr(menu.CLAIM[0], b"\x01" * 4, "one")
    img.wr(menu.CLAIM[0] + 4, b"\x02" * 4, "two")
    ops = menu.merge_ops([], img)
    assert [o["offset"] for o in ops] == [hex(menu.CLAIM[0] - B), hex(menu.CLAIM[0] + 4 - B)]


def test_merge_overlapping_writes_become_one_op_with_both_notes():
    img = world()
    img.wr(menu.CLAIM[0], b"\x01" * 8, "one")
    img.wr(menu.CLAIM[0] + 4, b"\x02" * 8, "two")
    ops = final(img, [])
    assert len(ops) == 1 and ops[0]["new"] == ("01" * 4 + "02" * 8) and ops[0]["note"] == "#89: one; two"


def test_merge_rewrites_a_base_op_in_place_keeping_position_and_expect():
    base = [{"block": 1, "offset": "0x100", "expect": "00", "new": "01", "note": "other"},
            {"block": 0, "offset": hex(FREE - B), "expect": "ff" * 16, "new": "ff" * 16, "note": "map"}]
    img = world()
    img.wr(FREE + 8, P32(0x777), "m", site="t")
    ops = menu.merge_ops(base, img)
    assert len(ops) == 2 and ops[0] == base[0]
    assert ops[1]["offset"] == base[1]["offset"] and ops[1]["expect"] == "ff" * 16
    assert ops[1]["new"] == "ff" * 8 + P32(0x777).hex() + "ff" * 4 and ops[1]["note"] == "map | #89: m"


def test_merge_splits_a_write_that_straddles_a_base_op_edge():
    img = world()
    img.wr(FREE + 4, b"\x01" * 8, "s", site="t")
    base = [{"block": 0, "offset": hex(FREE - B), "expect": "ff" * 8, "new": "ff" * 8, "note": "map"}]
    ops = menu.merge_ops(base, img)
    assert len(ops) == 2 and ops[0]["new"] == "ff" * 4 + "01" * 4 and ops[1]["offset"] == hex(FREE + 8 - B) and ops[1]["new"] == "01" * 4
    assert ops[1]["expect"] == "ff" * 4


def test_merge_leaves_a_base_op_alone_when_a_write_ends_at_its_start():
    img = world()
    img.wr(FREE - 4, b"\x01" * 4, "before", site="t")
    base = [{"block": 0, "offset": hex(FREE - B), "expect": "ff" * 8, "new": "ff" * 8, "note": "map"}]
    ops = menu.merge_ops(base, img)
    assert ops[0] == base[0] and len(ops) == 2 and ops[1]["offset"] == hex(FREE - 4 - B)


def test_merge_repieces_a_parts_op_keeping_long_copies():
    stock0 = bytes(range(256)) * 600
    start, at0 = 0x1000, 0x10000
    c0 = bytearray(stock0)
    c0[at0:at0 + 50] = stock0[start:start + 40] + b"\xaa\xbb" + stock0[start + 100:start + 108]
    base = [{"block": 0, "offset": hex(at0), "expect": "ff" * 50,
             "parts": [{"copy": hex(start), "length": 40}, {"hex": "aabb"}, {"copy": hex(start + 100), "length": 8}], "note": "p"}]
    img = menu.Image(bytes(c0), bytes(16), stock0, bytes(16))
    for pos, v in ((at0 + 20, 0xEE), (at0 + 41, 0xCC), (at0 + 44, 0x11)):
        img.c[0][pos] = v
        img.j.append((0, pos, 1, f"w{pos}", None))
    ops = menu.merge_ops(base, img)
    p = ops[0]["parts"]
    assert p[0] == {"copy": hex(start), "length": 20} and p[1] == {"hex": "ee"} and p[2] == {"copy": hex(start + 21), "length": 19}
    assert p[3] == {"hex": "aacc" + bytes(img.c[0][at0 + 42:at0 + 50]).hex()}
    assert len(p) == 4 and ops[0]["expect"] == "ff" * 50
    got = b"".join(bytes.fromhex(x["hex"]) if "hex" in x else stock0[int(x["copy"], 16):][:x["length"]] for x in p)
    assert got == bytes(img.c[0][at0:at0 + 50])


def test_repiece_keeps_unchanged_copy_pieces_whole_and_merges_hex_runs():
    stock = bytes(range(200))
    op = {"block": 0, "offset": "0x0", "expect_sha256": "x", "parts": [{"copy": "0x0", "length": 100}, {"hex": "0102"}, {"hex": "0304"}, {"copy": "0x80", "length": 4}], "note": "n"}
    old = stock[:100] + bytes([1, 2, 3, 4]) + stock[0x80:0x84]
    assert menu._repiece(op, old, old, stock)["parts"] == [{"copy": "0x0", "length": 100}, {"hex": "01020304"}, {"copy": "0x80", "length": 4}]
    new = bytearray(old)
    new[101] = 9
    assert menu._repiece(op, old, bytes(new), stock)["parts"] == [{"copy": "0x0", "length": 100}, {"hex": "01090304"}, {"copy": "0x80", "length": 4}]
    assert menu._repiece({"block": 0, "offset": "0x0", "expect": "00", "new": "00", "note": "n"}, b"\0", b"\x07", stock)["new"] == "07"


def test_repiece_a_changed_hex_piece_stays_hex_and_a_changed_copy_becomes_hex():
    stock = bytes(range(64))
    op = {"block": 0, "offset": "0x0", "expect_sha256": "x", "parts": [{"copy": "0x0", "length": 20}], "note": "n"}
    new = bytearray(stock[:20])
    new[3] = 99                               # runs: 3 same (hex), 1 changed (hex), 16 same (copy, >= 8)
    assert menu._repiece(op, stock[:20], bytes(new), stock)["parts"] == [{"hex": bytes(new[:4]).hex()}, {"copy": "0x4", "length": 16}]
    new[11] = 7                               # an unchanged run of 7 is hex, one of 8 stays a copy
    assert menu._repiece(op, stock[:20], bytes(new), stock)["parts"] == [{"hex": bytes(new[:12]).hex()}, {"copy": "0xc", "length": 8}]
    new = bytearray(stock[:20])
    new[8] = 1
    assert menu._repiece(op, stock[:20], bytes(new), stock)["parts"] == [{"copy": "0x0", "length": 8}, {"hex": "01"}, {"copy": "0x9", "length": 11}]


def test_merge_block_one_ops_use_block_one_stock():
    img = world()
    menu.rename_text(img, 1, "AB")
    ops = final(img, [])
    assert len(ops) == 1 and ops[0]["block"] == 1 and ops[0]["new"] == menu.text_record("AB").hex()


# ---- build_menu.py: features, claims, the README parser ----

def test_features_are_read_in_stage_order_with_their_fields():
    fs = bm.features()
    assert [(f["stage"], f["name"], f["owner"]) for f in fs] == [(0, "canary", "#89"), (1, "peaking_lvl_to_f", "rows"), (2, "slow_limit_to_e", "#76")]
    assert fs[0]["clone"] == [{"src": 587, "dst": 4708, "pair": 264}]
    assert fs[1]["clone"] == [{"src": 764, "dst": 4780, "pair": 399}] and fs[1]["move"] == [{"item": 399, "from": "A", "to": "F"}]
    assert fs[2]["move"] == [{"item": 273, "from": "F", "to": "E"}] and fs[2]["text"] == [{"id": 477, "text": "MIN SHUTTER"}]
    for f in fs:
        for c in f.get("clone", []):
            menu.check_id(f["owner"], c["dst"])


def test_apply_feature_clones_pairs_moves_and_renames():
    img = reloc()
    bm.apply_feature(img, {"owner": "rows", "clone": [{"src": 6, "dst": 4781, "pair": 273}], "move": [{"item": 399, "from": "A", "to": "F"}], "text": [{"id": 0, "text": "CD"}]})
    assert menu.read_element(img, 4781) == menu.read_element(img, 6) and dict(menu.pairs(img))[273] == 4781
    assert menu.read_group(img, menu.GROUPS["F"])[0] == [24, 273, 176, 399]
    assert img.j and img.rd(0x1000, 10, 1) == menu.text_record("CD")
    bm.apply_feature(img, {"owner": "x"})                       # a feature without parts changes nothing
    n = len(img.j)
    bm.apply_feature(img, {"owner": "x"})
    assert len(img.j) == n
    with pytest.raises(AllocError):
        bm.apply_feature(img, {"owner": "#28", "clone": [{"src": 6, "dst": 4708, "pair": 273}]})


README = """intro 0x6F4C9000-0x6F4C9FFF #1
## Claimed free space (x)

| Range | Spec |
|---|---|
| 0x6F4C9000-0x6F4CFFFF and 0xAF1B7000-0xAF1B7FFF | #89 menu |
| prose row without a range | #5 |
| 0x6F33A300-0x6F33A47F, 0x6F1B3000-0x6F1B37FF | #58 |
not a table row 0x6F000000-0x6F000010
"""


def test_readme_rows_parse_inclusive_ranges_into_exclusive_ones_and_alias_0xaf():
    rows = bm.readme_rows(README)
    assert len(rows) == 2
    assert rows[0][1] == [(0x6F4C9000, 0x6F4D0000), (0x6F1B7000, 0x6F1B8000)] and "#89" in rows[0][0]
    assert rows[1][1] == [(0x6F33A300, 0x6F33A480), (0x6F1B3000, 0x6F1B3800)]
    assert bm.readme_rows("## Claimed free space\n| 0x6F1B7000-0x6F1B7FFE | x |")[0][1] == [(0x6F1B7000, 0x6F1B7FFF)]
    assert bm.readme_rows("no heading".replace("no", "## Claimed free space\n| 0x6F000000-0x6F000001 | x |\nno"))[0][1] == [(0x6F000000, 0x6F000002)]


def test_the_real_readme_has_one_89_claim_row_and_no_other_overlap():
    rows = bm.readme_rows()
    assert sum("0x6F4C9000-0x6F4CFFFF" in r for r, _ in rows) == 1
    bm.check_claims()


def test_check_claims_edges():
    me = ("| #89 | x", [(0x6F4C9000, 0x6F4D0000)])
    bm.check_claims([("| other | #1 |", [(0x6F4D0000, 0x6F4D0011)]), me])        # starts at the claim end: fine
    bm.check_claims([("| other | #1 |", [(0x6F4C8F00, 0x6F4C9000)])])           # ends at the claim start: fine
    with pytest.raises(AssertionError, match=r"0x6F4CFFFF-0x6F4D0010 overlaps the #89 claim: \| other"):
        bm.check_claims([me, ("| other | #1 |", [(0x6F4CFFFF, 0x6F4D0011)])])      # a #89 row does not end the check
    for lo, hi in ((0x6F4CFFFF, 0x6F4D0011), (0x6F4C8F00, 0x6F4C9001), (0x6F4C9000, 0x6F4D0000), (0x6F4C0000, 0x6F4E0000)):
        with pytest.raises(AssertionError, match="overlaps"):
            bm.check_claims([("| other | #1 |", [(lo, hi)])])


def test_descriptions_and_builds_cover_the_three_stages():
    assert bm.BUILDS == {"e-p1-v26-menu0": 0, "e-p1-v26-menu1": 1, "e-p1-v26-menu": 2} and sorted(bm.DESCRIPTIONS) == [0, 1, 2]


# ---- survivors of the first mutation run: the tests that kill them ----

def test_integers_are_unsigned():
    img = world()
    img.wr(menu.CLAIM[0], b"\xff\xff\xff\xff", "x")
    assert img.u32(menu.CLAIM[0]) == 0xFFFFFFFF and img.u16(menu.CLAIM[0]) == 0xFFFF
    assert menu.text_record("\u0100")[4:6] == b"\x00\x01"


def test_check_id_messages_name_the_owner_and_the_range():
    with pytest.raises(AllocError, match=r"element id 4709 belongs to #28, not #89"):
        menu.check_id("#89", 4709)
    with pytest.raises(AllocError, match=r"element id 5000 is not allocated \(new ids are 4708-4807\)"):
        menu.check_id("#89", 5000)
    with pytest.raises(AllocError, match=r"0x6F4C8FFF is outside the #89 claim|write at 0x6F4C8FFF"):
        world().wr(menu.CLAIM[0] - 1, b"\x01", "x")
    img = world()
    img.alloc(menu.ARENA[1] - menu.ARENA[0], 1)
    with pytest.raises(AllocError, match=r"arena \(0x6F4CEE00-0x6F500000|arena \(0x6F4CEE00-0x6F4D0000\) is full"):
        img.alloc(1)


def test_read_element_stops_at_exactly_256_records():
    img = reloc()
    a = menu.elem_addr(img, 1)
    img.c[0][a - B:a - B + 24 * 258] = b"\x01" * (24 * 258)
    img.c[0][a - B + 24 * 255:a - B + 24 * 256] = bytes(24)          # the end record is the 256th
    assert len(menu.read_element(img, 1)) == 256
    img.c[0][a - B + 24 * 255:a - B + 24 * 256] = b"\x01" * 24
    img.c[0][a - B + 24 * 256:a - B + 24 * 257] = bytes(24)          # the 257th is too late
    with pytest.raises(AllocError):
        menu.read_element(img, 1)


def test_put_element_is_four_byte_aligned_and_keeps_a_given_note():
    img = reloc()
    img.alloc(6, 2)
    a = menu.put_element(img, "#89", 4708, [bytes([8]) + bytes(23)], "my note")
    assert a % 4 == 0 and a == menu.ARENA[0] + 8
    assert [j[3] for j in img.j if j[2] == 48] == ["my note"]
    assert any(j[3] == f"element table slot 4708 -> 0x{a:08X}" for j in img.j)


def test_clone_element_copies_every_record():
    img = reloc()
    menu.clone_element(img, "#89", 5, 4708)                      # element 5 has three records
    assert len(menu.read_element(img, 4708)) == 4 == len(menu.read_element(img, 5))
    assert any(j[3] == "element 4708: exact clone of element 5" for j in img.j)


def test_relocate_tables_joins_several_extra_entries_and_hints_the_copies():
    img = world()
    e1, e2 = P32(1, 2, 3, 4), P32(5, 6, 7, 8)
    menu.relocate_tables(img, [e1, e2], [])
    assert img.rd(menu.OP52_NEW + 48, 32) == e1 + e2 and img.rd(menu.OP52_COUNT, 1) == b"\x05"
    ops = menu.merge_ops([], img)
    op52 = [o for o in ops if o["offset"] == hex(menu.OP52_NEW - B)][0]
    assert op52["parts"][0] == {"copy": hex(W.OP52_OLD - B), "length": 48}
    items = [o for o in ops if o["offset"] == hex(menu.ITEMS_NEW - B)][0]
    assert items["new"] == P16(264, 5, 399, 7, 273, 9, 2000, 0).hex()           # 16 B: below the copy-piece size
    assert [j[3] for j in img.j if j[1] == menu.OP52_COUNT - B] == ["op-52 entry count 3 -> 5"]


def test_set_pair_names_its_site_and_the_missing_item():
    img = world()
    menu.set_pair(img, 273, 4780)
    assert img.sites == {"item pair"} and img.j[0][3] == "item pair (273, .) -> element 4780"
    with pytest.raises(AllocError, match="item 1234 has no pair"):
        menu.set_pair(img, 1234, 1)


def test_set_group_sites_for_a_list_at_the_start_of_the_claim():
    img = world()
    img.wr(menu.GROUPS["F"] + 4, P32(menu.CLAIM[0]), "x", site="t")
    img.wr(menu.GROUPS["F"] + 12, P32(menu.CLAIM[0] + 8), "x", site="t")
    img.sites.clear()
    menu.set_group(img, menu.GROUPS["F"], [1, 2, 3], [1, 1, 1])
    assert img.sites == {"group record"}                      # lists inside the claim need no site of their own


def test_move_refusal_names_the_tab_and_moving_the_last_row_keeps_the_others():
    img = world()
    with pytest.raises(AllocError, match="item 273 is in tab 5, not E"):
        menu.Screen(img).move(273, "E", "A")
    menu.Screen(img).move(176, "F", "A")                       # F's last row, row number 3
    sc = menu.Screen(img)
    assert sc.tab_rows(5) == [11, 12] and [sc.m(s) >> 8 & 0xFF for s in (11, 12)] == [1, 2]
    assert sc.m(13) == 1 << 16 | 4 << 8 and sc.m(15) == 1 << 16 | 4 << 8 | 1


def test_move_item_message():
    with pytest.raises(AllocError, match="item 36 is not .only. in group F"):
        menu.move_item(world(), 36, "F", "E")


def test_hinted_writes_of_33_bytes_become_parts_but_32_stay_hex():
    img = world()
    img.stock[0] = bytes(range(256)) * 20000
    img.wr(menu.ARENA[0], img.stock[0][100:133], "a", src=100)
    img.wr(menu.ARENA[0] + 64, img.stock[0][100:132], "b", src=100)
    ops = menu.merge_ops([], img)
    assert ops[0]["parts"] == [{"copy": hex(100), "length": 33}] and "new" in ops[1]


def test_merge_keeps_a_hint_from_either_overlapping_write_and_shifts_it():
    stock = bytes(range(256)) * 20000
    a = menu.ARENA[0]
    img = world()
    img.stock[0] = stock
    img.wr(a, b"\x01" * 20, "plain")
    img.wr(a + 10, stock[100:140], "hinted", src=100)           # the interval starts 10 B before the hinted write
    assert menu.merge_ops([], img)[0]["parts"] == [{"hex": "01" * 10}, {"copy": hex(100), "length": 40}]
    img = world()
    img.stock[0] = stock
    img.wr(a, stock[100:140], "hinted", src=100)
    img.wr(a + 10, b"\x02" * 5, "plain")
    ops = menu.merge_ops([], img)
    assert len(ops) == 1 and ops[0]["parts"] == [{"hex": stock[100:110].hex() + "02" * 5}, {"copy": hex(115), "length": 25}]


def test_merge_a_hinted_write_cut_by_a_base_op_shifts_the_hint_for_the_new_op():
    stock = bytes(range(256)) * 20000
    img = world()
    img.stock[0] = stock
    a = menu.ARENA[0]
    img.wr(a, stock[100:150], "w", src=100)
    base = [{"block": 0, "offset": hex(a - B), "expect": "ff" * 10, "new": "ff" * 10, "note": "base"}]
    ops = menu.merge_ops(base, img)
    assert ops[0]["new"] == stock[100:110].hex() and ops[1]["offset"] == hex(a + 10 - B)
    assert ops[1]["parts"] == [{"copy": hex(110), "length": 40}]


def test_merge_a_write_starting_at_a_base_op_start_rewrites_that_op_and_joins_notes():
    img = world()
    img.wr(FREE, b"\x01" * 4, "first", site="t")
    img.wr(FREE + 6, b"\x02" * 2, "second", site="t")
    base = [{"block": 0, "offset": hex(FREE - B), "expect": "ff" * 8, "new": "ff" * 8, "note": "base"}]
    ops = menu.merge_ops(base, img)
    assert len(ops) == 1 and ops[0]["new"] == "01" * 4 + "ff" * 2 + "02" * 2 and ops[0]["note"] == "base | #89: first; second"


def test_every_journal_note_is_text_and_merge_can_join_them():
    img = reloc()
    menu.raise_seg_a_end(img)
    menu.relocate_tables(img, [bytes(16)], [(1, 4780)])
    menu.clone_element(img, "rows", 5, 4780)
    menu.set_pair(img, 273, 4780)
    menu.move_item(img, 273, "F", "E")
    menu.move_item(img, 399, "A", "F")
    menu.rename_text(img, 1, "OK")
    assert img.j and all(isinstance(j[3], str) and j[3] for j in img.j)
    ops = final(img, [])
    assert all(o["note"].startswith("#89: ") and "None" not in o["note"] for o in ops)


# ---- #164: gaps found by the 2.7 mutation run ----

def test_an_unallocated_id_is_refused_with_the_whole_range():
    with pytest.raises(AllocError, match=r"^element id 4808 is not allocated \(new ids are 4708-4807\)$"):
        menu.check_id("rows", 4808)


def test_an_element_without_a_note_is_journalled_by_id_and_owner():
    img = world()
    menu.relocate_elements(img)
    menu.put_element(img, "rows", 4780, [b"\x01" * 24])
    assert "element 4780 (rows)" in [j[3] for j in img.j]


def test_the_table_copies_name_the_stock_bytes_they_come_from():
    """src: merge_ops then writes copy pieces, not Olympus bytes"""
    img = world()
    menu.relocate_tables(img)
    src = {j[1] + B: j[4] for j in img.j}
    assert src[menu.OP52_NEW] == W.OP52_OLD - B and src[menu.ITEMS_NEW] == W.ITEMS_OLD - B


def test_writes_at_one_address_keep_their_order_in_the_note():
    img = world()
    a = menu.CLAIM[0]
    img.wr(a, b"\x01\x02\x03\x04", "z first")
    img.wr(a, b"\x05\x06", "a second")
    op, = menu.merge_ops([], img)
    assert (op["offset"], op["new"], op["note"]) == (hex(a - B), "05060304", "#89: z first; a second")


def test_image_takes_the_patched_and_the_stock_code_of_blocks_0_and_1(monkeypatch):
    from types import SimpleNamespace as NS
    files = {b"stock": [NS(code=b"s0"), NS(code=b"s1"), NS(code=b"s2")], b"patched": [NS(code=b"p0"), NS(code=b"p1"), NS(code=b"p2")]}
    monkeypatch.setattr(bm.make, "apply", lambda stock, ops: (b"patched", {}) if (stock, ops) == (b"stock", ["op"]) else None)
    monkeypatch.setattr(bm, "unpack", lambda f: (files[f], b"tail"))
    img = bm.image(["op"], b"stock")
    assert (img.c, img.p, img.stock) == ([b"p0", b"p1"], [b"p0", b"p1"], [b"s0", b"s1"])


@pytest.mark.parametrize("stage, want", [(0, ["elements", "end", "f0"]), (1, ["elements", "end", "f0", "tables", "f1"]),
                                         (2, ["elements", "end", "f0", "tables", "f1", "f2"])])
def test_build_one_applies_the_features_up_to_its_stage_in_order(monkeypatch, stage, want):
    img, calls = object(), []
    monkeypatch.setattr(bm, "image", lambda ops, stock: img if (ops, stock) == (["base"], b"stock") else None)
    monkeypatch.setattr(bm, "features", lambda: [{"stage": k, "name": f"f{k}"} for k in range(4)])
    monkeypatch.setattr(bm, "apply_feature", lambda i, f: calls.append(f["name"] if i is img else "wrong image"))
    for name, tag in (("relocate_elements", "elements"), ("raise_seg_a_end", "end"), ("relocate_tables", "tables")):
        monkeypatch.setattr(menu, name, lambda i, tag=tag: calls.append(tag if i is img else "wrong image"))
    monkeypatch.setattr(menu, "merge_ops", lambda ops, i: ["merged"] if (ops, i) == (["base"], img) else None)
    assert bm.build_one({"ops": ["base"]}, b"stock", stage) == (img, ["merged"]) and calls == want
