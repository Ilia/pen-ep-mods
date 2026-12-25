"""The E-P2 menu rows (rows_e070.py), read back from the finished image the way the camera's tables are read, and compared with stock.
The reader below shares no code with the builder. One dry-run build serves all tests: over the E070 stock file, or over the base spec that
E070_BASE names ("stock" below is then the base image; run it on every base the rows are merged into)."""
import json, os, struct, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import lvmap                                              # noqa: E402
if not (lvmap.ROOT / "firmware" / f"{lvmap.STOCK[2][0]}.BIN").exists():
    pytest.skip("stock image not linked into firmware/", allow_module_level=True)
import rows_e070 as rw                                    # noqa: E402

B = 0x6F181420
A_STOCK, D_STOCK = [36, 258, 259, 119, 269, 55, 419], [2237, 1013, 28, 48, 120, 52, 364, 2174, 429, 400, 158, 82]
E_STOCK, F_STOCK = [91, 2, 159, 9, 222, 176, 362, 274, 263, 2215], [24, 27, 178, 275, 177]
WANT = {266: ("PEAKING", [(0, "OFF"), (1, "R"), (2, "Ye"), (3, "W")]), 401: ("PEAKING LVL", [(1, "LOW"), (0, "NORMAL"), (2, "HIGH")]),
        30: ("ZEBRA", [(0, "OFF"), (1, "LOW"), (2, "NORMAL"), (3, "HIGH")]), 7041: ("FOCUS METER", [(0, "OFF"), (1, "ON")]),
        7042: ("FILM NAME", [(0, "OFF"), (1, "ON")]), 7040: ("BATTERY %", [(0, "OFF"), (1, "ON"), (2, "RAW")])}


class Cam:
    """Tables of an image, by the pointers the code uses."""

    def __init__(self, c0, c1):
        self.c0, self.c1 = bytes(c0), bytes(c1)

    def at(self, a, n):
        a = a & 0x0FFFFFFF | 0x60000000
        return self.c0[a - B:a - B + n]

    def u32(self, a):
        return struct.unpack("<I", self.at(a, 4))[0]

    def u16(self, a):
        return struct.unpack("<H", self.at(a, 2))[0]

    def element(self, e):
        assert e < self.u32(0x6F416C78)
        a, out = self.u32(self.u32(0x6F416C74) + 4 * e), []
        while any(self.at(a, 24)):
            out.append(struct.unpack("<12H", self.at(a, 24)))
            a += 24
        return out

    def pair(self, item):
        a = self.u32(0x6F38DBEE)
        assert a == self.u32(0x6F38DC1C)
        while self.u16(a) != 2000:
            if self.u16(a) == item:
                return self.u16(a + 2)
            a += 4

    def op52(self, item):
        t, n = self.u32(0x6F38B2B6), self.at(0x6F38B2D1, 1)[0]
        for i in range(n):
            if self.u16(t + 16 * i) == item:
                lst, k = self.u32(t + 16 * i + 4), self.u32(t + 16 * i + 8)
                return self.u32(t + 16 * i + 12), [struct.unpack("<HHIHH", self.at(lst + 12 * j, 12)) for j in range(k)]

    def text(self, gui):
        p = struct.unpack_from("<I", self.c1, 0x2CAC3C + 16 * (gui - 58))[0]
        b = self.at(p, 120) if B <= (p & 0x0FFFFFFF | 0x60000000) < B + len(self.c0) else self.c1[p - 0xAFBF4660:][:120]
        out, k = "", 0
        while (n := struct.unpack_from("<H", b, k)[0]):
            out += b[k + 4:k + 4 + 2 * n].decode("utf-16-le")
            k += 4 + 2 * n
        return out

    def group(self, rec):
        _, pi, n, pf = struct.unpack("<4I", self.at(rec, 16))
        return [self.u16(pi + 2 * i) for i in range(n)], [self.u16(pf + 2 * i) for i in range(n)]

    def screen(self):
        n, _, tbl, p3, p4 = struct.unpack("<5I", self.at(0x6F4A5FD4, 20))
        smap = self.u32(0x6F49C4DC)

        def lst(a):
            out = {}
            while (v := self.u32(a)) != 2000:
                assert v & 0xFFFF not in out
                out[v & 0xFFFF] = v >> 16
                a += 4
            return out
        return [struct.unpack("<13I", self.at(tbl + 52 * s, 52)) for s in range(n)], [self.u32(smap + 4 * s) for s in range(n)], lst(p3), lst(p4)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("rows")
    base = json.loads(Path(os.environ["E070_BASE"]).read_text())["ops"] if "E070_BASE" in os.environ else []
    img, ops, sha = rw.build(out, base)
    code = bytearray(img.c[0])
    for o in ops:
        if o["note"].startswith("#136 rows: ."):
            new = bytes.fromhex(o["new"])
            code[int(o["offset"], 16):int(o["offset"], 16) + len(new)] = new
    return Cam(code, img.c[1]), Cam(img.p[0], img.p[1]), ops, sha, base


def test_groups(built):
    cam, stock = built[:2]
    before = {"A": A_STOCK, "D": D_STOCK, "E": E_STOCK, "F": F_STOCK}
    after = {"A": A_STOCK + [266, 401, 30, 7041], "D": D_STOCK + [7042, 7040], "E": E_STOCK + [275], "F": [24, 27, 178, 177]}
    for k, rec in rw.GROUPS.items():
        assert stock.group(rec)[0] == before[k] and cam.group(rec)[0] == after[k]
        was, now = (dict(zip(*c.group(rec))) for c in (stock, cam))
        assert all(now[i] == was.get(i, 1) for i in now), "flags"


def test_rows_labels_values_and_popups(built):
    cam = built[0]
    model = cam.element(cam.pair(269))
    seen = []
    for item, (label, values) in WANT.items():
        eid = cam.pair(item)
        row = cam.element(eid)
        assert len(row) == len(model) and [r[:2] for r in row] == [r[:2] for r in model]
        assert cam.text(row[1][4]) == label and row[2][6] == item and {r[4] for r in row[:1]} == {item}
        helpel, pop = cam.element(row[2][4]), cam.element(row[2][5])
        assert [r[4] for r in helpel[1:]] == [item, item]
        assert cam.text(pop[1][1]) == label and pop[1][2:4] == (216, 17)
        boxes, hits, texts = ([r for r in pop[2:] if r[0] == 21], [r for r in pop if r[:2] == (8, 43)], [r for r in pop if r[:2] == (8, 45)])
        n = len(values)
        assert (len(boxes), len(hits), len(texts), len(pop)) == (n, n, n, 2 + 3 * n)
        assert [r[4] for r in hits] == [r[6] for r in texts] == list(range(n))
        assert [cam.text(r[4]) for r in texts] == [t for _, t in values]
        assert [b[3] for b in boxes] == [h[3] for h in hits] == [t[3] - 16 for t in texts]
        key, lst = cam.op52(item)
        assert key == cam.op52(269)[0] and [v[2] for v in lst] == [v for v, _ in values]
        for v, (_, name) in zip(lst, values):
            val, = cam.element(v[3])
            assert cam.text(val[4]) == name and val[6] == item and val[2:4] == (220, 16)
        seen += [eid, row[2][4], row[2][5], *[v[3] for v in lst]]
    assert seen == list(range(4918, 4918 + len(seen))) and len(seen) == 36            # 4918-4953: BATTERY % has three values (RAW)


def test_value_records_match_the_menu_lists(built):
    """The pop-up line k writes list[k]: the value record of an item and its op-52 list hold the same values in the same order."""
    cam = built[0]
    recs = {cam.u16(0x6F4D46D4 + 20 * i): 0x6F4D46D4 + 20 * i for i in range(289)}
    a = 0x6F342B00
    while (r := cam.u32(a)):
        assert cam.u16(r) not in recs
        recs[cam.u16(r)] = r
        a += 8
    assert a == 0x6F342B00 + 5 * 8
    for item, (_, values) in WANT.items():
        r = recs[item]
        assert cam.u16(r + 2) == 128 and cam.u16(r + 12) == len(values) and cam.u16(r + 14) == 1 and cam.at(r + 16, 4) == bytes([0, 1, 0, 0])
        assert list(cam.at(cam.u32(r + 4), len(values))) == [v for v, _ in values]


def chain(states, smap, start, count):
    out, s = [], start
    for _ in range(count):
        out.append(s)
        s = states[s][2]
    return out


def test_states_chain_both_ways(built):
    """From the first row of A, down through every tab and back to the start; up is the reverse; every tab's rows are its group's items."""
    cam, stock = built[:2]
    states, smap, p3, p4 = cam.screen()
    old, omap, o3, o4 = stock.screen()
    assert (len(old), len(states)) == (130, 142)
    for tab, rec in enumerate((0x6F49C340, 0x6F49C378, 0x6F49C390, 0x6F49C3D0, 0x6F49C408, 0x6F49C42C, 0x6F49C45C, 0x6F49C484, 0x6F49C4A4)):
        for c, (st, mp, q3, q4) in ((cam, (states, smap, p3, p4)), (stock, (old, omap, o3, o4))):
            items = c.group(rec)[0]
            row = [q3[i] for i in items]
            assert [st[s][2] for s in row[:-1]] == row[1:] and [st[s][0] for s in row[1:]] == row[:-1], (tab, items)
            assert [mp[s] for s in row] == [tab + 1 << 16 | k << 8 for k, _ in enumerate(row, 1)] and {st[s][4] for s in row} == {tab}
            assert all(mp[q4[i]] == mp[q3[i]] | 1 for i in items if i in q4)
            before, after = st[row[0]][0], st[row[-1]][2]
            assert st[before][2] == row[0] and st[after][0] == row[-1], "neighbours outside the tab"
    for item in WANT:
        r, l = p3[item], p4[item]
        assert r >= 130 and states[r][6] == states[r][8] == l and states[l][4] == states[l][8] == states[l][10] == r
        mr, ml = o3[269], o4[269]
        assert [states[r][k] for k in (1, 3, 5, 7, 9, 10, 11, 12)] == [old[mr][k] for k in (1, 3, 5, 7, 9, 10, 11, 12)]
        assert [states[l][k] for k in (1, 3, 5, 6, 7, 9, 11, 12)] == [old[ml][k] for k in (1, 3, 5, 6, 7, 9, 11, 12)]
        assert states[l][0] == states[l][2] == 0x200000 | l


def test_three_and_four_value_lists_use_the_same_handlers_in_stock(built):
    """Stock rows with other value counts have the handler words of the model row's states."""
    stock = built[1]
    st, _, p3, p4 = stock.screen()
    counts = {}
    for item, l in p4.items():
        e = stock.op52(item)
        if e and [st[l][k] for k in (1, 3, 5, 7, 9, 11)] == [st[p4[269]][k] for k in (1, 3, 5, 7, 9, 11)]:
            counts.setdefault(len(e[1]), []).append(item)
    assert counts.get(3) and counts.get(4), counts


def test_min_shutter(built):
    cam, stock = built[:2]
    for c, want in ((stock, " SLOW LIMIT"), (cam, "MIN SHUTTER")):
        row = c.element(c.pair(275))
        assert c.text(row[1][4]).endswith(want) and c.text(c.element(row[2][5])[1][1]).endswith(want)
    assert cam.op52(275) == stock.op52(275)


def test_art_and_default(built):
    cam, stock = built[:2]
    for item, rec, n in ((30, 0x6F412600, 6), (266, 0x6F412390, 5), (401, 0x6F4125AC, 5)):
        l0, l1 = (list(c.at(c.u32(rec + 4), c.at(rec + 8, 1)[0])) for c in (stock, cam))
        assert cam.u32(rec) == item and len(l0) == n and l1 == [x for x in l0 if x != 10]
    assert (stock.u32(0x6F4CEBA4), cam.u32(0x6F4CEBA4)) == (1, 0)
    dis = lambda c: [t for _, _, t in lvmap.Body("x", c.c0, B).dis(0x6F40BEAA, 2)]
    assert dis(stock) == ["bne 0x6f40beda"] and dis(cam) == ["bne 0x6f40bed5"]


def test_untouched_menu_data(built):
    """Every other stock item keeps its row element, values, texts and grey record."""
    cam, stock = built[:2]
    a = stock.u32(0x6F38DBEE)
    while (item := stock.u16(a)) != 2000:
        if item not in WANT:
            assert cam.pair(item) == stock.pair(item) and cam.op52(item) == stock.op52(item)
        a += 4
    assert all(cam.u32(cam.u32(0x6F416C74) + 4 * e) == stock.u32(0x6F487FF0 + 4 * e) for e in range(4846))
    assert cam.u32(cam.u32(0x6F416C74) + 4 * 4954) == cam.u32(cam.u32(0x6F416C74) + 4 * 5119) == 0x6F4878D4
    changed = [t for t in range(700) if cam.c1[0x2CAC3C + 16 * t:][:16] != stock.c1[0x2CAC3C + 16 * t:][:16]]
    assert changed == list(range(564, 571))


def test_the_label_texts_are_free(built):
    """564-570 are the print sizes B1-B7 (PictBridge): used only as a kind 20 record's sixth field, by one element each."""
    stock = built[1]
    use = {t: [] for t in range(564, 571)}
    for e in range(4846):
        if stock.u32(0x6F487FF0 + 4 * e) >> 24 == 0x6F:
            for r in stock.element(e):
                for t in use:
                    if (r[0], r[4]) == (8, t + 58) and r[1] == 45 or (r[0], r[1]) == (3, t + 58) or (r[0], r[1], r[5]) == (8, 20, t + 58):
                        use[t].append((e, r[1]))
    assert [stock.text(t + 58) for t in use] == ["B1", "B2", "B3", "B4", "B5", "B6", "B7"]
    assert all(len(u) == 1 and u[0][1] == 20 for u in use.values()), use


def test_stubs_replace_whole_instructions_and_replay_them(built):
    cam, stock, ops = built[:3]
    st, now = lvmap.Body("stock", stock.c0, B), lvmap.Body("built", cam.c0, B)
    hooks = {0x6F373A3A: 5, 0x6F373A81: 5, 0x6F3C490A: 6, 0x6F3C3CDC: 5, 0x6F3C3C74: 5, 0x6F3C3DAD: 5, 0x6F3C3D45: 5, 0x6F3C3AF3: 7, 0x6F3C3B71: 7}
    at = {int(o["offset"], 16) + B: bytes.fromhex(o["new"]) for o in ops if o["note"].startswith("#136 rows: .")}
    assert {a: len(b) for a, b in at.items() if a in hooks} == hooks and set(at) - set(hooks) == {0x6F342800, 0x6F342B00}
    p1 = lvmap.load(1)
    e1 = dict(zip(hooks, (0x6F34CA1E, 0x6F34CA65, 0x6F39BBE6, 0x6F39AFB8, 0x6F39AF50, 0x6F39B089, 0x6F39B021, 0x6F39ADCF, 0x6F39AE4D)))
    for a, n in hooks.items():
        assert lvmap.whole(st, a, n) == n
        assert st.at(a, n) == p1.at(e1[a], n) or a == 0x6F3C490A
        target = now.dis(a, 5)[0][2]
        assert target.startswith("jmp 0x6f342"), target
    text = [t for _, _, t in now.dis(0x6F342800, len(at[0x6F342800]))]
    assert "cmp 289,d1" in text and "cmp 275,d1" not in text and "add 1615160504,a0" in text      # 0x604564B8
    calls = {t.split()[1] for t in text if t.startswith("call")}
    assert calls == {"0x6f1c1124,[d2,d3],12", "0x6f1c1171,[d2,d3,a2],16", "0x6f373a3a,[d2,d3],12"}
    back = {int(t.split()[1], 16) for t in text if t.startswith("jmp 0x6f3") and not t.startswith("jmp 0x6f342")}
    assert back == {0x6F373A3F, 0x6F373A86, 0x6F3C48D9, 0x6F3C3CE1, 0x6F3C3C79, 0x6F3C3DB2, 0x6F3C3D4A, 0x6F3C3ADA, 0x6F3C3B58}


def test_only_named_places_change(built):
    cam, stock = built[:2]
    named = [(0x6F1BB2D4, 4), (0x6F342800, 0x400), (0x6F359600, 0x2000), (0x6F38B2B6, 4), (0x6F38B2D1, 1), (0x6F38DBEE, 4), (0x6F38DC1C, 4),
             (0x6F373A3A, 5), (0x6F373A81, 5), (0x6F3C490A, 6), (0x6F3C3CDC, 5), (0x6F3C3C74, 5), (0x6F3C3DAD, 5), (0x6F3C3D45, 5),
             (0x6F3C3AF3, 7), (0x6F3C3B71, 7), (0x6F40BEAB, 1), (0x6F412394, 5), (0x6F4125B0, 5), (0x6F412604, 5), (0x6F416C74, 8),
             (0x6F49C11C, 520), (0x6F49C340, 0x1A0), (0x6F4A5FD4, 20), (0x6F4CEBA4, 1), (0x6F4D5790, 10), (0x6F4F0000, 0x8000)]
    bad = [hex(B + i) for i, (x, y) in enumerate(zip(cam.c0, stock.c0)) if x != y and not any(lo <= B + i < lo + n for lo, n in named)]
    assert bad == []
    for lo, n in ((0x6F342800, 0x400), (0x6F359600, 0x2000), (0x6F4F0000, 0x8000)):
        assert set(stock.at(lo, n)) == {0xFF}


def test_source_edit_is_strict():
    src = (rw.ROOT / "research_notes/E-P1 overlay toggles/src/rows.S").read_text()
    out = rw.stub_source(src)
    assert "BUCKETS = 0x604564B8" in out and out.count(".long\trec_") == 5
    with pytest.raises(AssertionError):
        rw.stub_source(out)


def test_main(tmp_path, capsys, built):
    assert rw.main([]) == 2
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"ops": built[4]}))
    assert rw.main([str(tmp_path / "o"), str(base)]) == 0
    assert built[3] in capsys.readouterr().out
    assert json.loads((tmp_path / "o/e-p2-rows.json").read_text())["ops"] == built[2]


# function: E-P1 (emulator/ep1/rows.mjs), E-P2, whole-instruction run that is unique on the E-P2 (0: placed by its neighbour), callers' form
REPLAY = {"link": (0x6F39BB98, 0x6F3C48BC, 63, (0xB0, 12)), "find": (0x6F39C268, 0x6F3C4F8C, 63, (0, 0)), "kind": (0x6F39C041, 0x6F3C4D65, 64, (0, 4)),
          "shown": (0x6F394668, 0x6F3BCFF0, 64, (0xF0, 20)), "select": (0x6F3946E0, 0x6F3BD068, 0, (0xE0, 16)),
          "next": (0x6F39BC2A, 0x6F3C494E, 60, (0xA0, 24)), "previous": (0x6F39BBEF, 0x6F3C4913, 61, (0xA0, 24)),
          "open": (0x6F394A6C, 0x6F3BD43A, 63, (0, 4)), "cursor": (0x6F394D5C, 0x6F3BD72A, 0, (0xC0, 16)),
          "down": (0x6F394A7E, 0x6F3BD44C, 63, (0xF0, 92)), "up": (0x6F394B53, 0x6F3BD521, 63, (0xF0, 92)), "ok": (0x6F394A5A, 0x6F3BD428, 61, (0x80, 8)),
          "allowed": (0x6F396D4D, 0x6F3BF88B, 32, (0xE0, 16)), "allowed2": (0x6F396DB2, 0x6F3BF8F0, 28, (0x80, 8)),
          "redraw": (0x6F3A01BF, 0x6F3C8EA5, 63, (0, 4))}


@pytest.mark.parametrize("name", REPLAY)
def test_replay_functions(name):
    """The functions the emulator's row check runs (#176) have the E-P1's code and call form."""
    p1, p2 = lvmap.load(1), lvmap.load(2)
    a1, a2, n, form = REPLAY[name]
    if n:
        assert lvmap.find2(p1, p2, a1, n) == [a2]
    for body, a in ((p1, a1), (p2, a2)):
        forms = {(body.u8(s + (3 if k == "call16" else 5)), body.u8(s + (4 if k == "call16" else 6))) for s, k in lvmap.callers(body, a)}
        assert forms == {form}, (body.name, forms)
    lvmap.twin(p1, p2, a1, a2, lvmap.whole(p1, a1, 14))
