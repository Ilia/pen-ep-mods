"""Tests of build_sa.py: the pieces, then each op list read back as the camera would read the menu."""
import json, struct, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "tools"))
import build_sa as sa, make
from oe import unpack

B = sa.B
SPEC = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
STOCK = (ROOT / "firmware" / sa.STOCK).read_bytes()
SC = unpack(STOCK)[0][0].code
SC1 = unpack(STOCK)[0][1].code
V25_BIN = make.apply(STOCK, SPEC["ops"])[0]
V25 = unpack(V25_BIN)[0][0].code
ELF = None


@pytest.fixture(scope="session")
def elf(tmp_path_factory):
    return sa.assemble(tmp_path_factory.mktemp("sa"))


def patched(feats, elf, labels=None):
    ops = sa.build_list(feats, SPEC, STOCK, V25_BIN, elf, labels)
    data, edits = make.apply(STOCK, ops)
    assert make.verify(STOCK, data, edits) == []
    blocks = unpack(data)[0]
    return ops, blocks[0].code, blocks[1].code


# ---- pieces
def test_parts_from_roundtrip_and_copy_threshold():
    src = bytes(range(64))
    new = src[:20] + b"\xaa\xbb" + src[22:40] + b"\x01\x02\x03"
    parts = sa.parts_from(new, src, 0x100)
    assert sa.piece_bytes(parts, bytes(0x100) + src) == new
    assert parts[0] == {"copy": "0x100", "length": 20}
    assert parts[1] == {"hex": "aabb"}
    assert parts[2] == {"copy": "0x116", "length": 18}
    assert parts[3] == {"hex": "010203"}


def test_parts_from_short_matches_become_hex_and_merge():
    src = bytes(range(40))
    new = bytes([9]) + src[1:5] + bytes([8]) + src[6:40]
    parts = sa.parts_from(new, src, 0)
    assert parts[0] == {"hex": new[:6].hex()}
    assert parts[1]["copy"] == "0x6" and parts[1]["length"] == 34


def test_parts_from_match_right_after_a_miss_is_found():
    src = bytes(range(60))
    parts = sa.parts_from(bytes([9]) + src[1:50], src, 0)
    assert parts == [{"hex": "09"}, {"copy": "0x1", "length": 49}]


def test_parts_from_merges_hex_after_a_copy():
    src = bytes(range(60))
    new = src[:20] + b"\xaa" + src[21:25] + b"\xbb" + src[26:60]
    assert sa.parts_from(new, src, 0) == [{"copy": "0x0", "length": 20}, {"hex": (b"\xaa" + src[21:25] + b"\xbb").hex()}, {"copy": "0x1a", "length": 34}]


def _reference_parts(new, src, off, min_run):
    """The spec: maximal runs of bytes equal to the stock bytes, of at least min_run, are copies; the rest is hex."""
    eq = [i < len(src) and new[i] == src[i] for i in range(len(new))]
    out, i = [], 0
    while i < len(new):
        j = i
        while j < len(new) and eq[j] == eq[i]:
            j += 1
        if eq[i] and j - i >= min_run:
            out.append(("copy", off + i, j - i))
        else:
            if out and out[-1][0] == "hex":
                out[-1] = ("hex", out[-1][1] + new[i:j])
            else:
                out.append(("hex", new[i:j]))
        i = j
    return out


def test_parts_from_matches_the_reference_on_random_data():
    import random
    rnd = random.Random(5)
    for _ in range(400):
        src = bytes(rnd.randrange(3) for _ in range(rnd.randrange(0, 70)))
        new = bytearray(src)
        for _ in range(rnd.randrange(0, 5)):
            if new:
                new[rnd.randrange(len(new))] = rnd.randrange(3)
        new = bytes(new) + bytes(rnd.randrange(3) for _ in range(rnd.randrange(0, 20)))
        new = new[:rnd.randrange(0, len(new) + 1)] if rnd.random() < 0.3 else new
        for min_run in (1, 3, 16):
            got = [(("copy", int(p["copy"], 16), p["length"]) if "copy" in p else ("hex", bytes.fromhex(p["hex"])))
                   for p in sa.parts_from(new, src, 0, min_run)]
            assert got == _reference_parts(new, src, 0, min_run), (new, src, min_run)


def test_parts_from_default_run_is_sixteen():
    src = bytes(range(40))
    assert sa.parts_from(src[:16] + b"\xee", src, 0) == [{"copy": "0x0", "length": 16}, {"hex": "ee"}]
    assert sa.parts_from(src[:15] + b"\xee", src, 0) == [{"hex": (src[:15] + b"\xee").hex()}]


def test_parts_from_all_new():
    assert sa.parts_from(b"\x01\x02", b"", 0) == [{"hex": "0102"}]


def test_utf16_record_fits_and_refuses():
    assert sa.utf16_record("ZEBRA", 18) == bytes.fromhex("05000100") + "ZEBRA".encode("utf-16-le") + b"\0\0"
    assert len(sa.utf16_record("PK LVL", 18)) == 18
    with pytest.raises(AssertionError):
        sa.utf16_record("PK LEVEL", 18)


# ---- reading the menu back
def u32(c, a): return struct.unpack_from("<I", c, a - B)[0]
def u16(c, a): return struct.unpack_from("<H", c, a - B)[0]


def states(c):
    n, tab = u32(c, 0x6F477924), u32(c, 0x6F47792C)
    return n, [struct.unpack_from("<13I", c, tab - B + 52 * i) for i in range(n)]


def text_of(c1, idx):
    p = struct.unpack_from("<I", c1, 0x21F914 + 16 * idx)[0]
    off, s = 0x1EF800 + p - 0xAFE5F120, ""
    while True:
        n, k = struct.unpack_from("<2H", c1, off)
        if n == 0:
            return s
        s += c1[off + 4:off + 4 + 2 * n].decode("utf-16-le"); off += 4 + 2 * n


def element(c, eid):
    p = u32(c, sa.ELEM_TABLE + 4 * eid)
    out = []
    while True:
        x = struct.unpack_from("<12H", c, p - B + 24 * len(out))
        if x[0] == 0:
            return out
        out.append(x)


def value_record(c, info):
    hits = [a for a in range(0x6F4A40A8, 0x6F4A40A8 + 275 * 20, 20) if u16(c, a) == info]
    assert len(hits) == 1
    a = hits[0]
    ptr, n = u32(c, a + 4), u16(c, a + 12)
    return list(c[ptr - B:ptr - B + n])


def op52(c, info):
    for k in range(122):
        a = 0x6F460E60 + 16 * k
        if u32(c, a) == info:
            lst, n = u32(c, a + 4), u32(c, a + 8)
            return [struct.unpack_from("<HHIHH", c, lst - B + 12 * j) for j in range(n)]
    raise AssertionError(info)


@pytest.mark.parametrize("feats", [["sens"], ["zebra"], ["sens", "zebra"]])
def test_menu_chain_and_rows(feats, elf):
    ops, c, c1 = patched(feats, elf)
    n, st = states(c)
    assert n == 131 + 2 * len(feats)
    # walk down from MF ASSIST (state 15): PEAKING, the new rows, then back to the next row
    chain, s = [], 15
    for _ in range(6):
        s = st[s][2]
        chain.append(s)
        if s == 16:
            break
    rows = [131 + 2 * k for k in range(len(feats))]
    assert chain == [129] + rows + [16]
    # and up again
    s, up = 16, []
    while s != 15:
        s = st[s][0]
        up.append(s)
    assert up == [*reversed(chain[:-1]), 15]
    smap = [u32(c, u32(c, 0x6F46EA34) + 4 * i) for i in range(n)]
    items = [u16(c, u32(c, 0x6F46E898 + 4) + 2 * i) for i in range(u32(c, 0x6F46E898 + 8))]
    assert items[-1 - len(feats):] == [264] + [sa.FEATURES[f]["item"] for f in feats]
    old_items = [u16(V25, u32(V25, 0x6F46E898 + 4) + 2 * i) for i in range(8)]
    old_flags = [u16(V25, u32(V25, 0x6F46E898 + 12) + 2 * i) for i in range(8)]
    assert items == old_items + [sa.FEATURES[f]["item"] for f in feats]
    assert [u16(c, u32(c, 0x6F46E898 + 12) + 2 * i) for i in range(8 + len(feats))] == old_flags + [1] * len(feats)
    for ptr, al in ((0x6F46EA34, 4), (0x6F477930, 4), (0x6F477934, 4)):
        assert u32(c, ptr) % al == 0
    assert u32(c, 0x6F46E898 + 4) % 2 == 0 and u32(c, 0x6F46E898 + 12) % 2 == 0
    p3 = [u32(c, u32(c, 0x6F477930) + 4 * i) for i in range(80)]
    p4 = [u32(c, u32(c, 0x6F477934) + 4 * i) for i in range(80)]
    assert p3[p3.index(2000) - 1 - len(feats)] == 129 << 16 | 264
    for k, f in enumerate(feats):
        rs, ls, item = 131 + 2 * k, 132 + 2 * k, sa.FEATURES[f]["item"]
        g, r, lst = smap[rs] >> 16, (smap[rs] >> 8) & 0xFF, smap[rs] & 1
        assert (g, r, lst) == (1, 9 + k, 0) and items[r - 1] == item
        assert smap[ls] == (1 << 16 | (9 + k) << 8 | 1)
        assert (rs << 16 | item) in p3 and (ls << 16 | item) in p4
        assert st[rs][6] == st[rs][8] == ls and st[ls][8] == st[ls][10] == st[ls][4] == rs
        assert st[ls][0] == st[ls][2] == 0x200000 | ls
        # row element: label and popup
        d = sa.FEATURES[f]
        row = element(c, d["row"])
        assert row[1][4] == d["label"] + 56 and row[2][5] == d["popup"]
        assert text_of(c1, d["label"]) == d["label_text"]
        # values: value record, op-52 list, element texts, popup
        want = [(v, name) for v, name, _ in d["vals"]]
        assert value_record(c, item) == [v for v, _ in want]
        recs = op52(c, item)
        assert [r[2] for r in recs] == [v for v, _ in want]
        for (v, name), rec in zip(want, recs):
            e = element(c, rec[3])
            assert len(e) == 1 and e[0][4] == sa.GUI[name] and e[0][6] == item
        pop = element(c, d["popup"])
        assert pop[1][1] == d["label"] + 56
        assert [x[4] for x in pop if x[0] == 8 and x[1] == 45] == [sa.GUI[nm] for _, nm in want]
        nv = len(want)
        pop_op = [o for o in ops if o["note"].startswith(f"popup of setting {item} ")]
        assert len(pop_op) == 1 and len(pop_op[0]["new"]) // 2 == 24 * (3 * nv + 3)    # records + the end record, nothing more
        base = element(c, 603)          # the stock 3-entry pop-up whose layout this copies
        assert len(pop) == 2 + 3 * nv and pop[0] == base[0]
        assert pop[1][:4] == (3, d["label"] + 56, 216, 17) and pop[1][4:] == base[1][4:]
        for k in range(nv):
            t2, t5, t8 = list(base[2]), list(base[5]), list(base[8])
            t2[3] = 38 + 32 * k
            t5[3], t5[4] = 38 + 32 * k, k
            t8[3], t8[4], t8[6] = 54 + 32 * k, sa.GUI[want[k][1]], k
            assert pop[2 + k] == tuple(t2) and pop[2 + nv + k] == tuple(t5) and pop[2 + 2 * nv + k] == tuple(t8)
    if "sens" in feats:
        assert u32(c, 0x6F49E3A8 + 4 * 399) == 0
    # PEAKING itself is untouched
    assert value_record(c, 264) == [0, 1, 2, 3]
    assert text_of(c1, 451) == "PEAKING"


def test_only_allowed_places_and_nothing_stage0_replaces(elf):
    ops, _, _ = patched(["sens", "zebra"], elf)
    new = [o for o in ops if o not in SPEC["ops"]]
    for o in new:
        n = len(o["new"]) // 2 if "new" in o else sum(p.get("length") or len(p["hex"]) // 2 for p in o["parts"])
        if o["block"] == 0:
            a = B + int(o["offset"], 16)
            assert a not in (0x6F1B1A00, 0x6F1B1A20 - 0x20, 0x6F52FB4E) and not (a <= 0x6F52FB4E < a + n)
            assert int(o["offset"], 16) not in (0x205E0, 0x39E72E)
    free = [o for o in new if o["block"] == 0 and o["expect" if "expect" in o else "expect_sha256"] and
            ("expect" in o and set(o["expect"]) == {"f"} or "parts" in o)]
    for o in free:
        a = B + int(o["offset"], 16)
        n = len(o["new"]) // 2 if "new" in o else sum(p.get("length") or len(p["hex"]) // 2 for p in o["parts"])
        assert sa.R1[0] <= a and a + n <= sa.R1[1] or sa.R2[0] <= a and a + n <= sa.R2[1] or 0x6F32E400 <= a < 0x6F3300A8 or a == 0x6F1B1F20


def test_free_runs_ff_and_unreferenced():
    for lo, hi in (sa.R1, sa.R2):
        assert SC[lo - B:hi - B] == b"\xff" * (hi - lo) and V25[lo - B:hi - B] == b"\xff" * (hi - lo)
        for i in range(len(V25) - 4):
            w = struct.unpack_from("<I", V25, i)[0]
            if w >> 24 in (0x6F, 0xAF) and lo & 0xFFFFFF <= w & 0xFFFFFF < hi & 0xFFFFFF:
                # an immediate or aligned word pointing into the run would be a user of it
                assert False, hex(B + i)
            if V25[i] in (0xDD, 0xDC):                      # a rel32 call or jump landing in the run
                t = (B + i + struct.unpack_from("<i", V25, i + 1)[0]) & 0xFFFFFFFF
                assert not lo <= t < hi, hex(B + i)


def test_state_bytes_free_and_only_v25_names_the_first_two():
    lo = 0x6F1B1F10
    assert SC[lo - B:lo - B + 16] == b"\xff" * 16 and V25[lo - B:lo - B + 16] == b"\xff" * 16
    for i in range(len(V25) - 4):
        w = struct.unpack_from("<I", V25, i)[0]
        if w >> 24 in (0x6F, 0xAF):
            a = w & 0xFFFFFF
            if 0x1B1F12 <= a < 0x1B1F20:
                assert False, f"v25 names {w:#x} at {B + i:#x}"   # LAST/CNT (0x1B1F10/11) are v25's, 12-15 must be free


# ---- the long label (relocated DIAL texts)
PINNED = {n: json.loads((ROOT / f"builds/e-p1-v26-sa-{n}.json").read_text()) for n in ("sens", "both", "zebra")}
WIDE = {"sens": "PEAKING LVL"}
NTEXT = 676                                         # entries of the English text table (it ends where the language entry ends, 0x222354)


def ptrs(c1): return [struct.unpack_from("<I", c1, sa.TEXT_T + 16 * i)[0] for i in range(NTEXT)]
def rec_len(c1, idx):
    off, n = ptrs(c1)[idx] - sa.TEXT_BASE, 0
    while struct.unpack_from("<H", c1, off + n)[0]:
        n += 4 + 2 * struct.unpack_from("<H", c1, off + n)[0]
    return n + 2


def test_utf16_record_eleven_chars_is_28_bytes_and_twelve_refused():
    assert len(sa.utf16_record("PEAKING LVL", 28)) == 28
    with pytest.raises(AssertionError):
        sa.utf16_record("PEAKING LVL!", 28)


def swapped_pinned(name, lst):
    """The pinned spec's ops are the list with its start-up stub op (0x205E0, FIRMWARE shows BODY 2.6) replaced."""
    stub = next(o for o in PINNED[name]["ops"] if o["offset"] == "0x205E0")
    return [stub if (o["block"], o["offset"]) == (0, "0x205E0") else o for o in lst]


@pytest.mark.parametrize("name,feats", [("sens", ["sens"]), ("zebra", ["zebra"]), ("both", ["sens", "zebra"])])
def test_default_lists_are_the_pinned_ones(name, feats, elf):
    ops, _, _ = patched(feats, elf)
    assert swapped_pinned(name, ops) == PINNED[name]["ops"]
    assert not any(o["block"] == 1 and o["offset"] == hex(sa.TEXT_T + 16 * 420) for o in ops)     # no table edit without a long label


def test_default_sens_build_is_the_pinned_sha256(elf):
    import hashlib
    ops = swapped_pinned("sens", sa.build_list(["sens"], SPEC, STOCK, V25_BIN, elf))
    assert hashlib.sha256(make.apply(STOCK, ops)[0]).hexdigest() == PINNED["sens"]["sha256"]


@pytest.mark.parametrize("feats", [["sens"], ["sens", "zebra"]])
def test_long_label_shows_and_the_other_texts_stay(feats, elf):
    ops, c, c1 = patched(feats, elf, WIDE)
    _, c_old, c1_old = patched(feats, elf)
    assert text_of(c1, 419) == "PEAKING LVL"
    assert [text_of(c1, i) for i in (420, 421, 422)] == ["DIAL A", "W", "W:WHITE"]
    assert text_of(c1, 418) == ("ZEBRA" if "zebra" in feats else "DIAL P")
    assert text_of(c1, 451) == "PEAKING"
    assert c == c_old                                           # block 0 untouched by the label
    p = ptrs(c1)                                                # ascending table; 419-421 back to back; 422 starts where 421 ends
    for i in range(NTEXT):                                      # every other entry decodes as before (entries 236-255 are null: no text)
        if i not in (419, 420, 421) and p[i]:
            assert text_of(c1, i) == text_of(c1_old, i), i
    assert p[:420] == ptrs(c1_old)[:420] and p[422:] == ptrs(c1_old)[422:]
    assert [x for x in p if x] == sorted(x for x in p if x)
    assert p[419] + rec_len(c1, 419) == p[420] and p[420] + rec_len(c1, 420) == p[421] and p[421] + rec_len(c1, 421) == p[422]
    assert (p[419] - sa.TEXT_BASE, p[422] - sa.TEXT_BASE) == (0x21E62E, 0x21E664)
    diff = [i for i in range(len(c1)) if c1[i] != c1_old[i]]    # block 1 differs only in the three records and two table entries
    t420, t421 = sa.TEXT_T + 16 * 420, sa.TEXT_T + 16 * 421
    assert diff and all(0x21E62E <= i < 0x21E664 or t420 <= i < t420 + 4 or t421 <= i < t421 + 4 for i in diff)
    assert element(c, sa.FEATURES["sens"]["row"])[1][4] == 475  # the row reads the label through text 419 (GUI 475), as before
    assert not any(o["block"] == 1 and o["offset"].lower() == "0x21e652" for o in ops)
    assert [o["offset"] for o in SPEC["ops"] if o not in ops and o["block"] == 1] == ["0x21E652"]   # v25's 'W' op is the only v25 text op gone


def test_fallback_label_pk_level_also_relocates(elf):
    _, c, c1 = patched(["sens"], elf, {"sens": "PK LEVEL"})
    assert text_of(c1, 419) == "PK LEVEL" and text_of(c1, 420) == "DIAL A" and text_of(c1, 421) == "W"
    p = ptrs(c1)
    assert p[420] - sa.TEXT_BASE == 0x21E62E + 22 and p[421] - sa.TEXT_BASE == 0x21E62E + 22 + 18


def test_short_label_stays_in_place(elf):
    ops, _, c1 = patched(["sens"], elf, {"sens": "PK LV"})
    assert text_of(c1, 419) == "PK LV"
    assert ptrs(c1) == ptrs(unpack(STOCK)[0][1].code)
    assert [o for o in ops if o["block"] == 1 and "419" in o["note"]][0]["note"].endswith("PK LV, in place")


def test_label_too_long_or_on_another_feature_is_refused(elf):
    with pytest.raises(AssertionError):
        sa.build_list(["sens"], SPEC, STOCK, V25_BIN, elf, {"sens": "PEAKING LVL!"})
    with pytest.raises(AssertionError):
        sa.build_list(["zebra"], SPEC, STOCK, V25_BIN, elf, {"zebra": "ZEBRA STRIPES"})


def test_nothing_else_points_at_the_moved_records():
    """Texts 420 / 421 are reached only through their table entries: in blocks 0, 2, 3 and in the English language entry of block 1 no word
    holds a pointer to a record of 0x21E61C-0x21E67C (aliases 0xAF/0x6F/0x60/0xAE) except the table entries 418-422. Other hits in
    block 1 lie in other languages' areas (their own data)."""
    blocks = [b.code for b in unpack(STOCK)[0]]
    table = {sa.TEXT_T + 16 * i for i in range(418, 423)}
    for off in range(0x21E61C, 0x21E67C, 2):
        for alias in (0xAF000000, 0x6F000000, 0x60000000, 0xAE000000):
            pat = struct.pack("<I", ((off + sa.TEXT_BASE) & 0xFFFFFF) | alias)
            for bi, b in enumerate(blocks):
                i = b.find(pat)
                while i >= 0:
                    english = bi == 1 and 0x1EF800 <= i < 0x222354
                    assert (not english and bi == 1) or (english and i in table), (bi, hex(i), hex(off))
                    i = b.find(pat, i + 1)


def test_main_with_label_writes_sens2_and_both2_only(tmp_path):
    sa.main(tmp_path, "PEAKING LVL")
    assert sorted(p.name for p in tmp_path.glob("e-p1-sa-*.json")) == ["e-p1-sa-both2.json", "e-p1-sa-sens2.json"]
    lst = json.loads((tmp_path / "e-p1-sa-sens2.json").read_text())
    assert lst["name"] == "e-p1-sa-sens2" and "sha256" not in lst
    data, edits = make.apply(STOCK, lst["ops"])
    assert text_of(unpack(data)[0][1].code, 419) == "PEAKING LVL" and make.verify(STOCK, data, edits) == []
    both = json.loads((tmp_path / "e-p1-sa-both2.json").read_text())["ops"]
    assert [o for o in both if o["block"] == 1 and o["offset"] == "0x21e61c"]      # ZEBRA text 418 still in place in both2


def test_relocation_refuses_a_v25_w_record_it_does_not_know(elf):
    spec = json.loads(json.dumps(SPEC))
    w = next(o for o in spec["ops"] if o["block"] == 1 and o["offset"] == "0x21E652")
    w["new"] = "0100010058000000"                                   # 'X' instead of 'W'
    with pytest.raises(AssertionError):
        sa.build_list(["sens"], spec, STOCK, V25_BIN, elf, WIDE)
