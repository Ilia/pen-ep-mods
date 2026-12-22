"""E-P1 #50: saved on / off menu rows for the live-view overlays, and the build that carries them.

    python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <ABSOLUTE scratch dir> [--write]

Compiles the compositor (sdk/specs/overlays.toml), then adds over it: the #89 menu contract with its three features (PEAKING LVL to Custom F,
SLOW LIMIT to Custom E as MIN SHUTTER), one row per entry of ROWS, and the three stubs of src/rows.S. Checks the result with tools/make.py and by
reading it back. Writes <scratch>/e-p1-v27-overlays.json; --write also writes the pinned builds/e-p1-v27-overlays.json.
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())      # the repo root (also from mutmut's copy)
for d in ("research_notes/E-P1 menu contract", "tools", "sdk"):
    sys.path.insert(0, str(ROOT / d))
import build as sdk_build, build_menu, elf_ops, make, menu
from menu import B, P16, P32
from oe import unpack

NAME = "e-p1-v27-overlays"
DESCRIPTION = ("E-P1 2.7, #17 #41 #49 #50 on e-p1-v27-fnar (2.6 + 2:1, #163 crop-aware peaking, #66 Fn aspect): the film name and the focus meter, each with "
               "its own saved OFF / ON row (FOCUS METER in Custom Menu A, FILM NAME in Custom Menu F; both start OFF), over the #89 menu contract with its "
               "features (PEAKING LVL in Custom F, MIN SHUTTER in Custom E). BODY 2.6. research_notes/E-P1 overlay toggles/.")
# item id = info id (src/rows.S keeps 7040-7047 in the saved array); `ids`: row, help, pop-up, value OFF, value ON (menu.py ALLOC, owner "rows");
# `text`: an English text index whose stock record is only a WB fine-tune label of element 3142-3150, see test_the_label_texts_are_free
ROWS = [dict(item=7041, tab="A", label="FOCUS METER", text=549, ids=range(4781, 4786), sym="REC_METER"),
        dict(item=7042, tab="F", label="FILM NAME", text=550, ids=range(4786, 4791), sym="REC_FILM")]
MODEL = 267                                         # BULB FOCUSING: a stock OFF / ON row with a two-line pop-up
MODEL_IDS = (608, 610, 609, 611, 612)               # its row, help, pop-up, value OFF, value ON
MODEL_LABEL = 524
STATE_END = 0x6F3300A8                              # v25's lists follow the state table


def words(rec: bytes, **at) -> bytes:
    """A 24 B element record with some of its 12 u16 fields replaced (keyword f<index>)."""
    v = list(struct.unpack("<12H", rec))
    for k, x in at.items():
        v[int(k[1:])] = x
    return P16(*v)


def swap(recs: list[bytes], old: int, new: int) -> list[bytes]:
    """Every u16 field equal to `old` (fields 1-9; 10-11 are a pointer) becomes `new`."""
    return [words(r, **{f"f{i}": new for i, x in enumerate(struct.unpack("<12H", r)[1:10], 1) if x == old}) for r in recs]


def add_elements(img: menu.Image, row: dict) -> None:
    """The row's five elements: MODEL's, with this item, label and ids."""
    ren = dict(zip(MODEL_IDS, row["ids"])) | {MODEL: row["item"], MODEL_LABEL: row["text"] + 56}
    for src, dst in zip(MODEL_IDS, row["ids"]):
        recs = menu.read_element(img, src)[:-1]
        for old, new in ren.items():
            recs = swap(recs, old, new)
        menu.put_element(img, "rows", dst, recs, f"element {dst}: element {src} for item {row['item']} ({row['label']})")


def op52_entry(img: menu.Image, row: dict) -> bytes:
    """The value -> element list (0 OFF, 1 ON) and the op-52 table entry that points to it."""
    a = img.alloc(24, 4)
    img.wr(a, b"".join(struct.pack("<HHIHH", 1, 0, v, e, 0) for v, e in enumerate(row["ids"][3:])), f"op-52 value list of item {row['item']}")
    return P32(row["item"], a, 2, key_function(img))


def key_function(img: menu.Image) -> int:
    """The key function of MODEL's op-52 entry (the raw value of the item)."""
    t, n = img.u32(menu.OP52_REF), img.rd(menu.OP52_COUNT, 1)[0]
    return next(img.u32(t + 16 * i + 12) for i in range(n) if img.u32(t + 16 * i) & 0xFFFF == MODEL)


def value_record(img: menu.Image, row: dict) -> int:
    """MODEL's 20 B value record with this item and its own list {0, 1}; found through the hash table (src/rows.S rows_link)."""
    lst, rec = img.alloc(2), img.alloc(20, 4)
    img.wr(lst, bytes([0, 1]), f"value list of item {row['item']}")
    img.wr(rec, P16(row["item"], 128) + P32(lst, 0) + P16(2, 1) + bytes([0, 1, 0, 0]), f"value record of item {row['item']}")
    return rec


def move_table(img: menu.Image, cell: int, old: bytes, extra: bytes, end: bytes, what: str) -> None:
    """A table that cannot grow in place: a copy with `extra` before `end` in the arena, and its pointer cell."""
    a = img.alloc(len(old + extra + end), 4)
    img.wr(a, old + extra + end, f"{what}: copy + {len(extra) // 4} new")
    img.wr(cell, P32(a), f"{what} -> copy", site=what)


def grow_screen(img: menu.Image, rows: list[dict]) -> None:
    """Screen 5: two states per row (the row and its pop-up) at the end of the tables, not linked yet (map value 0: in no tab)."""
    s = menu.Screen(img)
    n, new = s.n, 2 * len(rows)
    at = s.tbl + 52 * n
    model_row, model_list = s.p3[MODEL], s.p4[MODEL]
    body = b""
    for k in range(len(rows)):
        r, l = n + 2 * k, n + 2 * k + 1
        w, v = ([s.w(m, i) for i in range(13)] for m in (model_row, model_list))
        w[6] = w[8] = l
        v[0] = v[2] = 0x200000 | l
        v[4] = v[8] = v[10] = r
        body += P32(*w) + P32(*v)
    if at + len(body) > STATE_END or not img.free(at, len(body)):
        raise menu.AllocError("the state table cannot grow in place")
    img.wr(at, body, f"screen 5: {new} new states", site="screen 5 state table")
    move_table(img, menu.STATE_MAP_CELL, img.rd(s.smap, 4 * n), P32(*[0] * new), b"", "screen 5 state map")
    for cell, off, what in ((menu.DESC + 12, 0, "row-state list"), (menu.DESC + 16, 1, "pop-up-state list")):
        a = e = img.u32(cell)
        while img.u32(e) != 2000:
            e += 4
        extra = b"".join(P32(n + 2 * k + off << 16 | row["item"]) for k, row in enumerate(rows))
        move_table(img, cell, img.rd(a, e - a), extra, P32(2000), f"screen 5 {what}")
    img.wr(menu.DESC, P32(n + new), f"screen 5: {n} -> {n + new} states", site="screen 5 state count")


def link_row(img: menu.Image, row: dict) -> None:
    """The row becomes the last one of its tab: neighbours, tab word, row numbers, group lists."""
    s, tab = menu.Screen(img), menu.TAB[row["tab"]]
    r, l = s.p3[row["item"]], s.p4[row["item"]]
    last = s.tab_rows(tab)[-1]
    after, num = s.w(last, 2), (s.m(last) >> 8 & 0xFF) + 1
    note = f"row {r} ({row['label']}) joins tab {row['tab']}"
    s.setw(last, 2, r, note)
    s.setw(r, 0, last, note)
    s.setw(r, 2, after, note)
    s.setw(after, 0, r, note)
    s.setw(r, 4, tab, note)
    s.setm(r, tab + 1 << 16 | num << 8, note)
    s.setm(l, tab + 1 << 16 | num << 8 | 1, note)
    items, flags = menu.read_group(img, menu.GROUPS[row["tab"]])
    menu.set_group(img, menu.GROUPS[row["tab"]], items + [row["item"]], flags + [1])


def set_label(img: menu.Image, row: dict) -> None:
    """The English text entry points to a new record in the seg A tail, by its uncached name (as the camera-passed e-p1-v27-probe1 did)."""
    rec = menu.text_record(row["label"])
    a = img.alloc(len(rec))
    img.wr(a, rec, f"label {row['label']!r}")
    img.wr(menu.TEXT_TABLE + 16 * row["text"], P32(a + 0x40000000), f"English text {row['text']} -> {row['label']!r}", blk=1)


def add_rows(img: menu.Image, rows: list[dict]) -> dict:
    """The #89 contract with its features, then `rows`. Returns {symbol: value record address}."""
    menu.relocate_elements(img)
    menu.raise_seg_a_end(img)
    for row in rows:
        add_elements(img, row)
    menu.relocate_tables(img, [op52_entry(img, r) for r in rows], [(r["item"], r["ids"][0]) for r in rows])
    for f in build_menu.features():
        build_menu.apply_feature(img, f)
    grow_screen(img, rows)
    for row in rows:
        link_row(img, row)
        set_label(img, row)
    return {r["sym"]: value_record(img, r) for r in rows}


def stubs(recs: dict, out: Path, stock0: bytes) -> list[dict]:
    """src/rows.S assembled for the value records `recs`, as ops over stock."""
    tb = ROOT / "build/toolchain/bin/mn10300-elf-"
    subprocess.run([f"{tb}as", HERE / "src/rows.S", "-o", out / "rows.o"], check=True)
    syms = [x for k, v in recs.items() for x in ("--defsym", f"{k}={v:#x}")]
    subprocess.run([f"{tb}ld", *syms, "-T", HERE / "src/rows.ld", "-o", out / "rows.elf", out / "rows.o"], check=True)
    ops = elf_ops.to_ops((out / "rows.elf").read_bytes(), stock0)
    for o in ops:
        o["note"] = "#50 rows: " + o["note"]
        assert o["expect"] == "ff" * (len(o["new"]) // 2) or o["note"].startswith("#50 rows: .h"), o["note"]
    assert len(ops) == 5
    return ops


def main(out: Path, write: bool) -> tuple[menu.Image, dict]:
    out.mkdir(parents=True, exist_ok=True)
    sdk_build.build(ROOT / "sdk/specs/overlays.toml", out)
    base = json.loads((out / "e-p1-v27-ovbase.json").read_text())
    stock = (ROOT / "firmware" / base["stock"]).read_bytes()
    img = build_menu.image(base["ops"], stock)
    recs = add_rows(img, ROWS)
    ops = menu.merge_ops(base["ops"], img) + stubs(recs, out, img.stock[0])
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    pb = unpack(patched)[0]
    want = bytearray(img.c[0])
    for o in ops[-5:]:
        at, new = int(o["offset"], 16), bytes.fromhex(o["new"])
        want[at:at + len(new)] = new
    assert bytes(pb[0].code) == bytes(want) and bytes(pb[1].code) == bytes(img.c[1]), "the ops do not reproduce the edited image"
    digest = hashlib.sha256(patched).hexdigest()
    spec = {"name": NAME, "description": DESCRIPTION, "stock": base["stock"], "stock_sha256": base["stock_sha256"], "sha256": digest, "ops": ops}
    text = json.dumps(spec, indent=1) + "\n"
    (out / f"{NAME}.json").write_text(text)
    if write:
        (ROOT / f"builds/{NAME}.json").write_text(text)
    print(f"{NAME}: {len(ops)} ops, arena used to 0x{img.arena:08X}, sha256 {digest}")
    return img, spec


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(Path(a[0]), "--write" in sys.argv)
