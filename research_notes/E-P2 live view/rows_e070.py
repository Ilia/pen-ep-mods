"""E-P2 (E070 fw 1.3) menu rows of the 2.7 live-view stack (#129 #130 #136): the ops, over any E070 base spec.

    python3 -I "research_notes/E-P2 live view/rows_e070.py" <ABSOLUTE scratch dir> [base.json]

Custom A gets PEAKING, PEAKING LVL, ZEBRA and FOCUS METER, Custom D FILM NAME and BATTERY %, Custom E the stock SLOW LIMIT row (from F) as
MIN SHUTTER: the places of E-P1 2.7. Reuses the E-P1 menu contract (menu.py) and row builder (build_rows.py) with the E-P2 constants below;
the stubs are the E-P1 rows.S with three E-P2 changes. Differences from the E-P1 build: every row has elements of its own (ids from
4846 up), so no dormant element, value record or DIAL text is taken over; settings 401 and 30 have no stock value record and get one in the stubs.
Without a base the ops go over stock (a dry run). Writes only <scratch>/e-p2-rows.json, after tools/make.py apply + verify; never builds/.
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())
for d in ("research_notes/E-P1 menu contract", "research_notes/E-P1 overlay toggles", "tools", "sdk"):
    sys.path.insert(0, str(ROOT / d))
import build_rows as br, elf_ops, make, menu         # noqa: E402
from menu import P16, P32                            # noqa: E402
from oe import unpack                                # noqa: E402

B = 0x6F181420
STOCK = "OLY_E_070_1302_0000_0000.BIN"
STOCK_SHA = "c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7"
GROUPS = {"A": 0x6F49C340, "D": 0x6F49C3D0, "E": 0x6F49C408, "F": 0x6F49C42C}
TAB = {"A": 0, "D": 3, "E": 4, "F": 5}
MENU = dict(                                         # menu.py's body constants (#127 0.3)
    B=B, CLAIM=(0x6F4F0000, 0x6F4F8000), TABLE_NEW=0x6F4F0000, OP52_NEW=0x6F4F5000, ITEMS_NEW=0x6F4F5A00, ARENA=(0x6F4F5E00, 0x6F4F8000),
    ELEM_CELL=0x6F416C74, ELEM_COUNT=0x6F416C78, EMPTY=0x6F4878D4, OLD_END=0x6F4EF77C, NEW_END=0x6F4F8000, END_IMM=0x6F1BB2D4,
    OP52_REF=0x6F38B2B6, OP52_COUNT=0x6F38B2D1, ITEMS_REFS=(0x6F38DBEE, 0x6F38DC1C), DESC=0x6F4A5FD4, STATE_MAP_CELL=0x6F49C4DC,
    GROUPS=GROUPS, TAB=TAB, TEXT_TABLE=0x2CAC3C, TEXT_BASE=0xAFBF4660,
    ALLOC=[(4846, 4846, "#89", "stage 0 canary"), (4847, 4877, "#28", "Fn picker"), (4878, 4917, "#27", "Picture Mode rows"),
           (4918, 4955, "rows", "PEAKING ... BATTERY %")], ID_LIMIT=4956)
MODEL, MODEL_IDS, MODEL_LABEL = 269, (610, 612, 611, 613, 614), 540      # BULB FOCUSING: row, help, pop-up, OFF, ON; its label's GUI id
POPUP4 = 605                                         # the stock pop-up whose layout the E-P1 rows of 3 and 4 values use (E-P1 element 603)
TEXT_GUI = 58                                        # GUI id = English text index + 58 (E-P1 56)
OFF, ON, R, YE, NORMAL, LOW, HIGH, W = 161, 159, 741, 739, 219, 383, 382, 628     # value texts; W is a label of our own (text 570)
RAW = 593                                            # stock English text 535 "RAW" (+ 58), one part (496 has a second one): BATTERY % RAW (sdk/features/batt/diag.c)
STATES = (0x6F359600, 0x6F35B600)                    # the state table and the two small lists: no byte-level reference (map_lv.py)
MARKS = 0x6F35B5C0                                   # value lists and grey-condition list, at the end of that run
VALUES4, VALUES_LVL, GREY = MARKS, MARKS + 4, MARKS + 8                  # 0 1 2 3 | 1 0 2 | 3 4 11 13 14
# text: the print sizes B1-B7 (PictBridge), as the E-P1 build's B1-B3. `values`: (raw, GUI id of its text) in pop-up order
ROWS = [
    dict(item=266, tab="A", label="PEAKING", text=564, values=[(0, OFF), (1, R), (2, YE), (3, W)]),
    dict(item=401, tab="A", label="PEAKING LVL", text=565, values=[(1, LOW), (0, NORMAL), (2, HIGH)]),
    dict(item=30, tab="A", label="ZEBRA", text=566, values=[(0, OFF), (1, LOW), (2, NORMAL), (3, HIGH)]),
    dict(item=7041, tab="A", label="FOCUS METER", text=567, values=[(0, OFF), (1, ON)]),
    dict(item=7042, tab="D", label="FILM NAME", text=568, values=[(0, OFF), (1, ON)]),
    dict(item=7040, tab="D", label="BATTERY %", text=569, values=[(0, OFF), (1, ON), (2, RAW)])]
W_TEXT = 570
MIN_SHUTTER = dict(item=275, src="F", dst="E", text=491, label="MIN SHUTTER")
PEAK_RECORD = 0x6F4D578C                             # value record of 266, stock [0, 1]
GREY_RECORDS = {30: (0x6F412600, 0), 266: (0x6F412390, 1), 401: (0x6F4125AC, 1)}      # record, first entry of GREY it uses
VARIANT = (0x6F40BEAA, "c930", "c92b")               # Custom Menu in ART: variant 2 (screen 7) -> 0 (screen 5)
DEFAULT_LVL = 0x6F4CE560 + 4 * 401


def configure() -> None:
    """menu.py and build_rows.py, imported here, work on the E-P2 from now on (this process only)."""
    for k, v in MENU.items():
        assert hasattr(menu, k), k
        setattr(menu, k, v)
    br.GROUPS, br.TAB, br.MODEL, br.STATE_END = GROUPS, TAB, MODEL, MARKS


def give_ids(rows: list[dict]) -> list[dict]:
    """Element ids in order: row, help, pop-up, then one per value."""
    out, e = [], 4918
    for r in rows:
        n = 3 + len(r["values"])
        out.append(dict(r, ids=range(e, e + n)))
        e += n
    return out


def popup(img: menu.Image, row: dict) -> list[bytes]:
    """The pop-up: the model's for two values, else the layout of POPUP4 with one line per value (as the E-P1 rows)."""
    title, vals = row["text"] + TEXT_GUI, row["values"]
    if len(vals) == 2:
        return br.swap(menu.read_element(img, MODEL_IDS[2])[:-1], MODEL_LABEL, title)
    t = menu.read_element(img, POPUP4)
    f = lambda k: struct.unpack("<12H", t[k])
    assert (f(1)[0], f(1)[2:4], f(2)[:4], f(5)[:6], f(8)[:4]) == (3, (216, 17), (21, 64, 150, 38), (8, 43, 150, 38, 0, 2), (8, 45, 216, 54))
    y = [32 * k for k in range(len(vals))]
    return ([t[0], br.words(t[1], f1=title)] + [br.words(t[2], f3=38 + d) for d in y]
            + [br.words(t[5], f3=38 + d, f4=k) for k, d in enumerate(y)]
            + [br.words(t[8], f3=54 + d, f4=g, f6=k) for (k, d), (_, g) in zip(enumerate(y), vals)])


def add_elements(img: menu.Image, row: dict) -> None:
    ids, item, label = row["ids"], row["item"], row["text"] + TEXT_GUI
    src = [menu.read_element(img, e)[:-1] for e in MODEL_IDS]
    ren = [(MODEL_IDS[1], ids[1]), (MODEL_IDS[2], ids[2]), (MODEL, item), (MODEL_LABEL, label)]
    new = []
    for recs in src[:2]:
        for old, to in ren:
            recs = br.swap(recs, old, to)
        new.append(recs)
    new.append(popup(img, row))
    new += [[br.words(r, f4=g, f6=item) for r in src[3]] for _, g in row["values"]]
    for eid, recs, what in zip(ids, new, ["row", "help", "pop-up"] + ["value"] * len(row["values"]), strict=True):
        menu.put_element(img, "rows", eid, recs, f"element {eid}: {what} of item {item} ({row['label']})")


def tables(img: menu.Image, rows: list[dict]) -> None:
    """The op-52 and item tables in the arena: stock's entry of a row with a setting of its own changes, the others are new."""
    t, n = img.u32(menu.OP52_REF), img.rd(menu.OP52_COUNT, 1)[0]
    have = {img.u32(t + 16 * i) & 0xFFFF: i for i in range(n)}
    key = img.u32(t + 16 * have[MODEL] + 12)
    entry = {}
    for r in rows:
        a = img.alloc(12 * len(r["values"]), 4)
        img.wr(a, b"".join(struct.pack("<HHIHH", 1, 0, v, e, 0) for (v, _), e in zip(r["values"], r["ids"][3:], strict=True)),
               f"op-52 value list of item {r['item']}")
        entry[r["item"]] = P32(r["item"], a, len(r["values"]), key)
    items = {i for i, _ in menu.pairs(img)}
    menu.relocate_tables(img, [e for i, e in entry.items() if i not in have], [(r["item"], r["ids"][0]) for r in rows if r["item"] not in items])
    for r in rows:
        if r["item"] in have:
            assert img.u32(t + 16 * have[r["item"]] + 12) == key, "another key function"
            img.wr(menu.OP52_NEW + 16 * have[r["item"]], entry[r["item"]], f"op-52 entry of item {r['item']}: our values")
        if r["item"] in items:
            menu.set_pair(img, r["item"], r["ids"][0])


def move_states(img: menu.Image) -> None:
    """Screen 5's state table to STATES, where it can grow."""
    s = menu.Screen(img)
    assert img.free(STATES[0], STATES[1] - STATES[0]), "the state run is not free"
    img.wr(STATES[0], img.rd(s.tbl, 52 * s.n), "screen 5 state table: copy", site="screen 5 state table", src=s.tbl - B)
    img.wr(menu.DESC + 8, P32(STATES[0]), "screen 5 state table -> copy", site="screen 5 state table pointer")


def art_and_defaults(img: menu.Image) -> None:
    """The rows in ART: same screen, not grey (E-P1 ops 401-405); PEAKING's four values; PEAKING LVL starts at NORMAL."""
    img.wr(VALUES4, bytes([0, 1, 2, 3, 1, 0, 2, 0xFF, 3, 4, 11, 13, 14]), "value lists 0 1 2 3 and 1 0 2; grey conditions 3 4 11 13 14", site="small lists")
    for item, (rec, k) in GREY_RECORDS.items():
        p, n = img.u32(rec + 4), img.rd(rec + 8, 1)[0]
        old = list(img.rd(p, n))
        assert img.u32(rec) == item and [c for c in old if c != 10] == [3, 4, 11, 13, 14][k:] and 10 in old, f"grey record of {item}: {old}"
        img.wr(rec + 4, P32(GREY + k) + bytes([n - 1]), f"grey record of item {item}: without condition 10 (ART)", site="grey record")
    at, old, new = VARIANT
    assert img.rd(at, 2).hex() == old
    img.wr(at, bytes.fromhex(new), "Custom Menu in ART: variant 0 (screen 5)", site="Custom Menu variant")
    assert img.rd(PEAK_RECORD, 4) == P16(266, 128) and img.u16(PEAK_RECORD + 12) == 2
    img.wr(PEAK_RECORD + 4, P32(VALUES4), "value record of 266: list 0 1 2 3", site="value record")
    img.wr(PEAK_RECORD + 12, P16(4), "value record of 266: 4 values", site="value record")
    assert img.u32(DEFAULT_LVL) == 1
    img.wr(DEFAULT_LVL, P32(0), "default of 401: 1 -> 0 (NORMAL)", site="default")


def move_slow_limit(img: menu.Image) -> None:
    m = MIN_SHUTTER
    menu.move_item(img, m["item"], m["src"], m["dst"])
    menu.rename_text(img, m["text"], m["label"])


def edit(img: menu.Image) -> list[dict]:
    """Every data edit of the rows; returns the rows with their element ids."""
    rows = give_ids(ROWS)
    menu.relocate_elements(img)
    menu.raise_seg_a_end(img)
    for r in rows:
        add_elements(img, r)
    tables(img, rows)
    move_states(img)
    move_slow_limit(img)
    br.grow_screen(img, rows)
    for r in rows:
        br.link_row(img, r)
        br.set_label(img, r)
    br.set_label(img, dict(text=W_TEXT, label="W"))
    art_and_defaults(img)
    return rows


# rows.S's getter returns 1 only for a stored 1 (an entry never written is OFF); on the E-P2 BATTERY % (7040) also returns a stored 2 = RAW
GET_ONE = "\tcmp\t1,d0\n\tbeq\t2f\n\tclr\td0\n2:\tret\t[d2,d3],12\n"
GET_RAW = ("\tcmp\t1,d0\n\tbeq\t2f\n\tcmp\t2,d0\t\t\t# E-P2: BATTERY % RAW (#136), for id 7040 only\n\tbne\t3f\n\tcmp\tID0,d3\n\tbeq\t2f\n"
           "3:\tclr\td0\n2:\tret\t[d2,d3],12\n")
BATT_REC = "rec_batt:\n\t.hword\t7040, 128\n\t.long\tvalues, 0\n\t.hword\t2, 1\n"


def stub_source(text: str) -> str:
    """rows.S for the E-P2: its own bucket array and record count, the value records of 401 and 30, and BATTERY % with three values."""
    rec = lambda n, item, lst, c: f"{n}:\n\t.hword\t{item}, 128\n\t.long\t{lst:#x}, 0\n\t.hword\t{c}, 1\n\t.byte\t0, 1, 0, 0\n"
    for old, new in (("BUCKETS = 0x60242AB4", "BUCKETS = 0x604564B8"), ("cmp\t275,d1", "cmp\t289,d1"),
                     ("values:\t.byte\t0, 1", rec("rec_lvl", 401, VALUES_LVL, 3) + rec("rec_zebra", 30, VALUES4, 4) + "values:\t.byte\t0, 1"),
                     ("\t.long\trec_batt, 0\n", "\t.long\trec_batt, 0\n\t.long\trec_lvl, 0\n\t.long\trec_zebra, 0\n"),
                     (GET_ONE, GET_RAW), (BATT_REC, BATT_REC.replace("values, 0", f"{VALUES4:#x}, 0").replace("2, 1", "3, 1"))):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def stubs(out: Path, stock0: bytes) -> list[dict]:
    (out / "rows_e070.S").write_text(stub_source((ROOT / "research_notes/E-P1 overlay toggles/src/rows.S").read_text()))
    tb = ROOT / "build/toolchain/bin/mn10300-elf-"
    subprocess.run([f"{tb}as", out / "rows_e070.S", "-o", out / "rows_e070.o"], check=True)
    subprocess.run([f"{tb}ld", "-T", HERE / "src/rows_e070.ld", "-o", out / "rows_e070.elf", out / "rows_e070.o"], check=True)
    ops = elf_ops.to_ops((out / "rows_e070.elf").read_bytes(), stock0, B)
    for o in ops:
        o["note"] = "#136 rows: " + o["note"]
    assert len(ops) == 11
    return ops


def build(out: Path, base_ops: list[dict]) -> tuple[menu.Image, list[dict], str]:
    """(edited image, ops, sha256 of the firmware) over `base_ops` on the E070 stock file."""
    configure()
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    assert hashlib.sha256(stock).hexdigest() == STOCK_SHA
    sb = unpack(stock)[0]
    pb = unpack(make.apply(stock, base_ops)[0])[0]
    img = menu.Image(pb[0].code, pb[1].code, sb[0].code, sb[1].code)
    edit(img)
    hooks = stubs(out, sb[0].code)
    ops = [dict(o, note=o["note"].replace("#89: ", "#136 rows: ")) for o in menu.merge_ops(base_ops, img)] + hooks
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    want = bytearray(img.c[0])
    for o in hooks:
        new = bytes.fromhex(o["new"])
        want[int(o["offset"], 16):int(o["offset"], 16) + len(new)] = new
    got = unpack(patched)[0]
    assert bytes(got[0].code) == bytes(want) and bytes(got[1].code) == bytes(img.c[1]), "the ops do not reproduce the edited image"
    return img, ops, hashlib.sha256(patched).hexdigest()


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    base = json.loads(Path(argv[1]).read_text())["ops"] if len(argv) > 1 else []
    img, ops, sha = build(out, base)
    (out / "e-p2-rows.json").write_text(json.dumps({"name": "e-p2-rows", "description": "E-P2 2.7 menu rows (#136), dry run, not a build",
                                                    "stock": STOCK, "stock_sha256": STOCK_SHA, "ops": ops}, indent=1) + "\n")
    print(f"{len(ops)} ops ({len(base)} base), arena used to {img.arena:#x} of {menu.ARENA[1]:#x}, image sha256 {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
