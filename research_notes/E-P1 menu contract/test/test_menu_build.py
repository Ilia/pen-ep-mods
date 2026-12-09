"""The three builds on the real image (T2, T3, T4, T7, T8, T9 and the screen invariants). Slow (about 90 s: three full builds), so not part of the
mutation run. uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 menu contract/test/test_menu_build.py"
"""
import copy, hashlib, json, struct, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_menu as bm
import menu
from menu import B, P16, P32, ROOT
from test_menu import invariants

sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

NAMES = ["e-p1-v26-menu0", "e-p1-v26-menu1", "e-p1-v26-menu"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("b89")
    return bm.main(d, False), d


@pytest.fixture(scope="module")
def base():
    spec = json.loads((ROOT / f"builds/{bm.BASE_SPEC}.json").read_text())
    stock = (ROOT / "firmware" / bm.STOCK).read_bytes()
    return spec, stock, bm.image(spec["ops"], stock)


def old_table(img):
    n = img.u16(menu.ELEM_COUNT)
    return [img.u32(img.u32(menu.ELEM_CELL) + 4 * i) for i in range(n)]


def test_base_is_unchanged_on_disk_and_the_specs_are_new(base):
    spec, stock, _ = base
    assert hashlib.sha256(stock).hexdigest() == spec["stock_sha256"]
    assert hashlib.sha256(make.apply(stock, spec["ops"])[0]).hexdigest().startswith("37d75adc")       # the sa-both2 the owner tested
    assert not any((ROOT / f"builds/{n}.json").exists() and json.loads((ROOT / f"builds/{n}.json").read_text()).get("name") != n for n in NAMES)


# ---- T2 / A3: nothing else changes ----

def test_a_build_without_features_changes_only_the_relocation_sites(base):
    spec, stock, img = base
    img = copy.deepcopy(img)                                   # the module's base image stays as the base
    menu.relocate_elements(img)
    menu.raise_seg_a_end(img)
    diff = [i for i in range(len(img.c[0])) if img.c[0][i] != img.p[0][i]]
    addr = [B + i for i in diff]
    ok = lambda a: menu.TABLE_NEW <= a < menu.TABLE_NEW + 4 * menu.TABLE_SLOTS or menu.ELEM_CELL <= a < menu.ELEM_COUNT + 4 or menu.END_IMM <= a < menu.END_IMM + 4
    assert addr and all(ok(a) for a in addr)
    assert img.c[1] == bytearray(img.p[1])


@pytest.mark.parametrize("name", NAMES)
def test_every_changed_byte_is_a_declared_write(built, base, name):
    (res, _) = built
    img = res[name][0]
    written = set()
    for blk, off, n, _, _ in img.j:
        written |= {(blk, off + i) for i in range(n)}
    diff = set()
    for blk in (0, 1):
        diff |= {(blk, i) for i in range(len(img.c[blk])) if img.c[blk][i] != img.p[blk][i]}
    assert diff and diff <= written


@pytest.mark.parametrize("name, sites", [
    ("e-p1-v26-menu0", {"element count", "element table cell", "item pair", "seg A copy end"}),
    ("e-p1-v26-menu1", {"element count", "element table cell", "item pair", "seg A copy end", "op-52 reference", "op-52 count", "item table reference",
                        "group record", "group list", "screen 5 state table", "screen 5 state map"}),
])
def test_in_place_sites_per_stage(built, name, sites):
    assert built[0][name][0].sites == sites
    if name == "e-p1-v26-menu":
        assert built[0][name][0].sites == built[0]["e-p1-v26-menu1"][0].sites


# ---- T3 / T7: the element table ----

@pytest.mark.parametrize("name", NAMES)
def test_new_table_equals_the_old_one_for_every_stock_id(built, base, name):
    img = built[0][name][0]
    old = old_table(base[2])
    assert len(old) == 4708
    assert img.u32(menu.ELEM_CELL) == menu.TABLE_NEW and img.u32(menu.ELEM_COUNT) == 5120
    assert [img.u32(menu.TABLE_NEW + 4 * i) for i in range(4708)] == old
    new_ids = {i for i in range(4708, 5120) if img.u32(menu.TABLE_NEW + 4 * i) != menu.EMPTY}
    assert new_ids == ({4708} if name == "e-p1-v26-menu0" else {4708, 4780})


@pytest.mark.parametrize("name", NAMES)
def test_every_element_walks_to_an_end_record_inside_the_loaded_image(built, name):
    img = built[0][name][0]
    for i in range(5120):
        a = img.u32(menu.TABLE_NEW + 4 * i)
        assert B <= a < menu.NEW_END, i
        recs = menu.read_element(img, i)
        assert recs[-1] == bytes(24) and a + 24 * len(recs) <= menu.NEW_END


@pytest.mark.parametrize("name", NAMES)
def test_the_canary_and_the_demo_row_are_exact_clones(built, name):
    img = built[0][name][0]
    assert menu.read_element(img, 4708) == menu.read_element(img, 587) and len(menu.read_element(img, 587)) == 6
    assert dict(menu.pairs(img))[264] == 4708
    if name != "e-p1-v26-menu0":
        assert menu.read_element(img, 4780) == menu.read_element(img, 764)
        assert dict(menu.pairs(img))[399] == 4780


# ---- T4: stage 1 tables ----

@pytest.mark.parametrize("name", NAMES[1:])
def test_op52_and_item_copies_decode_to_the_old_tables(built, base, name):
    img, old = built[0][name][0], base[2]
    n = old.rd(menu.OP52_COUNT, 1)[0]
    assert n == 122 and img.rd(menu.OP52_COUNT, 1)[0] == n <= 255
    assert img.u32(menu.OP52_REF) == menu.OP52_NEW and img.rd(menu.OP52_NEW, 16 * n) == old.rd(old.u32(menu.OP52_REF), 16 * n)
    assert all(img.u32(r) == menu.ITEMS_NEW for r in menu.ITEMS_REFS)
    new, was = menu.pairs(img), menu.pairs(base[2])
    assert len(new) == len(was) == 124 and img.rd(menu.ITEMS_NEW + 4 * 124, 4) == P16(2000, 0)
    assert [p for p in new if p != (399, 4780) and p != (264, 4708)] == [p for p in was if p not in ((399, 764), (264, 587))]
    assert menu.ITEMS_NEW + 4 * 125 <= menu.ITEMS_NEW + 4 * (menu.ITEMS_CAP + 1)


def test_stage_zero_leaves_the_stage_one_tables_alone(built, base):
    img = built[0]["e-p1-v26-menu0"][0]
    assert img.u32(menu.OP52_REF) == base[2].u32(menu.OP52_REF) and img.u32(menu.ITEMS_REFS[0]) == base[2].u32(menu.ITEMS_REFS[0])


# ---- groups, states, text ----

GROUPS = {
    "e-p1-v26-menu0": {"A": [36, 256, 257, 118, 267, 55, 417, 264, 399, 30], "E": [90, 2, 158, 9, 221, 175, 360, 272, 261, 2215], "F": [24, 27, 177, 273, 176]},
    "e-p1-v26-menu1": {"A": [36, 256, 257, 118, 267, 55, 417, 264, 30], "E": [90, 2, 158, 9, 221, 175, 360, 272, 261, 2215], "F": [24, 27, 177, 273, 176, 399]},
    "e-p1-v26-menu": {"A": [36, 256, 257, 118, 267, 55, 417, 264, 30], "E": [90, 2, 158, 9, 221, 175, 360, 272, 261, 2215, 273], "F": [24, 27, 177, 176, 399]},
}


@pytest.mark.parametrize("name", NAMES)
def test_group_lists_and_screen_states_agree(built, name):
    img = built[0][name][0]
    for g, items in GROUPS[name].items():
        got, flags = menu.read_group(img, menu.GROUPS[g])
        assert got == items and flags == [1] * len(items)
    invariants(img)


def test_the_demo_row_appears_once_and_the_moved_rows_keep_their_states(built, base):
    old, new = menu.Screen(base[2]), menu.Screen(built[0]["e-p1-v26-menu"][0])
    assert (old.p3[399], old.p4[399], old.p3[273], old.p4[273]) == (new.p3[399], new.p4[399], new.p3[273], new.p4[273])
    assert old.n == new.n == 135
    for it in (399, 273):
        assert new.w(new.p3[it], 6) == old.w(old.p3[it], 6)                  # the list-state link of the row is untouched


def test_text_477_is_renamed_in_place_and_its_neighbours_are_untouched(built, base):
    img, old = built[0]["e-p1-v26-menu"][0], base[2]
    assert menu.text_record("MIN SHUTTER") == img.rd(0x21EB8C, 28, 1) and old.rd(0x21EB8C, 34, 1)[6:10] == bytes.fromhex("0b000100")
    assert img.rd(0x21EBAE, 16, 1) == old.rd(0x21EBAE, 16, 1) and img.rd(0x21EB72, 26, 1) == old.rd(0x21EB72, 26, 1)
    assert built[0]["e-p1-v26-menu1"][0].rd(0x21EB8C, 34, 1) == old.rd(0x21EB8C, 34, 1)


# ---- T8: allocation and claims ----

def test_the_claim_is_free_in_the_base_and_nobody_else_claims_it(base):
    img = base[2]
    assert img.rd(menu.CLAIM[0], menu.CLAIM[1] - menu.CLAIM[0]) == b"\xff" * (menu.CLAIM[1] - menu.CLAIM[0])
    bm.check_claims()
    rows = bm.readme_rows()
    assert any("#89" in r for r, _ in rows) and sum("0x6F4C9000-0x6F4CFFFF" in r for r, _ in rows) == 1


def test_a_range_in_the_claim_by_another_spec_is_refused():
    bm.check_claims([("| 0x6F4D0000-0x6F4D0010 | #1 |", [(0x6F4D0000, 0x6F4D0011)]), ("| #89 | x", [(0x6F4C9000, 0x6F4D0000)])])
    with pytest.raises(AssertionError, match="overlaps"):
        bm.check_claims([("| 0x6F4CFFFF-0x6F4D0010 | #1 |", [(0x6F4CFFFF, 0x6F4D0011)])])
    with pytest.raises(AssertionError):
        bm.check_claims([("| 0x6F4C8F00-0x6F4C9000 | #1 |", [(0x6F4C8F00, 0x6F4C9001)])])
    bm.check_claims([("| 0x6F4C8F00-0x6F4C8FFF | #1 |", [(0x6F4C8F00, 0x6F4C9000)])])


def test_feature_files_use_ids_of_their_owner():
    fs = bm.features()
    assert [(f["stage"], f["name"]) for f in fs] == [(0, "canary"), (1, "peaking_lvl_to_f"), (2, "slow_limit_to_e")]
    for f in fs:
        for c in f.get("clone", []):
            menu.check_id(f["owner"], c["dst"])


# ---- T9: the specs ----

@pytest.mark.parametrize("name", NAMES)
def test_spec_applies_verifies_and_reproduces_the_image(built, base, name):
    res, d = built
    spec = json.loads((d / f"{name}.json").read_text())
    assert spec["name"] == name and spec["stock_sha256"] == base[0]["stock_sha256"] and "sha256" not in spec and spec["description"]
    stock = base[1]
    patched, edits = make.apply(stock, spec["ops"])
    assert make.verify(stock, patched, edits) == []
    assert hashlib.sha256(patched).hexdigest() == res[name][2]
    pb = unpack(patched)[0]
    assert bytes(pb[0].code) == bytes(res[name][0].c[0])


@pytest.mark.parametrize("name, rewritten", [("e-p1-v26-menu0", set()), ("e-p1-v26-menu1", {0x19CFE0, 0x1AA3E0, 0x1AA5FC, 0x2DD480}), ("e-p1-v26-menu", {0x19CFE0, 0x1AA3E0, 0x1AA5FC, 0x2DD480})])
def test_the_base_ops_keep_their_place_and_only_the_known_ones_are_rewritten(built, base, name, rewritten):
    ops = built[0][name][1]
    bops = base[0]["ops"]
    assert len(ops) > len(bops)
    changed = set()
    for a, b in zip(bops, ops):
        assert (a["block"], a["offset"].lower(), a.get("expect"), a.get("expect_sha256")) == (b["block"], b["offset"].lower(), b.get("expect"), b.get("expect_sha256"))
        if a != b:
            changed.add(int(a["offset"], 16))
            assert "#89" in b["note"] and b["note"].startswith(a["note"])
    assert changed == rewritten
    assert all(o["note"].startswith("#89: ") for o in ops[len(bops):])


def test_the_stages_extend_each_other(built):
    r = built[0]
    n0 = [(o["block"], o["offset"]) for o in r["e-p1-v26-menu0"][1]]
    assert n0 and r["e-p1-v26-menu1"][2] != r["e-p1-v26-menu0"][2] != r["e-p1-v26-menu"][2]
    for o in r["e-p1-v26-menu0"][1][233:]:
        assert o in r["e-p1-v26-menu1"][1] or o["offset"] == "0x337be0"           # stage 0's new ops are stage 1's, the table op grows
