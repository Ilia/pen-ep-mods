"""Checks for icons.py (#57: boxed icons "2:1", "21:9", "XPN").  Expected values are written out by hand; the shipped bytes are read with a
second decoder written here, not with the module's.
    nice uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_icons.py -q
"""
import copy, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import icons as I
from oe import unpack

R = 0xAFC84320                                               # runtime address of block 1 offset 0
STOCK_ICONS = {1172: "16:9", 1173: "3:2", 1174: "3:4", 1175: "5:4", 1176: "6:5", 1177: "6:6", 1178: "7:5", 1179: "7:6", 1389: "4:3"}


@pytest.fixture(scope="module")
def s1():
    return unpack((HERE.parents[1] / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes())[0][1].code


@pytest.fixture(scope="module")
def new(s1):
    n = bytearray(s1)
    for o in I.ops(s1):
        a = int(o["offset"], 16)
        assert o["block"] == 1 and bytes(n[a:a + len(o["new"]) // 2]).hex() == o["expect"] and o["note"].endswith(" (#57)")
        n[a:a + len(o["new"]) // 2] = bytes.fromhex(o["new"])
    return bytes(n)


def pixels(b1, g, v):
    """second decoder: GUI g variant v through the image table, as a string of w * h characters; one nibble at a time, no run may be cut"""
    rec = struct.unpack_from("<I", b1, 0x65CC + 8 * (g - 730) + 4 * v)[0] - R
    w, h, data = struct.unpack_from("<HHI", b1, rec)
    head = int.from_bytes(b1[data - R:data - R + 4], "little")
    assert head == (h - 1) + ((w - 1) << 12) + (1 << 24) and b1[rec + 8:rec + 12] == bytes(4)
    out, at = "", 2 * (data - R + 4)                         # position in nibbles
    while len(out) < w * h:
        nib = b1[at // 2] >> 4 * (at % 2) & 15
        out += ".#+o"[nib // 4] * (nib % 4 + 1)
        at += 1
    assert len(out) == w * h
    return w, h, out, (at + 1) // 2                          # ... and the offset just behind the last byte used


def art(key):
    return I.ART[key].strip("\n").split("\n")


def test_codec_round_trips_the_stock_icons(s1):
    for g, name in STOCK_ICONS.items():
        for v, size in ((0, (29, 20)), (1, (50, 35))):
            rec = struct.unpack_from("<I", s1, I.slot(g, v))[0] - R
            w, h, data, typ = struct.unpack_from("<HHIB", s1, rec)
            raw = s1[data - R:rec]
            assert (w, h, typ) == (*size, 0), (name, v)
            dw, dh, rows = I.decode(raw)
            assert (dw, dh) == size and I.encode(rows) == raw                                                 # the stock bytes
            assert I.decode(I.encode(rows, len(raw) + 8))[2] == rows and len(I.encode(rows, len(raw) + 8)) == len(raw) + 8      # the same picture in a longer slot
            assert "".join(I.CH[p] for r in rows for p in r) == pixels(s1, g, v)[2]                           # both decoders agree
            assert I.image(s1, g, v) == (w, h, rows)
    assert I.slot(730, 0) == 0x65CC and I.slot(1172, 0) == 0x739C and I.slot(1179, 1) == 0x73D8


def test_decode_and_encode_by_hand():
    # 3 x 2: row 0 = colours 1 1 3, row 1 = 0 0 0.  header (h-1) | (w-1) << 12 | 1 << 24 = 0x01002001; nibbles 0x5 (colour 1, run 2), 0xC (colour 3, run 1), 0x2 (colour 0, run 3)
    raw = bytes.fromhex("01200001" "c5" "02" "0000")
    assert I.decode(raw) == (3, 2, [[1, 1, 3], [0, 0, 0]]) and I.encode([[1, 1, 3], [0, 0, 0]]) == raw
    assert I.encode([[3] * 9]) == bytes.fromhex("00800001" "ff" "0c" "0000")                                  # a run of 9 = 4 + 4 + 1; runs stop at 4
    assert I.encode([[3] * 5, [3] * 5]) == bytes.fromhex("01400001" "cf" "cf" "0000")                         # and at the end of a row
    # filled to 8 B (8 nibbles): the longest run is halved until 7 runs: 4 4 1 -> 2 2 4 1 -> 2 2 2 2 1 -> 1 1 2 2 2 1 -> 1 1 1 1 2 2 1, one pad nibble
    assert I.encode([[3] * 9], 8) == bytes.fromhex("00800001" "cccc" "dd0c")
    assert I.encode([[3] * 9], 7) == bytes.fromhex("00800001" "dd" "dd" "0c")                                 # 6 nibbles: 2 2 2 2 1, one pad nibble
    assert I.decode(bytes.fromhex("00800001" "ff" "0c" "ffff"))[2] == [[3] * 9]                               # bytes behind the picture are not read
    assert I.parse("\n.#+o\no+#.\n") == [[0, 1, 2, 3], [3, 2, 1, 0]]
    with pytest.raises(AssertionError):
        I.decode(bytes.fromhex("00800000" "ff0c"))                                                            # not a type-1 header
    with pytest.raises(AssertionError):
        I.decode(bytes.fromhex("00800001" "ff"))                                                              # too short
    with pytest.raises(AssertionError):
        I.encode([[3, 3], [3]])                                                                               # ragged rows
    with pytest.raises(AssertionError):
        I.encode([[3] * 9], 4)                                                                                # does not fit


def test_the_art_is_a_stock_box_with_only_new_characters(s1):
    box = {v: pixels(s1, 1172, v) for v in (0, 1)}
    assert sorted(I.ART) == sorted((t, v) for t in ("2:1", "21:9", "XPN") for v in (0, 1)) and I.SIZE == {0: (29, 20), 1: (50, 35)}
    for (t, v), a in I.ART.items():
        w, h, stock, _ = box[v]
        rows, (top, bottom, side) = art((t, v)), (3, 3, 3) if v == 0 else (6, 5, 5)      # the frame: that many rows / columns from each edge are the stock box
        assert (len(rows[0]), len(rows)) == (w, h) == I.SIZE[v] and all(len(r) == w for r in rows) and set("".join(rows)) == set(".#o")
        srows = [stock[r * w:(r + 1) * w] for r in range(h)]
        assert rows[:top] == srows[:top] and rows[-bottom:] == srows[-bottom:]
        assert all(r[:side] == q[:side] and r[-side:] == q[-side:] for r, q in zip(rows, srows))
        inner = [r[side:-side] for r in rows[top:-bottom]]
        assert set("".join(inner)) == {"#", "o"} and "#" in inner[0] and "#" in inner[-1]                     # characters on the fill, as tall as the space allows
    # "21:9" is the stock 16:9 with other digits in the same columns: the colon and the 9 are the same pixels
    a, s = art(("21:9", 0)), [box[0][2][r * 29:(r + 1) * 29] for r in range(20)]
    assert [r[15:] for r in a] == [r[15:] for r in s]


def test_ops_by_hand(s1):
    ops = I.ops(s1)
    assert [(int(o["offset"], 16), len(o["new"]) // 2) for o in ops] == [
        (0x73BC, 4), (0x73C0, 4), (0x73CC, 4), (0x73D0, 4), (0x73D8, 4), (0x41D6C, 128), (0x41E44, 12), (0x41E50, 12), (0x41F50, 120), (0x42030, 12),
        (0x4203C, 112), (0x7D0B4, 280), (0x7D2E8, 268), (0x7D400, 272)]
    by = {int(o["offset"], 16): o for o in ops}
    # table words: runtime address of the record = 0xAFC84320 + offset
    assert [by[a]["new"] for a in (0x73BC, 0x73C0, 0x73CC, 0x73D0, 0x73D8)] == ["7061ccaf", "6461ccaf", "5063ccaf", "3018d0af", "1417d0af"]
    assert [by[a]["expect"] for a in (0x73BC, 0x73C0, 0x73CC, 0x73D0, 0x73D8)] == ["fc60ccaf", "e014d0af", "e062ccaf", "1417d0af", "3018d0af"]
    # records {w, h, data address, type 0}
    assert by[0x41E50]["new"] == "1d001400" "8c60ccaf" "00000000" and by[0x42030]["new"] == "1d001400" "7062ccaf" "00000000"
    assert by[0x41E44]["new"] == "32002300" "d413d0af" "00000000"
    assert by[0x41E50]["expect"] == "1d001200" "0861ccaf" "00000000" and by[0x42030]["expect"] == "1d001200" "ec62ccaf" "00000000"         # the 29x18 help pictures
    for a, head in ((0x41D6C, "13c00101"), (0x41F50, "13c00101"), (0x4203C, "13c00101"), (0x7D0B4, "22100301"), (0x7D2E8, "22100301"), (0x7D400, "22100301")):
        assert by[a]["new"][:8] == by[a]["expect"][:8] == head                                                    # picture data over picture data of the same size
    assert sum(len(o["new"]) for o in ops) // 2 == 1236 and all(o["expect"] != o["new"] for o in ops)


def test_patched_table_shows_the_art_and_nothing_else_changed(s1, new):
    shows = {(1179, 0): "2:1", (1179, 1): "2:1", (1178, 0): "21:9", (1178, 1): "21:9", (1176, 0): "XPN", (1176, 1): "XPN", (1244, 0): "21:9", (1242, 0): "XPN"}
    for (g, v), t in shows.items():
        w, h, px, end = pixels(new, g, v)
        assert (w, h) == ((29, 20) if v == 0 else (50, 35)) and px == "".join(art((t, v))), (g, v)
    # the pictures whose record stays behind their data end exactly there (at most 3 pad bytes, as in stock); the others end inside their own op
    for g, v, rec in ((1179, 0, 0x420AC), (1178, 1, 0x7D510), (1179, 1, 0x7D3F4)):
        assert 0 <= rec - pixels(new, g, v)[3] <= 3 and set(new[pixels(new, g, v)[3]:rec]) <= {0}
    assert [pixels(new, g, 0)[3] <= end for g, end in ((1176, 0x41D6C + 128), (1178, 0x41F50 + 120))] == [True, True]
    assert pixels(new, 1176, 1)[3] <= 0x7D0B4 + 280
    changed = 0
    for g in range(730, 1556):
        for v in (0, 1):
            if (g, v) in shows:
                changed += 1
                continue
            a, b = struct.unpack_from("<I", s1, I.slot(g, v))[0], struct.unpack_from("<I", new, I.slot(g, v))[0]
            assert a == b
            if a and struct.unpack_from("<HHIB", s1, a - R)[0] and s1[a - R + 8] == 0:
                assert pixels(new, g, v)[:3] == pixels(s1, g, v)[:3], (g, v)
            if a:
                assert new[a - R:a - R + 12] == s1[a - R:a - R + 12], (g, v)                                # every other record, whatever its type
    assert changed == 8
    assert I.image(new, 1242, 1) is None and I.image(s1, 31 + 730, 0) == I.image(new, 31 + 730, 0)


def test_no_other_pointer_into_the_rewritten_bytes(s1):
    """the records and pictures that are rewritten or moved: in blocks 0 and 1 a record is pointed at only by the table word of its id,
    a picture only by its record (a search for the 4-byte address at any alignment)"""
    blocks = unpack((HERE.parents[1] / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes())[0]
    def refs(target):
        out, w = [], struct.pack("<I", R + target)
        for bi in (0, 1):
            at = blocks[bi].code.find(w)
            while at >= 0:
                out.append((bi, at))
                at = blocks[bi].code.find(w, at + 1)
        return out
    # (GUI, variant): (record, picture data) in stock
    stock = {(1176, 0): (0x41DDC, 0x41D6C), (1242, 0): (0x41E50, 0x41DE8), (1178, 0): (0x41FC0, 0x41F50), (1244, 0): (0x42030, 0x41FCC),
             (1179, 0): (0x420AC, 0x4203C), (1176, 1): (0x7D1C0, 0x7D0B4), (1178, 1): (0x7D3F4, 0x7D2E8), (1179, 1): (0x7D510, 0x7D400)}
    for (g, v), (rec, data) in stock.items():
        assert refs(rec) == [(1, I.slot(g, v))] and refs(data) == [(1, rec + 4)], (g, v)
    assert refs(0x41E44) == [] and I.slot(1242, 0) == 0x75CC and I.slot(1244, 0) == 0x75DC                    # the new record's place was not a record


def test_refuses_another_stock_layout(s1):
    for off, what in ((I.slot(1176, 0), "moved"), (I.slot(1244, 0), "moved"), (0x41DDC, None), (0x41D70, "codec")):
        bad = bytearray(s1)
        bad[off] ^= 4
        with pytest.raises(AssertionError, match=what):
            I.ops(bytes(bad))
    ops = I.ops(s1)
    two = copy.deepcopy(ops)
    two[5]["new"] += "00" * 200                               # the first picture runs into the next op
    with pytest.raises(AssertionError):
        I.check(s1, two)
    bad = copy.deepcopy(ops)
    bad[10]["new"] = bad[10]["new"][:8] + "ff" + bad[10]["new"][10:]                                          # one wrong nibble pair in "2:1"
    with pytest.raises(AssertionError):
        I.check(s1, bad)
    rec = struct.unpack_from("<I", s1, I.slot(1180, 0))[0] - R
    px = struct.unpack_from("<I", s1, rec + 4)[0] - R + 4                                                     # the first picture byte of another icon
    with pytest.raises(AssertionError, match="^GUI 1180 variant 0 changed$"):
        I.check(s1, ops + [{"offset": hex(px), "new": bytes([s1[px] ^ 4]).hex()}])                           # one run in another colour


def test_cli():
    p = subprocess.run([sys.executable, "-I", str(HERE / "icons.py")], capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout == "icons: 14 ops, 1236 bytes; every other image of the table unchanged\n"
