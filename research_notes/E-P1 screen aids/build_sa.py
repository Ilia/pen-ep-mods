"""E-P1 2.6 screen aids: op lists on top of builds/e-p1-v25.json (never modified).

    python3 -I "research_notes/E-P1 screen aids/build_sa.py" <out-dir>

Writes <out-dir>/e-p1-sa-{sens,zebra,both}.json: full op lists (v25's ops, a few replaced, plus new ones; no pin, no
build written) and checks each with tools/make.py apply + verify. Features:
  sens  Custom Menu A row "PK LVL" LOW/NORMAL/HIGH (setting 399, prm 0x30C1) -> the peaking threshold (#40, #10)
  zebra Custom Menu A row "ZEBRA" OFF/LOW/NORMAL/HIGH (setting 30, prm 0x81F1) -> Y >= 250/235/220 marked (#43)
A longer sens label ("PEAKING LVL", 11 chars) does not fit text 419's 18 B record: see relocate_dial_texts (build_sa.py <out-dir> --label TEXT
writes e-p1-sa-{sens2,both2}.json with that label; without --label the three pinned lists are written exactly as before).
Both read by research_notes/E-P1 screen aids/src/sa.S, linked at 0x6F1B5F00 and entered by a jmp from the v25 peaking body.
Menu method: research_notes/E-P1 focus peaking/menu.md, stubs/stageB_menu_row.py (one more dormant row per feature).
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops, make
from oe import unpack

B = 0x6F191420
STOCK = "OLY_E_068_1402_0000_0000.BIN"
R1 = (0x6F33B800, 0x6F33C800)           # my free run 1 (data)
R2 = (0x6F1B5F00, 0x6F1B6CF0)           # my free run 2 (code)
STATE_TABLE, NSTATES25 = 0x6F32E400, 131  # v25's copy of screen 5's state table
SCREEN5 = 0x6F477920                    # descriptor fields: +4 n states, +12 state table, +16 p3, +20 p4
STOCK_SM, STOCK_P3, STOCK_P4 = 0x6F46E678, 0x6F46EB00, 0x6F46EA3C
GROUP_A = 0x6F46E898
ELEM_TABLE = 0x6F45AA0C                 # element id -> record list pointer
VREC = {399: 0x6F4A5084, 30: 0x6F4A5098}  # value records of dormant settings 265 and 266, taken over
GUI = {"OFF": 156, "NORMAL": 213, "HIGH": 370, "LOW": 371}
# feature table: item, prm tag, row label (block 1 text index overwritten), popup id, extra value element id,
# value elements of the stock dormant row to re-text, and (raw value, label) in popup order
FEATURES = {
    "sens": dict(item=399, row=764, popup=682, high=684, label=419, label_at=0x21E62E, label_text="PK LVL", label_max=18,
                 entry=0x6F4614C0, vals=[(1, "LOW", 766), (0, "NORMAL", 767), (2, "HIGH", 684)], text_ids=(766, 767)),
    "zebra": dict(item=30, row=786, popup=683, high=685, label=418, label_at=0x21E61C, label_text="ZEBRA", label_max=18,
                  entry=0x6F4614F0, vals=[(0, "OFF", 788), (1, "LOW", 789), (2, "NORMAL", 790), (3, "HIGH", 685)],
                  text_ids=(788, 789, 790)),
}
ORDER = ["sens", "zebra"]
# English text table (block 1): 16 B entries {ptr, ..}, ptr = block-1 offset + TEXT_BASE (RAM image at 0xAFE5F120 = offset 0x1EF800)
TEXT_T, TEXT_BASE = 0x21F914, 0xAFE5F120 - 0x1EF800
# the DIAL P/M/A/S/MENU records (texts 418-422, 18/18/18/18/24 B, contiguous from 0x21E61C); v25 shortens 421 'DIAL S' -> 'W' in place
DIAL_SPAN = (0x21E62E, 0x21E664)        # texts 419-421: 54 B, none of them referenced except by the table entries and elements 2900-2902
DIAL_A, DIAL_A_LEN, W_AT, W_TEXT = 420, 18, 0x21E652, 421
P32 = lambda *v: struct.pack("<" + "I" * len(v), *v)
P16 = lambda *v: struct.pack("<" + "H" * len(v), *v)


def parts_from(new: bytes, src: bytes, src_off: int, min_run: int = 16) -> list[dict]:
    """Express `new` as copy-pieces (runs equal to the stock bytes `src` at block offset `src_off`) and hex pieces."""
    out, i, n = [], 0, len(new)
    while i < n:
        j = i
        while j < n and j < len(src) and new[j] == src[j]:
            j += 1
        if j - i >= min_run:
            out.append({"copy": hex(src_off + i), "length": j - i})
            i = j
            continue
        k = max(j, i + 1)           # a short or absent match: hex up to the next long match
        while k < n:
            m = k
            while m < n and m < len(src) and new[m] == src[m]:
                m += 1
            if m - k >= min_run:
                break
            k = max(m, k + 1)
        out.append({"hex": new[i:k].hex()})     # a hex piece always ends where a long match starts, so none follows another
        i = k
    return out


def piece_bytes(parts: list[dict], code: bytes) -> bytes:
    return b"".join(bytes.fromhex(p["hex"]) if "hex" in p else code[int(p["copy"], 16):][:p["length"]] for p in parts)


def utf16_record(text: str, size: int) -> bytes:
    """A block-1 text record {n, kind 1, chars, 0} that fits in `size` bytes (the rest of the old record is unreachable)."""
    rec = struct.pack("<2H", len(text), 1) + text.encode("utf-16-le") + b"\0\0"
    assert len(rec) <= size, f"{text!r} needs {len(rec)} B, record has {size}"
    return rec


class Plan:
    """Collects ops. `put` allocates in my data run; `edit` is a stock-bytes-asserted overwrite."""

    def __init__(self, stock_code: bytes, v25_code: bytes, labels: dict | None = None):
        self.sc, self.vc, self.ops, self.next = stock_code, v25_code, [], R1[0]
        self.data = {}
        self.labels = labels or {}      # feature -> row label text, overriding FEATURES[f]["label_text"]
        self.drop_v25 = set()           # (block, offset) of v25 ops this plan replaces

    def rd(self, addr: int, n: int, v25: bool = False) -> bytes:
        c = self.vc if v25 else self.sc
        return c[addr - B:addr - B + n]

    def put(self, name: str, raw: bytes, parts=None, align: int = 4, note: str = "") -> int:
        a = (self.next + align - 1) // align * align
        assert a + len(raw) <= R1[1], "my data run is full"
        assert self.vc[a - B:a - B + len(raw)] == b"\xff" * len(raw)
        op = {"block": 0, "offset": hex(a - B), "expect": "ff" * len(raw), "note": note or f"0x{a:08X}: {name}"}
        if parts:
            assert piece_bytes(parts, self.sc) == raw, name
            op.pop("expect")
            op.update(expect_sha256=hashlib.sha256(b"\xff" * len(raw)).hexdigest(), parts=parts)
        else:
            op["new"] = raw.hex()
        self.ops.append(op)
        self.next = a + len(raw)
        self.data[name] = a
        return a

    def edit(self, addr: int, new: bytes, note: str) -> None:
        self.ops.append({"block": 0, "offset": hex(addr - B), "expect": self.rd(addr, len(new)).hex(), "new": new.hex(), "note": note})


def build_rows(plan: Plan, feats: list[str], v25_ops: list[dict], sc1: bytes) -> list[int]:
    """Menu data and edits for the rows `feats` after PEAKING. Returns the indexes of v25 ops to drop."""
    sc, vc = plan.sc, plan.vc
    n = len(feats)
    ns = NSTATES25 + 2 * n
    st = bytearray(vc[STATE_TABLE - B:STATE_TABLE - B + 52 * NSTATES25])
    W = lambda i: list(struct.unpack_from("<13I", st, 52 * i))
    row_t, lst_t, s16 = W(129), W(130), W(16)
    prev = 129
    for k in range(n):
        rs, ls = NSTATES25 + 2 * k, NSTATES25 + 2 * k + 1
        r = list(row_t); r[0] = prev; r[2] = 16; r[6] = r[8] = ls
        l = list(lst_t); l[0] = l[2] = 0x200000 | ls; l[4] = l[8] = l[10] = rs
        if prev == 129:
            row_t[2] = rs
        else:
            pv = list(struct.unpack_from("<13I", st, 52 * prev)); pv[2] = rs
            st[52 * prev:52 * prev + 52] = struct.pack("<13I", *pv)
        st += struct.pack("<13I", *r) + struct.pack("<13I", *l)
        prev = rs
    st[52 * 129:52 * 130] = struct.pack("<13I", *row_t)
    s16[0] = prev
    st[52 * 16:52 * 17] = struct.pack("<13I", *s16)
    stock_st = sc[0x6F46CC44 - B:0x6F46CC44 - B + 52 * 129]
    # ops 8 (states) and 9 (state map) of v25 are replaced; 9 overlaps the longer table
    drop = [i for i, o in enumerate(v25_ops) if o["block"] == 0 and o["offset"] in ("0x19CFE0", "0x19EA7C")]
    assert len(drop) == 2
    tail = bytes(st[52 * 129:])
    parts = parts_from(bytes(st[:52 * 129]), stock_st, 0x6F46CC44 - B) + [{"hex": tail.hex()}]
    new_end = STATE_TABLE + len(st)
    assert new_end <= 0x6F3300A8, "the longer state table must stay clear of v25's items list"
    assert piece_bytes(parts, sc) == bytes(st)
    plan.ops.append({"block": 0, "offset": hex(STATE_TABLE - B), "expect_sha256": hashlib.sha256(b"\xff" * len(st)).hexdigest(),
                     "parts": parts, "note": f"screen 5 state table (v25's 131 states + {2 * n} for the rows {feats})"})
    # state map: stock 129 + v25's 2 + 2 per row; group A row r = 9, 10 (PEAKING is 8)
    sm = sc[STOCK_SM - B:STOCK_SM - B + 4 * 129] + P32(0x10800, 0x10801)
    for k in range(n):
        sm += P32(0x10800 + 0x100 * (k + 1), 0x10801 + 0x100 * (k + 1))
    a_sm = plan.put("statemap", sm, parts_from(sm, sc[STOCK_SM - B:STOCK_SM - B + 516], STOCK_SM - B), note="state map with the new rows")
    items = vc[0x6F3300A8 - B:0x6F3300A8 - B + 16] + P16(*[FEATURES[f]["item"] for f in feats])
    a_it = plan.put("items", items, align=2, note="group A items + new rows")
    flags = vc[0x6F3300B8 - B:0x6F3300B8 - B + 16] + P16(*[1] * n)
    a_fl = plan.put("flags", flags, align=2, note="group A flags + new rows")
    p3 = (sc[STOCK_P3 - B:STOCK_P3 - B + 292] + P32(129 << 16 | 264)
          + b"".join(P32(((NSTATES25 + 2 * k) << 16) | FEATURES[f]["item"]) for k, f in enumerate(feats)) + P32(2000))
    p4 = sc[STOCK_P4 - B:STOCK_P4 - B + 192] + P32(130 << 16 | 264) + b"".join(P32(((NSTATES25 + 2 * k + 1) << 16) | FEATURES[f]["item"]) for k, f in enumerate(feats)) + P32(2000)
    assert sc[STOCK_P3 - B + 292:STOCK_P3 - B + 296] == P32(2000) and sc[STOCK_P4 - B + 192:STOCK_P4 - B + 196] == P32(2000)
    a_p3 = plan.put("p3", p3, parts_from(p3, sc[STOCK_P3 - B:STOCK_P3 - B + 292], STOCK_P3 - B), note="row-state -> item list")
    a_p4 = plan.put("p4", p4, parts_from(p4, sc[STOCK_P4 - B:STOCK_P4 - B + 192], STOCK_P4 - B), note="list-state -> item list")
    # v25 pointer ops replaced (screen descriptor and group A)
    repl = {}
    for o in v25_ops:
        if o["block"] == 0 and o["offset"] in ("0x2E6504", "0x2E6510", "0x2E6514", "0x2DD614", "0x2DD47C", "0x2DD480", "0x2DD484"):
            repl[o["offset"]] = o
    assert len(repl) == 7
    newv = {"0x2E6504": P32(ns), "0x2E6510": P32(a_p3), "0x2E6514": P32(a_p4), "0x2DD614": P32(a_sm),
            "0x2DD47C": P32(a_it), "0x2DD480": P32(8 + n), "0x2DD484": P32(a_fl)}
    for off, o in repl.items():
        drop.append(v25_ops.index(o))
        plan.ops.append(dict(o, new=newv[off].hex(), note=o["note"] + f" (screen-aids: {n} more row(s))"))
    # one block of state: the fields of each row
    for f in feats:
        build_row(plan, f, sc1)
    return drop


def build_row(plan: Plan, f: str, sc1: bytes) -> None:
    sc = plan.sc
    d = FEATURES[f]
    item = d["item"]
    label_gui = d["label"] + 56
    vals = d["vals"]
    # value elements: stock dormant ones re-texted in place, the extra one a copy
    for (raw, name, eid), tid in zip(vals, list(d["text_ids"]) + [None]):
        if tid is None:
            continue
        rec = struct.unpack_from("<I", sc, ELEM_TABLE - B + 4 * eid)[0]
        plan.edit(rec + 8, P16(GUI[name]), f"element {eid} (dormant value element of setting {item}): text -> {name}")
    hi_raw, hi_name, hi_id = vals[-1]
    src_id = d["text_ids"][-1]
    src = struct.unpack_from("<I", sc, ELEM_TABLE - B + 4 * src_id)[0]
    el = bytearray(plan.rd(src, 48)); struct.pack_into("<H", el, 8, GUI[hi_name])
    parts = [{"copy": hex(src - B), "length": 8}, {"hex": P16(GUI[hi_name]).hex()}, {"copy": hex(src - B + 10), "length": 38}]
    a_hi = plan.put(f"{f}_high", bytes(el), parts, note=f"new value element {hi_id} ({hi_name}) of setting {item}")
    old_slot = ELEM_TABLE + 4 * hi_id
    plan.edit(old_slot, P32(a_hi), f"element table slot {hi_id} (dormant, no user) -> the {hi_name} value element")
    # value list and op-52 (value -> element) list
    a_vl = plan.put(f"{f}_values", bytes(v for v, _, _ in vals), align=2, note=f"value list of setting {item}")
    a_op = plan.put(f"{f}_op52", b"".join(struct.pack("<HHIHH", 1, 0, v, e, 0) for v, _, e in vals), note=f"op-52 value list of setting {item}")
    # popup in the layout of element 603 (as v25's PEAKING popup)
    e603 = 0x6F3FEB28
    R = lambda k: bytearray(plan.rd(e603 + 24 * k, 24))
    assert struct.unpack_from("<2H", R(1), 0) == (3, 525) and struct.unpack_from("<5H", R(8), 0) == (8, 45, 216, 54, 156)
    pop = bytearray(R(0)); t = R(1); struct.pack_into("<H", t, 2, label_gui); pop += t
    nv = len(vals)
    for k in range(nv):
        r = R(2); struct.pack_into("<H", r, 6, 38 + 32 * k); pop += r
    for k in range(nv):
        r = R(5); struct.pack_into("<H", r, 6, 38 + 32 * k); struct.pack_into("<H", r, 8, k); pop += r
    for k, (_, name, _) in enumerate(vals):
        r = R(8); struct.pack_into("<H", r, 6, 54 + 32 * k); struct.pack_into("<H", r, 8, GUI[name]); struct.pack_into("<H", r, 12, k); pop += r
    pop += bytes(24)
    a_pop = plan.put(f"{f}_popup", bytes(pop), note=f"popup of setting {item} ({nv} entries)")
    plan.edit(ELEM_TABLE + 4 * d["popup"], P32(a_pop), f"element table slot {d['popup']} (dormant, no user) -> the popup of setting {item}")
    # row element: label, popup id
    plan.edit(plan_rec(sc, d["row"]) + 24 + 8, P16(label_gui), f"row element {d['row']}: label 730 (blank) -> text {d['label']}")
    plan.edit(plan_rec(sc, d["row"]) + 48 + 10, P16(d["popup"]), f"row element {d['row']}: popup id 0 -> {d['popup']}")
    # op-52 table entry: list pointer and count
    plan.edit(d["entry"] + 4, P32(a_op), f"op-52 table entry of setting {item}: list -> new")
    plan.edit(d["entry"] + 8, P32(nv), f"op-52 table entry of setting {item}: count -> {nv}")
    # value record taken over from a dormant setting
    rec = VREC[item]
    plan.edit(rec, P16(item), f"value record 0x{rec:08X} (dormant, no user): info -> {item}")
    plan.edit(rec + 4, P32(a_vl), "value record: list -> new")
    plan.edit(rec + 12, P16(nv), f"value record: count -> {nv}")
    # block 1 text
    code1 = d["label_at"]
    text = plan.labels.get(f, d["label_text"])
    old = sc1[code1:code1 + d["label_max"]]
    if len(text) <= (d["label_max"] - 6) // 2:           # fits the old record: overwrite in place (the pinned lists)
        new = utf16_record(text, d["label_max"])
        plan.ops.append({"block": 1, "offset": hex(code1), "expect": old[:len(new)].hex(), "new": new.hex(),
                         "note": f"English text {d['label']} ({old[4:4 + 12].decode('utf-16-le', 'ignore')}...) -> {text}, in place"})
    else:
        assert f == "sens", "only the sens label has room to grow (texts 419-421)"
        relocate_dial_texts(plan, sc1, text)
    if item == 399:
        plan.edit(0x6F49E3A8 + 4 * 399, P32(0), "default of setting 399: 1 -> 0 (the prm image holds 0; raw 0 is NORMAL)")


def relocate_dial_texts(plan: Plan, sc1: bytes, text: str) -> None:
    """A row label longer than text 419's 18 B record. The English text table is a pointer table (entry = {ptr, ..}, 16 B), and texts 419-421
    sit in one 54 B run (0x21E62E-0x21E664, the DIAL M / A / S records; v25's 'W' for 421 sits in its first 8 B). Rewrite that run as
    label (419) | 'DIAL A' (420, moved, unchanged) | 'W' (421, moved, as v25 wrote it), in table order, and re-point entries 420 and 421.
    Nothing else moves: 418 and 422 keep their records, no other entry or byte changes."""
    lo, hi = DIAL_SPAN
    lab = utf16_record(text, hi - lo - DIAL_A_LEN - 8)       # 28 B at most = 11 characters; then DIAL A and 'W' (8 B) end at or before `hi`
    a_at, w_at = lo + len(lab), lo + len(lab) + DIAL_A_LEN
    rec_a = sc1[0x21E640:0x21E640 + DIAL_A_LEN]
    v25_w = next(o for o in plan.v25_ops if o["block"] == 1 and o["offset"].lower() == hex(W_AT))
    rec_w = bytes.fromhex(v25_w["new"])
    assert rec_a == struct.pack("<2H", 6, 1) + "DIAL A".encode("utf-16-le") + b"\0\0" and rec_w == utf16_record("W", 8)
    new = lab + rec_a + rec_w
    plan.drop_v25.add((1, v25_w["offset"]))
    plan.ops.append({"block": 1, "offset": hex(lo), "expect": sc1[lo:lo + len(new)].hex(), "new": new.hex(),
                     "note": f"English texts 419-421 (DIAL M / DIAL A / 'W') rewritten in their own 54 B run as {text!r} | DIAL A | 'W' (v25's), in table order; "
                             f"replaces v25's in-place 'W' op at {v25_w['offset']}"})
    for idx, at in ((DIAL_A, a_at), (W_TEXT, w_at)):
        e = TEXT_T + 16 * idx
        old_ptr = struct.unpack_from("<I", sc1, e)[0]
        assert old_ptr == 0xAFE5F120 + (0x21E640 if idx == DIAL_A else W_AT) - 0x1EF800, hex(old_ptr)
        plan.ops.append({"block": 1, "offset": hex(e), "expect": sc1[e:e + 4].hex(), "new": struct.pack("<I", at + TEXT_BASE).hex(),
                         "note": f"English text table entry {idx}: pointer 0x{old_ptr:08X} -> 0x{at + TEXT_BASE:08X} (record moved to block-1 0x{at:X})"})


def plan_rec(sc: bytes, eid: int) -> int:
    return struct.unpack_from("<I", sc, ELEM_TABLE - B + 4 * eid)[0]


def assemble(scratch: Path) -> bytes:
    tb = ROOT / "build/toolchain/bin/mn10300-elf-"
    subprocess.run([f"{tb}as", HERE / "src/sa.S", "-o", scratch / "sa.o"], check=True)
    subprocess.run([f"{tb}ld", "-T", HERE / "src/sa.ld", "-o", scratch / "sa.elf", scratch / "sa.o"], check=True)
    return (scratch / "sa.elf").read_bytes()


def build_list(feats: list[str], spec: dict, stock: bytes, v25: bytes, elf: bytes, labels: dict | None = None) -> list[dict]:
    sc = unpack(stock)[0][0].code
    sc1 = unpack(stock)[0][1].code
    vc = unpack(v25)[0][0].code
    plan = Plan(sc, vc, labels)
    ops = spec["ops"]
    plan.v25_ops = ops
    drop = []
    # the peaking body of v25 hands over to sa_body (v25 op 38: stub 0x6F1B1F20; its body starts at +0x15)
    o38 = next(o for o in ops if o["block"] == 0 and o["offset"] == "0x20B00")
    stub = bytearray.fromhex(o38["new"])
    S = 0x6F1B1F20 + 0x15
    assert stub[0x15:0x1B] == bytes.fromhex("fccc219a0000")   # mov 0x9A21,d0: the body's first instruction
    stub[0x15:0x1A] = b"\xdc" + struct.pack("<i", 0x6F1B5F00 - S)
    drop.append(ops.index(o38))
    plan.ops.append(dict(o38, new=bytes(stub).hex(), note=o38["note"][:60] + " | screen aids: first instruction of the body -> jmp 0x6F1B5F00 (sa_body)"))
    if feats:
        drop += build_rows(plan, feats, ops, sc1)
    new_code = elf_ops.to_ops(elf, sc)
    assert len(new_code) == 1 and new_code[0]["expect"] == "ff" * (len(new_code[0]["new"]) // 2)
    a = B + int(new_code[0]["offset"], 16)
    assert a == R2[0] and a + len(new_code[0]["new"]) // 2 <= R2[1]
    new_code[0]["note"] = "screen aids: sa_body (research_notes/E-P1 screen aids/src/sa.S)"
    drop += [i for i, o in enumerate(ops) if (o["block"], o["offset"]) in plan.drop_v25]
    return [o for i, o in enumerate(ops) if i not in set(drop)] + plan.ops + new_code


def main(out: Path, label: str | None = None) -> None:
    """No `label`: the pinned lists e-p1-sa-{sens,zebra,both}. With `label`: e-p1-sa-{sens2,both2} (PK LVL row reads `label`)."""
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    v25, _ = make.apply(stock, spec["ops"])
    elf = assemble(out)
    todo = (("sens", ["sens"]), ("zebra", ["zebra"]), ("both", ["sens", "zebra"])) if label is None else (("sens2", ["sens"]), ("both2", ["sens", "zebra"]))
    for name, feats in todo:
        ops = build_list(feats, spec, stock, v25, elf, None if label is None else {"sens": label})
        patched, edits = make.apply(stock, ops)
        bad = make.verify(stock, patched, edits)
        assert not bad, bad
        j = dict(spec, name=f"e-p1-sa-{name}", ops=ops, description=f"E-P1 2.6 screen aids ({name}), not a build")
        j.pop("sha256", None)
        (out / f"e-p1-sa-{name}.json").write_text(json.dumps(j, indent=1))
        print(f"{name}: {len(ops)} ops, {len(edits)} stock bytes changed")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]), args[args.index("--label") + 1] if "--label" in args else None)
