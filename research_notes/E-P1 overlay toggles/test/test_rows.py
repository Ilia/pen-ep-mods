"""#50 menu rows on the real image: every table a row needs, the untouched rest, and the stubs.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P1 overlay toggles/test"
"""
import copy, functools, hashlib, json, re, struct, subprocess, sys, tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_rows as br
from build_rows import B, P16, P32, ROOT, menu

METER, FILM, BATT = br.ROWS
BOTH = pytest.mark.parametrize("row", br.ROWS, ids=["meter", "film", "batt"])


@functools.lru_cache(None)
def base():
    """(image before the rows, stock file) from the pinned base spec: fnar carries every table; the compositor adds only code."""
    spec = json.loads((ROOT / "builds/e-p1-v27-fnar.json").read_text())
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    return br.build_menu.image(spec["ops"], stock), stock


@functools.lru_cache(None)
def pinned():
    spec = json.loads((ROOT / f"builds/{br.NAME}.json").read_text())
    return spec, br.build_menu.image(spec["ops"], base()[1])


base()                                                          # once, before mutmut forks a worker per mutant


def built():
    img = copy.deepcopy(base()[0])
    br.add_rows(img, br.ROWS)
    return img, None


@functools.lru_cache(None)
def linked():
    """{address: bytes} of the five stub ops."""
    with tempfile.TemporaryDirectory() as d:
        return {int(o["offset"], 16) + B: bytes.fromhex(o["new"]) for o in br.stubs(Path(d), base()[0].stock[0])}


def at(a, n):
    """n bytes at `a` (either alias) from the linked stubs."""
    a = a & 0x0FFFFFFF | 0x60000000
    for lo, data in linked().items():
        lo = lo & 0x0FFFFFFF | 0x60000000
        if lo <= a and a + n <= lo + len(data):
            return data[a - lo:a - lo + n]
    raise KeyError(hex(a))


def fields(img, eid):
    return [struct.unpack("<12H", r) for r in menu.read_element(img, eid)[:-1]]


def op52(img):
    t = img.u32(menu.OP52_REF)
    return [tuple(img.u32(t + 16 * i + 4 * k) for k in range(4)) for i in range(img.rd(menu.OP52_COUNT, 1)[0])]


def text(img, idx):
    p = struct.unpack("<I", img.rd(menu.TEXT_TABLE + 16 * idx, 4, 1))[0]
    a = p - 0x40000000
    n, kind = img.u16(a), img.u16(a + 2)
    return p, kind, img.rd(a + 4, 2 * n).decode("utf-16-le"), img.u16(a + 4 + 2 * n)


@BOTH
def test_the_five_elements_are_the_stock_row_with_our_item_and_label(row):
    img, _ = built()
    ids = dict(zip(br.MODEL_IDS, row["ids"])) | {br.MODEL: row["item"], br.MODEL_LABEL: row["text"] + 56}
    changed = set()
    for src, dst in zip(br.MODEL_IDS, row["ids"]):
        was, now = fields(img, src), fields(img, dst)
        assert len(was) == len(now)
        for a, b in zip(was, now):
            assert b == tuple(ids.get(x, x) for x in a)
            changed |= {x for x, y in zip(a, b) if x != y}
    assert changed == {609, 610, 267, 524}                       # nothing in the stock row points back at the row itself (608)
    r = fields(img, row["ids"][0])
    assert r[1][4] == row["text"] + 56 and r[2][4:7] == (row["ids"][1], row["ids"][2], row["item"])
    assert [fields(img, e)[0][4] for e in row["ids"][3:]] == [156, 154]                  # OFF, ON


def test_swap_leaves_the_opcode_and_the_pointer_fields():
    r = P16(7, 7, 1, 7, 2, 3, 4, 5, 6, 7, 7, 7)
    assert struct.unpack("<12H", br.swap([r], 7, 9)[0]) == (7, 9, 1, 9, 2, 3, 4, 5, 6, 9, 7, 7)
    assert br.words(r) == r and br.words(r, f0=1, f11=2) == P16(1, 7, 1, 7, 2, 3, 4, 5, 6, 7, 7, 2)


@BOTH
def test_the_item_finds_its_row_and_the_values_their_elements(row):
    img, _ = built()
    assert [e for i, e in menu.pairs(img) if i == row["item"]] == [row["ids"][0]]
    table = op52(img)
    mine = [e for e in table if e[0] & 0xFFFF == row["item"]]
    model = next(e for e in table if e[0] & 0xFFFF == br.MODEL)
    assert len(mine) == 1 and mine[0][0] == row["item"] and mine[0][2:] == model[2:] == (2, br.key_function(img))
    assert img.rd(mine[0][1], 24) == struct.pack("<HHIHH", 1, 0, 0, row["ids"][3], 0) + struct.pack("<HHIHH", 1, 0, 1, row["ids"][4], 0)
    assert img.rd(model[1], 8) == img.rd(mine[0][1], 8)


def test_the_key_function_is_read_from_the_models_own_entry():
    """#164: in the stock table entry 0 has the same key function, so the real image cannot tell the two apart"""
    img = copy.deepcopy(base()[0])
    t = img.u32(menu.OP52_REF)
    i = next(i for i in range(img.rd(menu.OP52_COUNT, 1)[0]) if img.u32(t + 16 * i) & 0xFFFF == br.MODEL)
    img.wr(t + 16 * i + 12, P32(0x6F123456), "another key function", site="test")
    assert i > 0 and br.key_function(img) == 0x6F123456


def test_new_tables_are_word_aligned_wherever_the_arena_stands():
    """#164: the camera reads them with 32-bit loads"""
    img = copy.deepcopy(base()[0])
    img.arena += 2
    entry = br.op52_entry(img, METER)
    assert img.arena % 4 == 0 and struct.unpack("<4I", entry)[1] % 4 == 0
    img.arena += 2
    br.move_table(img, menu.STATE_MAP_CELL, P32(1), P32(2), b"", "screen 5 state map")
    assert img.u32(menu.STATE_MAP_CELL) % 4 == 0


def test_stock_items_keep_their_first_pair_and_value_list():
    img, _ = built()
    before = copy.deepcopy(base()[0])
    first = lambda ps: dict(reversed(ps))
    was, now = first(menu.pairs(before)), first(menu.pairs(img))
    assert {k: v for k, v in now.items() if was.get(k) != v} == {264: 4708, 7041: 4781, 7042: 4786, 7040: 4791}
    assert op52(img)[:122] == op52(before)


@BOTH
def test_the_value_record_is_the_stock_one_with_our_item_and_is_loaded_at_start_up(row):
    img = base()[0]
    nodes = struct.unpack("<7I", at(0xAF335F00, 28))
    a = nodes[2 * br.ROWS.index(row)]
    model = next(0x6F4A40A8 + 20 * i for i in range(275) if img.u16(0x6F4A40A8 + 20 * i) == br.MODEL)
    rec = at(a, 20)
    assert a % 4 == 0 and rec[:4] == P16(row["item"], 128) and nodes[6] == 0
    assert rec[2:4] == img.rd(model + 2, 2) and rec[8:20] == img.rd(model + 8, 12)
    lst = struct.unpack("<I", rec[4:8])[0]
    assert at(lst, 2) == b"\0\1" == img.rd(img.u32(model + 4), 2)
    for p in (a, lst):                                         # in stock's loaded sections, not the raised tail of section A
        assert 0x6F1A0000 <= p & 0x0FFFFFFF | 0x60000000 < 0x6F34A000


def test_the_menus_hold_the_rows_last_and_every_link_agrees():
    img, _ = built()
    s = menu.Screen(img)
    group = lambda t: menu.read_group(img, br.GROUPS[t])
    assert group("A") == ([36, 256, 257, 118, 267, 55, 417, 264, 399, 30, 7041], [1] * 11)      # PEAKING LVL right under PEAKING
    assert group("F") == ([24, 27, 177, 176], [1] * 4)                                    # the flash menu as stock
    assert group("D") == ([422, 1013, 28, 48, 119, 52, 362, 2174, 427, 149, 398, 157, 7042, 7040], [1] * 7 + [2] + [1] * 6)   # DISP: FILM NAME, BATTERY % last
    assert group("E")[0][-1] == 273
    item = {v: k for k, v in s.p3.items()}
    for t in "ADEF":
        rows = s.tab_rows(br.TAB[t])
        assert [item[r] for r in rows] == group(t)[0]
        assert [s.m(r) >> 8 & 0xFF for r in rows] == list(range(1, len(rows) + 1))
        for r in rows:
            assert s.w(s.w(r, 2), 0) == r and s.w(s.w(r, 0), 2) == r
        for i, r in zip(group(t)[0], rows):
            if i in s.p4:
                l = s.p4[i]
                assert s.m(l) == s.m(r) + 1 and s.w(r, 6) == s.w(r, 8) == l
    # one walk down from Custom A's first row passes every row of every menu once and comes back
    seen, at = [], s.tab_rows(0)[0]
    while at not in seen:
        seen.append(at)
        at = s.w(at, 2)
    assert at == seen[0] and {s.p3[i] for t in "ADEF" for i in group(t)[0]} <= set(seen)


@BOTH
def test_the_new_states_behave_as_the_stock_rows(row):
    img, _ = built()
    s = menu.Screen(img)
    r, l, mr, ml = s.p3[row["item"]], s.p4[row["item"]], s.p3[br.MODEL], s.p4[br.MODEL]
    assert (r, l) == {7041: (135, 136), 7042: (137, 138), 7040: (139, 140)}[row["item"]] and s.n == 141
    assert [s.w(r, k) for k in (1, 3, 5, 7, 9, 10, 11, 12)] == [s.w(mr, k) for k in (1, 3, 5, 7, 9, 10, 11, 12)]
    assert s.w(r, 4) == br.TAB[row["tab"]]
    assert [s.w(l, k) for k in range(13)] == [{ml: l, mr: r, 0x200000 | ml: 0x200000 | l}.get(v, v) for v in (s.w(ml, k) for k in range(13))]


def test_the_state_tables_are_the_old_ones_plus_ours():
    img, before = built()[0], base()[0]
    a, b = menu.Screen(img), menu.Screen(before)
    assert a.tbl == b.tbl and a.n == b.n + 6
    assert [a.p3[i] for i in b.p3] == list(b.p3.values()) and [a.p4[i] for i in b.p4] == list(b.p4.values())
    assert set(a.p3) - set(b.p3) == set(a.p4) - set(b.p4) == {7040, 7041, 7042}
    same = [s for s in range(b.n) if a.m(s) != b.m(s)]
    moved = {b.p3[i] for i in (273, 176, 157)} | {b.p4[i] for i in (273, 176, 157)}
    assert set(same) <= moved
    assert a.smap % 4 == 0 and all(img.u32(menu.DESC + k) % 4 == 0 for k in (12, 16))


def test_a_state_table_without_room_is_refused(monkeypatch):
    for end, ok in ((0x6F3300A4, True), (0x6F3300A3, False)):
        monkeypatch.setattr(br, "STATE_END", end)
        img = copy.deepcopy(base()[0])
        if ok:
            br.grow_screen(img, br.ROWS)
        else:
            with pytest.raises(menu.AllocError, match="cannot grow in place"):
                br.grow_screen(img, br.ROWS)
    monkeypatch.undo()
    img = copy.deepcopy(base()[0])
    img.c[0][0x6F3300A3 - B] = 0
    with pytest.raises(menu.AllocError, match="cannot grow in place"):
        br.grow_screen(img, br.ROWS)


@BOTH
def test_the_label_is_reached_by_its_uncached_name(row):
    img, _ = built()
    p, kind, s, end = text(img, row["text"])
    assert p >> 24 == 0xAF and menu.ARENA[0] <= p - 0x40000000 < menu.ARENA[1]
    assert (kind, s, end) == (1, row["label"], 0)


def test_the_label_texts_are_free():
    """549-551 are the print sizes B1-B3 (PictBridge): one element each, no row and no other text of the build uses them."""
    img, before = built()[0], base()[0]
    for idx, was, eid in ((549, "B1", 3142), (550, "B2", 3143), (551, "B3", 3144)):
        a = struct.unpack("<I", before.rd(menu.TEXT_TABLE + 16 * idx, 4, 1))[0] - menu.TEXT_BASE
        assert before.rd(a, 10, 1) == menu.text_record(was)
        gui = idx + 56
        users = [e for e in range(4708) if menu.elem_addr(before, e) != menu.EMPTY and any(gui in f[1:10] for f in fields(before, e))
                 and any((f[0], f[4]) == (8, gui) or (f[0], f[1]) == (3, gui) or (f[0], f[5]) == (8, gui) and f[1] == 20 for f in fields(before, e))]
        assert users == [eid]
    assert [i for i in range(1500) if img.rd(menu.TEXT_TABLE + 16 * i, 4, 1) != before.rd(menu.TEXT_TABLE + 16 * i, 4, 1)] == [549, 550, 551]


def test_only_named_places_change():
    img, before = built()[0], base()[0]
    named = [(0x6F1BB0C3, 4), (0x6F32FF6C, 312), (0x6F3633D8, 4), (0x6F3633F3, 1), (0x6F365C6B, 4), (0x6F365C99, 4), (0x6F3ECA80, 8),
             (menu.STATE_MAP_CELL, 4), (menu.DESC, 20), (0x6F46E898, 0x6F46EA34 - 0x6F46E898), (0x6F33BA1C, 40),
             (menu.Screen(before).tbl, 52 * 135), (menu.Screen(before).smap, 4 * 135), (menu.CLAIM[0], menu.CLAIM[1] - menu.CLAIM[0])]
    where = [B + i for i, (x, y) in enumerate(zip(img.c[0], before.c[0])) if x != y]
    assert not [hex(a) for a in where if not any(lo <= a < lo + n for lo, n in named)]
    assert img.sites >= {"screen 5 state table", "screen 5 state map", "screen 5 state count", "screen 5 row-state list", "screen 5 pop-up-state list"}


def test_the_stubs_are_five_ops_over_free_or_hooked_bytes(tmp_path):
    ops = br.stubs(tmp_path, base()[0].stock[0])
    at = {int(o["offset"], 16) + B: bytes.fromhex(o["new"]) for o in ops}
    hooks = {0x6F34CA1E: 5, 0x6F34CA65: 5, 0x6F39BBE6: 6, 0x6F39AFB8: 5, 0x6F39AF50: 5, 0x6F39B089: 5, 0x6F39B021: 5, 0x6F39ADCF: 7, 0x6F39AE4D: 7}
    assert sorted(at) == sorted([0x6F335C00, 0x6F335F00, *hooks]) and {a: len(at[a]) for a in hooks} == hooks
    assert at[0x6F335F00][28:] == bytes(64)                       # both working tables start at 0
    code = at[0x6F335C00]
    # what a hook overwrites is replayed, followed by the jump behind the hook: `mov 6000,d1`, `cmp 9,d2`, `clr d2` for the two table
    # getters (their `cmp d2,d0; blt` never branches for an id cleared to 16 bits), `cmp 20,d3; blt` for the copy loops
    jump = lambda i, to: code[i:i + 5] == b"\xdc" + struct.pack("<i", to - (0x6F335C00 + i))
    assert jump(code.index(bytes.fromhex("2d7017")) + 3, 0x6F34CA23) and jump(code.index(bytes.fromhex("8daa09")) + 3, 0x6F34CA6A)
    to_ = lambda i: 0x6F335C00 + i + struct.unpack("<i", code[i + 1:i + 5])[0]
    backs = [i for i in range(len(code) - 4) if code[i] == 0xDC and not 0x6F335C00 <= to_(i) < 0x6F335C00 + len(code) and B <= to_(i) < 0x6F4D0000]
    targets = {0x6F335C00 + i + struct.unpack("<i", code[i + 1:i + 5])[0] for i in backs}
    assert targets == {0x6F34CA23, 0x6F34CA6A, 0x6F39BBB5, 0x6F39AFBD, 0x6F39AF55, 0x6F39B08E, 0x6F39B026, 0x6F39ADB6, 0x6F39AE34}
    for i in backs:
        to = 0x6F335C00 + i + struct.unpack("<i", code[i + 1:i + 5])[0]
        if to in (0x6F39AFBD, 0x6F39B08E):
            assert code[i - 1] == 0x08                            # clr d2
    for h in (0x6F39ADCF, 0x6F39AE4D):                            # each copy-loop hook lands on the replayed `cmp 20,d3`
        entry = h + struct.unpack("<i", at[h][1:5])[0] - 0x6F335C00
        assert at[h][5:] == b"\xcb\xcb" and code[entry:entry + 2] == bytes.fromhex("af14") and code[entry + 2] == 0xC0
    assert all(o["note"].startswith("#50 rows: .") for o in ops)
    for a, new in at.items():
        if a not in hooks:
            assert base()[0].free(a, len(new))
        else:
            assert new[0] == 0xDC and 0x6F335C00 <= a + struct.unpack("<i", new[1:5])[0] < 0x6F335C00 + len(code)


def test_a_stub_over_used_bytes_is_refused(tmp_path):
    stock0 = bytearray(base()[0].stock[0])
    stock0[0x6F335C10 - B] = 0
    with pytest.raises(AssertionError, match="#50 rows: .text"):
        br.stubs(tmp_path, bytes(stock0))


def test_a_failed_assembler_or_linker_stops_the_build_even_with_old_files_there(tmp_path, monkeypatch):
    stock0, out = base()[0].stock[0], tmp_path / "out"
    out.mkdir()
    br.stubs(out, stock0)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/rows.S").write_text((br.HERE / "src/rows.S").read_text())
    (tmp_path / "src/rows.ld").write_text("not a link script\n")
    monkeypatch.setattr(br, "HERE", tmp_path)
    with pytest.raises(subprocess.CalledProcessError, match="-ld"):
        br.stubs(out, stock0)
    (tmp_path / "src/rows.ld").write_text((Path(__file__).resolve().parents[1] / "src/rows.ld").read_text())
    br.stubs(out, stock0)
    (tmp_path / "src/rows.S").write_text("\tnot an instruction\n")
    with pytest.raises(subprocess.CalledProcessError, match="-as"):
        br.stubs(out, stock0)


def test_the_pinned_build_has_these_rows_and_stubs(tmp_path):
    spec, img = pinned()
    made, _ = built()
    assert spec["name"] == br.NAME and spec["description"] == br.DESCRIPTION
    for lo, hi in (menu.CLAIM, (0x6F32E400, 0x6F3300A4), (0x6F46E898, 0x6F46EA38), (menu.DESC, menu.DESC + 20)):
        assert img.rd(lo, hi - lo) == made.rd(lo, hi - lo)
    assert bytes(img.c[1]) == bytes(made.c[1])
    for o in br.stubs(tmp_path, base()[0].stock[0]):
        assert img.rd(int(o["offset"], 16) + B, len(o["new"]) // 2).hex() == o["new"]


def test_the_marks_body_replaces_the_crop_one_in_its_erased_run(tmp_path):
    ops = json.loads((ROOT / "builds/e-p1-v27-fnar.json").read_text())["ops"]
    stock0 = base()[0].stock[0]
    new = br.marks_body(tmp_path, ops, stock0)
    diff = [(a, b) for a, b in zip(ops, new) if a != b]
    assert len(new) == len(ops) and len(diff) == 1 and diff[0][0]["note"].startswith("#163: sa_body")
    op = diff[0][1]
    assert (op["block"], op["offset"]) == (0, "0x24ae0") and 754 < len(op["new"]) // 2 <= 0xDF0 and op["note"].startswith("#49 #163: sa_body")
    assert op in pinned()[0]["ops"]
    with pytest.raises(AssertionError, match="#49"):                # not over a body that is already ours
        br.marks_body(tmp_path, new, stock0)
    used = bytearray(stock0)
    used[0x6F1B5F10 - B] = 0
    with pytest.raises(AssertionError, match="erased run"):
        br.marks_body(tmp_path, ops, bytes(used))


def test_the_info_ids_are_the_ones_the_compositor_reads():
    h = (ROOT / "sdk/features/ov/ov.h").read_text()
    ids = {k: int(v) for k, v in re.findall(r"#define OV_INFO_(\w+)\s+(\d+)u", h)}
    assert ids == {"BATT": BATT["item"], "METER": METER["item"], "FILM": FILM["item"], "STYLE": 40}


@pytest.mark.skipif("mutants" in str(Path(__file__)), reason="two full builds, 40 s")
def test_a_rebuild_gives_the_pinned_file(capsys):
    kept = (ROOT / f"builds/{br.NAME}.json").stat().st_mtime_ns
    with tempfile.TemporaryDirectory() as d:
        _, spec = br.main(Path(d).resolve() / "new", False)
        assert spec == pinned()[0] == json.loads((Path(d).resolve() / f"new/{br.NAME}.json").read_text())
    assert (ROOT / f"builds/{br.NAME}.json").stat().st_mtime_ns == kept, "without write, builds/ is not touched"
    patched, _ = br.make.apply(base()[1], spec["ops"])
    assert hashlib.sha256(patched).hexdigest() == spec["sha256"] and spec["sha256"] in capsys.readouterr().out


@pytest.mark.skipif("mutants" in str(Path(__file__)), reason="two full builds, 40 s")
def test_the_final_release_is_the_alpha_with_one_byte_changed_and_no_pin(capsys):
    """#179: the self-check's first weight, so FIRMWARE shows BODY 2.7"""
    kept = (ROOT / f"builds/{br.FINAL}.json").stat().st_mtime_ns
    with tempfile.TemporaryDirectory() as d:
        _, spec = br.main(Path(d).resolve() / "new", False, True)
        assert spec == json.loads((ROOT / f"builds/{br.FINAL}.json").read_text()) == json.loads((Path(d).resolve() / f"new/{br.FINAL}.json").read_text())
    assert (ROOT / f"builds/{br.FINAL}.json").stat().st_mtime_ns == kept, "without write, builds/ is not touched"
    assert (spec["name"], spec["description"], "sha256" in spec) == ("e-p1-v27", br.FINAL_DESCRIPTION, False)
    now, was = (br.build_menu.image(s["ops"], base()[1]) for s in (spec, pinned()[0]))
    diff = [(k, i + B if k == 0 else i, a, b) for k in range(len(was.c)) for i, (a, b) in enumerate(zip(was.c[k], now.c[k])) if a != b]
    assert diff == [(0, 0x6F33506C, 1, 2)] and [len(c) for c in was.c] == [len(c) for c in now.c]
    patched, _ = br.make.apply(base()[1], spec["ops"])
    assert hashlib.sha256(patched).hexdigest() in capsys.readouterr().out and br.make.shown_version(bytes(now.c[0])) == "27"
