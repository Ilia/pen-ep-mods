"""Tests for #145's aspect_tables.py / aspect_ops.py and the menu scanners of #138 s14.4 (mcon_scan, stride_scan,
vtext_scan, node_scan). The patch tests need the unpacked stock block (build/OLY_E_085_*/b0.bin, b1.bin) and objdump.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with pytest-cov pytest -q test_aspect.py
"""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aspect_ops as A  # noqa: E402
import aspect_tables as T  # noqa: E402
import e3map  # noqa: E402
import mcon_scan  # noqa: E402
import node_scan  # noqa: E402
import stride_scan  # noqa: E402
import vtext_scan  # noqa: E402
from e3map import Body  # noqa: E402

BASE = 0x6E601420


# ---- the patched image, disassembled and run ------------------------------------------------------------------------

@pytest.fixture(scope="module")
def img(tmp_path_factory):
    b = e3map.body("e085")
    ops, d = A.build(b).ops, bytearray(b.b0)
    for o in ops:
        i, new = int(o["offset"], 16), bytes.fromhex(o["new"])
        assert d[i:i + len(new)].hex() == o["expect"]
        d[i:i + len(new)] = new
    f = tmp_path_factory.mktemp("p") / "p0.bin"
    f.write_bytes(d)

    class Img:
        body, path = Body("e085", bytes(d), b.base), f
        stock, op = b, ops

        def dis(self, a, n):
            r = subprocess.run([str(e3map.OBJDUMP), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={BASE:#x}",
                                f"--start-address={a:#x}", f"--stop-address={a + n:#x}", str(f)],
                               capture_output=True, text=True, check=True)
            return e3map.parse_objdump(r.stdout)
    return Img()


def run(im, a, n, regs, mem, stop, calls=None):
    """Interpreter for the few AM33 instructions the new code uses. mem: address -> value (one cell per address);
    reads fall back to the image. Returns the address it stopped at."""
    code = {ad: (len(by), t) for ad, by, t in im.dis(a, n)}
    r, cmp_, pc = regs, (0, 0), a
    sx = lambda v: v - (1 << 32) if v & 0x80000000 else v                       # noqa: E731
    val = lambda s: r[s] if s in r else int(s, 0)                               # noqa: E731

    def ea(s):
        x = [q for q in re.split(r"[(),]", s) if q]
        return sum(val(q) for q in x)

    for _ in range(400):
        if pc in stop:
            return pc
        ln, t = code[pc]
        op, _, arg = t.partition("\t")
        arg = re.sub(r"\s*<.*", "", arg)
        s, _, dst = arg.rpartition(",")
        if dst.endswith(")"):
            k = arg.index("(", 1) if not arg.startswith("(") else 0
            s, dst = arg[:k].rstrip(","), arg[k:]
        pc += ln
        if op in ("mov", "movhu") and dst.startswith("("):
            mem[ea(dst)] = val(s)
        elif op in ("mov", "movhu"):
            if s.startswith("("):
                e = ea(s)
                r[dst] = mem[e] if e in mem else (im.body.u32(e) if op == "mov" else im.body.u16(e))
            else:
                r[dst] = val(s)
        elif op == "add":
            r[dst] += val(s)
        elif op == "cmp":
            cmp_ = (r[dst], val(s))
        elif op == "clr":
            r[arg] = 0
        elif op == "inc":
            r[arg] += 1
        elif op == "inc4":
            r[arg] += 4
        elif op == "exthu":
            r[arg] &= 0xFFFF
        elif op == "calls":
            calls()
        elif op in ("jmp", "bra"):
            pc = int(arg, 0)
        elif op[0] == "b":
            x, y = cmp_
            ux, uy = x & 0xFFFFFFFF, y & 0xFFFFFFFF
            if {"beq": ux == uy, "bne": ux != uy, "blt": sx(ux) < sx(uy), "bgt": sx(ux) > sx(uy),
                    "ble": sx(ux) <= sx(uy), "bcs": ux < uy, "bhi": ux > uy}[op]:
                pc = int(arg, 0)
        elif op != "nop":
            raise AssertionError(f"{pc:#x}: {t}")
    raise AssertionError("does not end")


STOCK_CODES = (1, 2, 3, 4, 9)


@pytest.mark.parametrize("ident", [392, 118])
@pytest.mark.parametrize("ret", [A.PAGE_RET, A.ROW_TEXT_RET, 0x6F0C96A4])
def test_getter_alias(img, ident, ret):
    a = A.GETTER_TAIL + 5 + struct.unpack("<i", img.body.at(A.GETTER_TAIL + 1, 4))[0] - 5
    assert img.body.at(A.GETTER_TAIL, 1) == b"\xdc" and img.dis(a, 0x39)[-1][2].split() == ["ret", "[d2,a2],12"]
    end = a + 0x36
    for code in range(1, 10):
        sp, cell = 0x1000, 0x5000
        r = {"sp": sp, "d0": ident, "d1": 0, "d2": ident, "a0": 0, "a1": cell, "a2": 0x7000}
        mem = {sp + 12: ret}

        def getter():
            mem[r["sp"]] = 0xDEAD                       # calls stores its return address at (sp)
            mem[cell] = code
            r.update(d0=77, d1=99, a0=98, a1=97)        # the callee may change every scratch register
        assert run(img, a, 0x39, r, mem, {end}, getter) == end
        want = {5: 1, 6: 3, 7: 3, 8: 3}.get(code, code) if (ident, ret) == (392, 0x6F0C96A4) else code
        assert (mem[cell], r["d0"], r["d2"], r["sp"], mem[sp + 12]) == (want, 77, ident, sp, ret)


def test_page_search(img):
    for code in range(0, 11):
        r = {"d0": code, "d1": 5, "d2": 5, "a0": 0, "a2": 0x100}
        assert run(img, 0x6F0F19A9, 0x37, r, {}, {0x6F0F19E0}) == 0x6F0F19E0
        assert r["a2"] == 0x100 + 172
        assert r["d0"] == (A.ORDER.index(code) if code in A.ORDER else 0)


def test_playback_cap(img):
    cap = {5: (2400, 1920), 6: (2560, 1280), 7: (2560, 944), 8: (2560, 1096), 9: (1440, 1920)}
    for code, (w, h) in cap.items():
        for width in (w, w + 16):
            r = {"d0": 0, "d1": 0, "d2": width, "d3": code, "a2": 0x10, "a3": 0x20}
            mem = {0x10: width, 0x20: 3000}
            end = run(img, 0x6EB55BDD, 0x61, r, mem, {0x6EB55C3E, 0x6EB55C5D})
            assert (end, mem[0x10], mem[0x20]) == ((0x6EB55C3E, w, 3000) if width == w else (0x6EB55C5D, w, h)), code


def test_window_switches(img):
    for t in A.WINDOW_SWITCHES + (A.CUT_SWITCH,):
        stock = [img.stock.u32(t + 4 * k) for k in range(10)]
        for c in range(10):
            a = img.body.u32(t + 4 * c)
            if c not in A.CODES:
                assert a == stock[c]
                continue
            old, new = img.dis(stock[3], 12), img.dis(a, 16)
            k = next(i for i, x in enumerate(old) if x[2].startswith("bra"))
            assert new[k][2].split()[0] == "jmp" and new[k][2].split()[1:2] == old[k][2].split()[1:2]
            d = [i for i in range(k) if old[i][2] != new[i][2]]
            assert len(d) == 1
            h = {6: 320, 7: 240, 8: 272} if t != A.CUT_SWITCH else {6: 40, 7: 61, 8: 51}
            assert re.findall(r"mov\s+(\d+),", new[d[0]][2]) == [str(h[c])]


def test_menu_and_sizes(img):
    b = img.body
    r = mcon_scan.record(b, 0x6EA170A0)
    assert r[0] == 392 and tuple(mcon_scan.raw_values(b, r[2], r[4], r[5])) == A.ORDER
    vt = vtext_scan.vlist(b, b.u32(0x6EAF9F4C))
    assert vt == [(c, A.TEXT_OF[c]) for c in A.ORDER]
    page = struct.unpack("<I", b.at(0x6F0F19E6, 4))[0]
    rows = [struct.unpack("<9H", b.at(page + 18 * k, 18)) for k in range(9)]
    stock = [struct.unpack("<9H", img.stock.at(0x6EAF9BB8 + 18 * k, 18)) for k in range(5)]
    assert rows[:5] == stock
    assert rows[5:] == [(1052, 4032, 3024, 3776, 3024, 2400, 1920, 1200, 960), (1053, 4032, 3024, 4032, 2016, 2560, 1280, 1280, 640),
                        (1054, 4032, 3024, 4032, 1728, 2560, 1096, 1280, 552), (1055, 4032, 3024, 4032, 1488, 2560, 944, 1280, 472)]
    text = "\n".join(t for _, _, t in img.dis(*[A.SIZE_FN[0], 0x18D]))
    assert (text.count("add\t20,a1"), text.count("add\t38,a1"), text.count("cmp\t9,d2"), text.count("cmp\t5,d2"), text.count("add\t22,a1")) == (4, 4, 4, 0, 0)
    codes = struct.unpack("<I", b.at(0x6F0C179F + 2, 4))[0]
    tab = struct.unpack("<I", b.at(0x6F0C178C + 2, 4))[0]
    assert struct.unpack("<9H", b.at(codes, 18)) == A.ORDER and tab == codes + 18
    for k in range(8):
        new, old = struct.unpack("<19H", b.at(tab + 38 * k, 38)), struct.unpack("<11H", img.stock.at(A.SIZE_ROWS + 22 * k, 22))
        assert (new[0], new[1:6], new[10:15]) == (old[0], old[1:6], old[6:11])
    assert struct.unpack("<I", b.at(0x6F0C175F, 4))[0] == tab + 2 and struct.unpack("<I", b.at(0x6F0C1769, 4))[0] == tab + 20


def test_live_view_classes(img):
    for at in A.LV_BRANCH:
        ins = img.dis(at - 2, 4)
        want = {int(t.split("\t")[1].split()[0], 0) for t in [ins[1][2]]}
        assert want == {A.LV_BRANCH[at]} and ins[0][2] in {f"cmp\t{k},{r}" for k in (5, 6) for r in ("d0", "a2", "a3")}
    for t in A.LV_JUMP:
        w = [img.body.u32(t + 4 * k) for k in range(9)]
        assert w[5] == w[6] == w[1] == w[2] == w[7] != w[3] == w[4] == w[8]
    for t in A.RECTS:
        for c, (w, h) in A.LV.items():
            row = struct.unpack("<5H", img.body.at(t + 10 * (c - 1), 10))
            assert row == (c, w, h, (640 - w) // 2, (480 - h) // 2)
            n, d = img.body.at(A.RATIO_COPIES[0] + 2 * (c - 1), 2)
            assert (w, h) == ((640 * 3 * n // (4 * d), 480) if c == 5 else (640, 480 * 4 * d // (3 * n)))


def test_stock_codes_untouched_and_region(img):
    changed = {a for o in img.op for a in range(o["address"], o["address"] + len(o["new"]) // 2)}
    for a, _ in T.ram_sets(img.stock):
        assert not {T.img(a) + k for c in STOCK_CODES + (5,) for k in range(4 * c, 4 * c + 4)} & changed
    for c in STOCK_CODES + (5,):
        assert img.body.at(T.W_ROWS + 36 * (c - 1), 36) == img.stock.at(T.W_ROWS + 36 * (c - 1), 36)
        assert img.body.at(T.H_ROWS + 36 * (c - 1), 36) == img.stock.at(T.H_ROWS + 36 * (c - 1), 36)
    inside = {a for a in changed if A.REGION <= a < A.REGION_END}
    assert inside and all(img.stock.at(a, 1) == b"\xff" for a in inside)
    assert T.lists(img.body, T.DIR32, 4)[0][1][5:8] == [(6, 4032, 2016), (7, 4032, 1488), (8, 4032, 1728)]
    wide, short = T.lists(img.body, T.DIR32, 4), T.lists(img.body, T.DIR16, 2)
    assert set(short) < set(wide) and all(short[k][1] == wide[k][1] for k in short)


def test_texts():
    ops = A.texts(e3map.block1())
    assert [bytes.fromhex(o["new"]).decode("utf-16-le").rstrip("\0") for o in ops] == ["5:4", "2:1", "21:9", "65:24"]
    assert all(len(o["new"]) == len(o["expect"]) and "Panorama" in bytes.fromhex(o["expect"]).decode("utf-16-le") for o in ops)


def test_mains(capsys, tmp_path):
    f = tmp_path / "o.json"
    assert A.main([str(f)]) == 0 and T.main() == 0
    ops = json.loads(f.read_text())
    assert f"{len(ops)} ops" in capsys.readouterr().out
    assert mcon_scan.main([]) == vtext_scan.main(["--dump"]) == node_scan.main([]) == node_scan.main(["104"]) == 0
    assert "0x6ea170a0 info 392" in capsys.readouterr().out
    assert stride_scan.main(["--lo", "6f1e3c00", "--hi", "6f1e3d00", "1", "3", "2", "4", "9"]) == 0
    assert "at 0x6f1e3c7c" in capsys.readouterr().out


# ---- pure parts, synthetic ------------------------------------------------------------------------------------------

def test_height_and_size():
    assert [T.height(4032, c) for c in (6, 7, 8)] == [2016, 1488, 1728]
    assert [A.size(160, c) for c in (6, 7, 8)] == [(160, 80), (160, 60), (160, 68)]
    assert T.height(24, 6) == 16 and T.height(40, 6) == 16                      # 12 -> 16 (tie, odd), 20 -> 16 (tie, even)


def test_ops_guards():
    b = Body("e085", bytes(8) + b"\xff" * 16, A.REGION - 8)
    p = A.Ops(b)
    p.at(A.REGION - 8, b"\0\0", "x", "same bytes: no op")
    assert p.ops == []
    with pytest.raises(ValueError, match="twice"):
        p.at(A.REGION - 7, b"\1", "x", "n")
    with pytest.raises(ValueError, match="stock"):
        p.at(A.REGION - 4, b"\1", "x", "n", b"\2")
    assert p.put(b"\1", "x", "n") == A.REGION and p.put(b"\2", "x", "n") == A.REGION + 4
    with pytest.raises(ValueError, match="full"):
        p.put(bytes(A.REGION_END - A.REGION), "x", "n")
    with pytest.raises(ValueError, match="short branch"):
        A.rel8(0, 128)
    assert A.rel8(128, 0) == b"\x80"


def test_mcon_record_and_table():
    rec = struct.pack("<HHIIHHBBH", 392, 128, BASE + 60, 0, 4, 2, 0, 1, 0)
    b = Body("e085", bytes(20) + rec * 2 + struct.pack("<2H", 7, 9) + bytes(20), BASE)
    assert mcon_scan.record(b, BASE + 20) == (392, 128, BASE + 60, 0, 4, 2, 0, 1)
    assert mcon_scan.record(b, BASE) is None
    assert mcon_scan.table(b, BASE + 40) == (BASE + 20, BASE + 60)
    assert mcon_scan.raw_values(b, BASE + 60, 4, 2) == [7, 9]


def test_stride_hits():
    d = struct.pack("<7H", 0, 1, 50, 3, 60, 2, 0)
    assert stride_scan.stride_hits(d, [1, 3, 2], 0, len(d), 2, 8) == [(2, 4)]
    assert stride_scan.stride_hits(d, [1, 3, 9], 0, len(d), 2, 8) == []
    assert stride_scan.stride_hits(d, [1, 3, 2], 0, 11, 2, 8) == []             # the last value ends past hi


def test_vtext_lists():
    lst = struct.pack("<6i", 1, 292, 3, 291, -15, 0)
    b = Body("e085", lst + struct.pack("<2i", 50000, 1), BASE)
    assert vtext_scan.vlist(b, BASE) == [(1, 292), (3, 291)]
    assert vtext_scan.vlist(b, BASE + 16) is None and vtext_scan.vlist(b, BASE + 24) is None
    assert vtext_scan.vlist(b, BASE, 1) is None
    assert vtext_scan.pointers(b, 290, 292) == [(BASE + 12, 291)]
    assert vtext_scan.clusters([200, 100, 164, 300]) == [[100, 164, 200], [300]]


def test_node_walks():
    n = lambda i, k: struct.pack("<IiIIIIIIII", i, -15, 23, 0, 0, k, 0, 0, 0, 0)   # noqa: E731
    b = Body("e085", n(3, BASE + 80) + n(5, 0) + struct.pack("<6i", 7, 1, 8, 2, 0, 0) + bytes(16), BASE)
    t = node_scan.nodes(b, BASE)
    assert sorted(t) == [3, 5, 7][:len(t)] and t[5][0] == BASE + 40
    assert node_scan.kids(b, BASE + 80) == [(7, 1), (8, 2)] and node_scan.kids(b, 0) == []
    assert node_scan.vtext(b, node_scan.NVT) == []
