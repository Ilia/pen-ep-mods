"""E-P1 #50: saved on / off menu rows for the live-view overlays, and the build that carries them.

    python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <ABSOLUTE scratch dir> [--write]

Compiles the compositor (sdk/specs/overlays.toml), then adds over it: the #89 menu contract with SLOW LIMIT moved to Custom E as MIN SHUTTER
(PEAKING LVL stays under PEAKING in Custom A), one row per entry of ROWS, the three stubs of src/rows.S, and last the three #113 ops
(research_notes/E-P1 art vignette/artvig.py: a look's vignette in ART 2 and ART 5). #164 (overlays17): the film-name EXIF stub with its
English-pack guard (research_notes/E-P1 film name EXIF/desc_en.s), the SDK's film name with the same guard (sdk/features/film/film.c), and
the texts the build rewrites in the English pack shown in English in the 33 other packs too (english_labels). Checks the result with
tools/make.py and by reading it back. Writes <scratch>/<NAME>.json; --write also writes the pinned builds/<NAME>.json.
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())      # the repo root (also from mutmut's copy)
for d in ("research_notes/E-P1 menu contract", "research_notes/E-P1 art vignette", "research_notes/E-P1 film name EXIF", "tools", "sdk"):
    sys.path.insert(0, str(ROOT / d))
import artvig, build as sdk_build, build_menu, elf_ops, fix as film_exif, make, menu
from menu import B, P16, P32
from oe import unpack

NAME = "e-p1-v27-overlays17"
DESCRIPTION = ("E-P1 2.7 beta candidate, #164 on e-p1-v27-overlays16: the film name in EXIF and on screen only while the camera's language is English "
               "(the loaded pack's header word 0xAFE5F110 == 0xAFE8F234, the English table; 2.6's EXIF stub and #17 read that table at a fixed address, "
               "and in another language it holds pack data: the emulator faulted in Japanese and Chinese). In any other language EXIF keeps "
               "OLYMPUS DIGITAL CAMERA and the top row shows no name. The 14 texts the build rewrites in the English pack (row labels FOCUS METER, FILM NAME, "
               "BATTERY %, PEAKING, PEAKING LVL, ZEBRA, MIN SHUTTER, the peaking colour W, the aspects 2:1 21:9 XPN 5:4, the Fn PICTURE MODE help) show in "
               "English in the 33 other language packs too (their table entries point to copies in block 0), in place of unrelated stock texts. "
               "Otherwise overlays16 (2.7 alpha, camera-passed 2026-12-24): #17 #41 #42 #49 #50 #51 #57 #66 #89 #113 #163 on 2.6; no lens ring (#117); "
               "BODY 2.6. research_notes/E-P1 film name EXIF/, research_notes/E-P1 language audit/, research_notes/E-P1 overlay toggles/.")
# item id = info id (src/rows.S keeps 7040-7047 in the saved array); `ids`: row, help, pop-up, value OFF, value ON (menu.py ALLOC, owner "rows");
# `text`: an English text index whose stock record is only a WB fine-tune label of element 3142-3150, see test_the_label_texts_are_free
ROWS = [dict(item=7041, tab="A", label="FOCUS METER", text=549, ids=range(4781, 4786)),
        dict(item=7042, tab="D", label="FILM NAME", text=550, ids=range(4786, 4791)),
        dict(item=7040, tab="D", label="BATTERY %", text=551, ids=range(4791, 4796))]
# the tabs a row may join: menu.py's three, and Custom D (DISP / sound / PC: HDMI ... LEVEL GAUGE), group record {2110, items, n, flags}
GROUPS = menu.GROUPS | {"D": 0x6F46E928}
TAB = menu.TAB | {"D": 3}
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
    s, tab = menu.Screen(img), TAB[row["tab"]]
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
    items, flags = menu.read_group(img, GROUPS[row["tab"]])
    menu.set_group(img, GROUPS[row["tab"]], items + [row["item"]], flags + [1])


def set_label(img: menu.Image, row: dict) -> None:
    """The English text entry points to a new record in the seg A tail, by its uncached name (as the camera-passed e-p1-v27-probe1 did)."""
    rec = menu.text_record(row["label"])
    a = img.alloc(len(rec))
    img.wr(a, rec, f"label {row['label']!r}")
    img.wr(menu.TEXT_TABLE + 16 * row["text"], P32(a + 0x40000000), f"English text {row['text']} -> {row['label']!r}", blk=1)


def add_rows(img: menu.Image, rows: list[dict]) -> None:
    """The #89 contract with its features, then `rows`. Their value records are in src/rows.S (loaded at start-up)."""
    menu.relocate_elements(img)
    menu.raise_seg_a_end(img)
    for row in rows:
        add_elements(img, row)
    menu.relocate_tables(img, [op52_entry(img, r) for r in rows], [(r["item"], r["ids"][0]) for r in rows])
    for f in build_menu.features():
        if f["name"] != "peaking_lvl_to_f":             # owner, 2026-12-23: PEAKING LVL stays in Custom A, right under PEAKING
            build_menu.apply_feature(img, f)
    grow_screen(img, rows)
    for row in rows:
        link_row(img, row)
        set_label(img, row)


def assemble(src: Path, name: str, out: Path, *flags: str) -> bytes:
    """<src>/<name>.S assembled (with `flags`) and linked with <src>/<name>.ld; the ELF. A failing tool raises, whatever old files `out` holds."""
    tb = ROOT / "build/toolchain/bin/mn10300-elf-"
    subprocess.run([f"{tb}as", *flags, src / f"{name}.S", "-o", out / f"{name}.o"], check=True)
    subprocess.run([f"{tb}ld", "-T", src / f"{name}.ld", "-o", out / f"{name}.elf", out / f"{name}.o"], check=True)
    return (out / f"{name}.elf").read_bytes()


def stubs(out: Path, stock0: bytes) -> list[dict]:
    """src/rows.S assembled and linked, as ops over stock."""
    ops = elf_ops.to_ops(assemble(HERE / "src", "rows", out), stock0)
    for o in ops:
        o["note"] = "#50 rows: " + o["note"]
        assert o["expect"] == "ff" * (len(o["new"]) // 2) or o["note"].startswith("#50 rows: .h"), o["note"]
    assert len(ops) == 11
    return ops


def marks_body(out: Path, base_ops: list[dict], stock0: bytes) -> list[dict]:
    """`base_ops` with the peaking / zebra body that leaves the widgets' cells out (sa.S with HOLES) in place of #163's."""
    new, = elf_ops.to_ops(assemble(ROOT / "research_notes/E-P1 screen aids/src", "sa", out, "--defsym", "HOLES=1"), stock0)
    assert new["offset"] == "0x24ae0" and new["expect"] == "ff" * (len(new["new"]) // 2), "sa_body must be in its erased run"
    at, = [i for i, o in enumerate(base_ops) if (o["block"], o["offset"].lower()) == (0, "0x24ae0")]
    assert base_ops[at]["note"].startswith("#163: sa_body"), base_ops[at]["note"]
    return [*base_ops[:at], dict(new, note="#49 #163: sa_body without the cells of the overlay widgets and the crop edges (sa.S, HOLES=1)"), *base_ops[at + 1:]]


# #164: the English texts the build rewrites (research_notes/E-P1 language audit/: every edited English text; 58-63 stay each language's
# stock look names, 420 and 548 are only moved), and where the language packs lie: block 1 starts with their directory, row r at
# 16 * (r + 2) = {flash address, length}; each pack is pre-relocated for BANK, its header word (+16) is its own text table
LABEL_TEXTS = (350, 418, 419, 421, 422, 451, 477, 534, 535, 537, 547, 549, 550, 551)
BANK, ENGLISH_TABLE, FLASH1, UNCACHED = 0xAFE5F100, 0xAFE8F234, 0x40700020, 0x40000000


def language_packs(b1: bytes) -> list[dict]:
    """The directory at the start of block 1: {start (block-1 offset), length, table, code} per pack."""
    out = []
    for row in range(64):
        at = 16 * (row + 2)
        addr, length = struct.unpack_from("<II", b1, at)
        if not addr or addr < FLASH1 or addr - FLASH1 + length > len(b1):
            break
        start = addr - FLASH1
        out.append(dict(start=start, length=length, table=struct.unpack_from("<I", b1, start + 16)[0], code=bytes(b1[start + 4:start + 7]).decode()))
    return out


def english_labels(img: menu.Image) -> dict:
    """Every other pack's entry of each LABEL_TEXTS text points to the English record, kept in block 0 (a pack is loaded over the English
    one, so its records cannot be pointed at): the labels #89 already put there, a copy of the English record for the others. Returns
    {text: record address} as the packs now hold it."""
    packs = language_packs(img.c[1])
    english = [p for p in packs if p["table"] == ENGLISH_TABLE]
    assert [p["code"] for p in english] == ["ENU"] and len(packs) == 34, [p["code"] for p in packs]
    target = {}
    for t in LABEL_TEXTS:
        p = struct.unpack("<I", img.rd(menu.TEXT_TABLE + 16 * t, 4, 1))[0]
        if menu.ARENA[0] <= p - UNCACHED < menu.ARENA[1]:
            target[t] = p
            continue
        o = p - menu.TEXT_BASE
        n = struct.unpack_from("<H", img.c[1], o)[0]
        assert 1 <= n <= 64 and struct.unpack_from("<H", img.c[1], o + 2)[0] == 1, (t, n)
        rec = img.rd(o, 4 + 2 * n + 2, 1)
        a = img.alloc(len(rec))
        img.wr(a, rec, f"#164: English text {t} for the other languages: {rec[4:4 + 2 * n].decode('utf-16-le')!r}")
        target[t] = a + UNCACHED
    for pack in packs:
        if pack is english[0]:
            continue
        for t in LABEL_TEXTS:
            at = pack["start"] + pack["table"] + 16 * t - BANK
            was = struct.unpack_from("<I", img.c[1], at)[0]
            assert at + 4 <= pack["start"] + pack["length"] and BANK <= was < BANK + pack["length"], (pack["code"], t, hex(was))
            img.wr(at, P32(target[t]), f"#164: {pack['code']} text {t} -> the English record", blk=1)
    return target


def english_stub(out: Path, ops: list[dict], stock0: bytes) -> list[dict]:
    """`ops` with the film-name EXIF stub 0x6F33A000 (2.6's desc.s) replaced by desc_en.s, its English-pack guard (#164)."""
    at, = [i for i, o in enumerate(ops) if (o["block"], o["offset"].lower()) == (0, "0x1a8be0")]
    old = ops[at]
    assert old["note"].startswith("FL-08: ImageDescription stub") and bytes.fromhex(old["new"]) == film_exif.build(film_exif.HERE / "desc.s", out), \
        "the stub to replace must be 2.6's"
    new = film_exif.build(film_exif.HERE / "desc_en.s", out)
    assert stock0[0x1A8BE0:0x1A8BE0 + len(new)] == b"\xff" * len(new)
    note = ("#164: ImageDescription stub 0x6F33A000-0x6F33A075 + table 0x6F33A080 (research_notes/E-P1 film name EXIF/desc_en.s): only while the "
            "loaded language pack is English (word 0xAFE5F110 == 0xAFE8F234), ctx[28216] art code 69-74/78-83 -> the English text-table record of that "
            "look (SD-loaded names included) -> ctx+1384; in any other language nothing is written (stock OLYMPUS DIGITAL CAMERA)")
    return [*ops[:at], dict(old, new=new.hex(), note=note), *ops[at + 1:]]


def main(out: Path, write: bool) -> tuple[menu.Image, dict]:
    out.mkdir(parents=True, exist_ok=True)
    sdk_build.build(ROOT / "sdk/specs/overlays.toml", out)
    base = json.loads((out / "e-p1-v27-ovbase.json").read_text())
    stock = (ROOT / "firmware" / base["stock"]).read_bytes()
    base["ops"] = english_stub(out, marks_body(out, base["ops"], unpack(stock)[0][0].code), unpack(stock)[0][0].code)
    img = build_menu.image(base["ops"], stock)
    add_rows(img, ROWS)
    english_labels(img)
    hooks = stubs(out, img.stock[0])
    vig = artvig.ops(out, img.stock[0], bytes(img.c[0]))
    ops = menu.merge_ops(base["ops"], img) + hooks + vig
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    pb = unpack(patched)[0]
    want = bytearray(img.c[0])
    for o in hooks + vig:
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
