"""#133 tests for area_fn.py: the E-P1 proof, the E-P2 source changes, the data recipe, the refusals and the committed part spec.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_area_fn.py -q     (through calm.sh)
"""
import json, re, struct, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_ep2 as p      # noqa: E402
import area_fn as F       # noqa: E402


@pytest.fixture(scope="module")
def built():
    ports = p.collect(["area_base", "area_film", "area_filmhook", "area_fn"])
    return ports, p.build_spec(ports, "e-p2-v27-fn", None)


@pytest.fixture(scope="module")
def e2(tmp_path_factory):
    _, lc = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    return F.code(F.E2, lc, tmp_path_factory.mktemp("e2")), lc


def text(blob, base):
    return [t for _, _, t in p.disasm(blob, base, base, base + len(blob))]


def test_e1_sources_give_the_shipped_bytes(tmp_path):
    c = F.check_e1(tmp_path)
    assert c["gate"] == p.PB1.at(0x6F332B00, 409) and c["key"] == p.PB1.at(0x6F333000, 42) and c["rhs"] == p.PB1.at(0x6F1B4900, 148)


def test_committed_spec_is_the_port(built):
    ports, spec = built
    want = json.loads((p.ROOT / "builds" / "e-p2-v27-fn.json").read_text())["ops"]
    assert spec["ops"] == want                                       # offsets, expected and new bytes, and every note
    assert len([x for x in ports if x.a2 is None]) == 11            # 9 of area_fn, 2 of area_film


def test_e2_gate_swaps_both_descriptors_and_keeps_no_e1_id(e2):
    c, lc = e2
    t = text(c["gate"], F.E2["GATE"])
    assert t[0] == f"mov ({F.E2['DEPTH']:#x}),d0" and t[1] == "cmp 0,d0" and t[2].startswith("bne")
    for sd in F.E2["SD"]:
        stores = [x for x in t if re.fullmatch(r"mov d0,\((0x[0-9a-f]+|\d+)\)", x) and int(x[8:-1], 0) in (sd, sd + 4, sd + 8, sd + 12)]
        assert len(stores) == 8, (hex(sd), stores)
    for v in (lc["tmpl"], lc["states"], lc["p3"], 0x6F4A5730, 0x6F4A5AB4, 0x6F4A5418, 0x6F4A579C, 0x6F4A5764, 0x6F4A5AE8):
        assert any(str(v) in x or hex(v) in x for x in t), hex(v)
    for x in t + text(c["key"], F.E2["KEY"]):
        if x.startswith(("mov ", "cmp ")):
            assert not set(p.nums(x)) & set(F.OLD_IDS), x
    assert "cmp 175,d0" in t and "cmp 398,d0" in t and "mov 151,d2" in text(c["key"], F.E2["KEY"])


def test_e2_calls_use_e2_forms(e2):
    c, _ = e2
    targets = F.check_calls(c["gate"], F.E2["GATE"]) + F.check_calls(c["rhs"], F.E2["CODE"])
    assert any(x.startswith("0x6f3383d5[d2],8") for x in targets)          # the post function (I by pair): its form is an E-P2 form
    assert any(x.startswith("0x6f3bdc1d") for x in targets)


def test_refusals_of_the_source_changes():
    with pytest.raises(p.Refused, match="not 2"):
        F.subst("mov\t1,d0\n", [("mov\t1,d0", "mov\t2,d0", 2)])
    with pytest.raises(p.Refused, match="not 8"):
        F.two_descriptors("\tmov\tFN_N,d0\n\tmov\td0,(SD39)\n")
    with pytest.raises(p.Refused, match="without its value"):
        F.two_descriptors("\tclr\td0\n\tmov\td0,(SD39)\n")
    with pytest.raises(p.Refused, match="GATE"):
        F.depth_guard("GATE:\tclr\td0\n", 1)
    src = "".join(f"\tmov\t{v},d0\n\tmov\td0,(SD39{o})\n" for v, o in (("FN_N", ""), ("FN_TMPL", "+4"), ("ST_N", ""), ("ST_P3", "+12")) * 2)
    out = F.two_descriptors(src)
    assert out.count("(SDB") == 8 and "\tmov\tSTB_P3,d0\n\tmov\td0,(SDB+12)" in out


def test_one_row_recipe(e2):
    _, lc = e2
    blob, at = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    s1 = struct.unpack_from("<13I", blob, at["states"] - F.E2["LC"] + 52)
    assert s1[:8] == (0xFFFF, 0, 0xFFFF, 0, 0x200001, 0x6F40D461, 0x200001, 0x6F40D3EC)
    assert struct.unpack_from("<6H", blob, at["p3"] - F.E2["LC"]) == (0x851, 0, 175, 1, 2000, 0)
    assert struct.unpack_from("<4I", blob, at["group"] - F.E2["LC"]) == (0x851, at["items"] + 2, 1, at["flags"])
    with pytest.raises(p.Refused, match="13-state"):
        F.one_row(p.P2, F.E2["SD"][0] + 4, F.E2["LC"], 175)                  # a word off: the count reads as a pointer


def test_picker_element_and_free_refusals():
    assert F.picker_element(0x6F334100, 1247)[2:4] == struct.pack("<H", 1247)
    assert _differs()
    with pytest.raises(p.Refused, match="not a one-record"):
        F.picker_element(0x6F332600, 1)
    with pytest.raises(p.Refused, match="not free"):
        F.free(0x6F343000 - 4, 8)
    with pytest.raises(p.Refused, match="not free"):
        F.free(0x6F3E0CC5, 4)


def _differs() -> bool:
    """A record whose fields no stock picker record has is refused (x position moved)."""
    r = bytearray(p.PB1.at(0x6F334100, 48))
    struct.pack_into("<H", r, 4, 999)
    keep = p.PB1.at
    p.PB1.at = lambda a, n: bytes(r) if a == 0x6F334100 else keep(a, n)
    try:
        F.picker_element(0x6F334100, 1247)
    except p.Refused:
        return True
    finally:
        p.PB1.at = keep
    return False


def test_check_calls_and_ids_refuse():
    blob = b"\xdd" + struct.pack("<i", 0x6F373A3A - 0x6F343900) + b"\x80\x08"       # call GETRAW,[d2],8: no E-P2 caller uses it
    with pytest.raises(p.Refused, match="callers"):
        F.check_calls(blob, 0x6F343900)
    with pytest.raises(p.Refused, match="E-P1 id"):
        F.check_ids(p.asm1("cmp 174,d0"), 0x6F343900)


# ---- added by the mutation run of 2026-12-25 (E-P2 2.7 candidate) ----

def test_left_out_ops_and_grades(built):
    """what the spec's notes do not hold: which E-P1 ops area_fn leaves out with their reasons, and each port's grade"""
    mine = F.ports()
    assert {x.conf for x in mine if x.a2 is not None} == {"V", "I"}
    assert len([x for x in mine if x.conf == "I"]) == 5                 # the five dormant element slots (camera step C-N1)
    assert {x.i: x.how for x in mine if x.a2 is None} == {
        141: "name list B with 174 only: E-P1 2.7 points list B at op 495's copy, so 141 is dead there too",
        163: "list A with 596 only: superseded by op 490 on the E-P1",
        143: "element 4645 count: the E-P2 list 4779 already holds 175", 144: "element 4648 count: the E-P2 list 4782 already holds 175",
        153: "column table copy: the E-P2 table 0x6F48F6DA already maps 175 -> 4791",
        157: "4645 list copy: not needed (stock 4779)", 158: "4648 list copy: not needed (stock 4782)",
        159: "element 593 strip: the E-P2 uses stock 2770", 160: "element 4003 cell: the E-P2 uses stock 4791"}


def test_every_tool_run_is_checked(tmp_path, monkeypatch):
    """a failing as / ld / objcopy / nm must stop the build: the scratch folder may hold an older result"""
    seen, real = [], F.subprocess.run

    def rec(cmd, **kw):
        seen.append((Path(str(cmd[0])).name, kw.get("check")))
        return real(cmd, **kw)
    monkeypatch.setattr(F.subprocess, "run", rec)
    _, lc = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    c = F.code(F.E2, lc, tmp_path)
    one = [f"mn10300-elf-{t}" for t in ("as", "ld", "objcopy", "nm")]
    assert seen == [(t, True) for t in one + one[:2] + one]
    assert c["GATE"] == F.E2["GATE"] < c["BODY"] < F.E2["GATE"] + len(c["gate"])


def test_assemble_returns_global_and_local_labels(tmp_path):
    blob, syms = F.assemble("\t.globl\tone\none:\tnop\ntwo:\tnop\n", 0x6F343900, {}, tmp_path)
    assert blob == b"\xcb\xcb" and syms == {"one": 0x6F343900, "two": 0x6F343901}


def test_shape_stops_at_n():
    blob = p.asm1("cmp 175,d0") + p.asm1("mov 151,d2") + b"\xcb\xcb"
    n = len(p.asm1("cmp 175,d0"))
    assert F.shape(blob, F.FN, n) == [("cmp", n)] and [m for m, _ in F.shape(blob, F.FN, len(blob))] == ["cmp", "mov", "nop", "nop"]


def test_free_keeps_to_the_claim():
    for a, n in ((F.END - 8, 8), (0x6F1B49F8, 8), (F.FN, 4)):
        F.free(a, n)
    for a, n in ((F.END - 4, 8), (0x6F1B49FC, 8), (0x6F1B49F9, 8)):
        assert set(p.P2.at(a, n)) == {0xFF}                              # free bytes, but past the claim
        with pytest.raises(p.Refused, match="not free E-P2 space inside the #133 claim"):
            F.free(a, n)


def test_only_calls_into_our_own_code_skip_the_form_check(monkeypatch):
    monkeypatch.setattr(p, "form2", lambda t: set())
    call = lambda to: b"\xdd" + struct.pack("<i", to - F.E2["GATE"]) + b"\x80\x08"      # noqa: E731
    for to in (F.FN, F.END - 1, 0x6F1B4900, 0x6F1B49FF):
        assert F.check_calls(call(to), F.E2["GATE"]) == []
    for to in (F.END, 0x6F1B4A00, F.FN - 1, 0x6F1B48FF):
        with pytest.raises(p.Refused, match="callers"):
            F.check_calls(call(to), F.E2["GATE"])


class Img:
    """an image with some words replaced"""
    def __init__(self, img, words):
        self.img, self.words = img, words

    def at(self, a, n):
        b = bytearray(self.img.at(a, n))
        for w, v in self.words.items():
            for k, x in enumerate(struct.pack("<I", v)):
                if a <= w + k < a + n:
                    b[w + k - a] = x
        return bytes(b)


@pytest.mark.parametrize("what", ["count", "s0", "s2 left", "s2 right"])
def test_one_row_refuses_each_other_shape(what):
    sd = F.E2["SD"][0]
    states = struct.unpack("<4I", p.P2.at(sd, 16))[2]
    at = {"count": sd, "s0": states + 24, "s2 left": states + 104 + 16, "s2 right": states + 104 + 24}[what]
    with pytest.raises(p.Refused, match="13-state"):
        F.one_row(Img(p.P2, {at: 12}), sd, F.E2["LC"], 175)


def test_one_row_pads_with_ff_and_names_its_parts():
    blob, at = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    assert list(at) == ["items", "flags", "group", "tmpl", "smap", "states", "p3"] and all(a % 4 == 0 for a in at.values())


def test_check_e1_names_the_part_that_differs(tmp_path, monkeypatch):
    real_row, real_code = F.one_row, F.code
    monkeypatch.setattr(F, "one_row", lambda *a: (b"\1" + real_row(*a)[0][1:], real_row(*a)[1]))
    with pytest.raises(p.Refused, match=r"^one-row recipe on E-P1 stock is not op 152's head$"):
        F.check_e1(tmp_path)
    monkeypatch.setattr(F, "one_row", real_row)
    monkeypatch.setattr(F, "code", lambda *a: dict(real_code(*a), key=b""))
    with pytest.raises(p.Refused, match=r"^E-P1 key: the sources do not give the E-P1 2.7 bytes at 0x6f333000$"):
        F.check_e1(tmp_path)


def test_source_refusals_say_what_they_saw():
    with pytest.raises(p.Refused, match=r"^rc5b.s: GATE does not start with mov a0,a2$"):
        F.depth_guard("x", 1)
    with pytest.raises(p.Refused, match=r"without its value: '\\tclr\\td0'"):
        F.two_descriptors("\tnop\n\tclr\td0\n\tmov\td0,(SD39)\n")


@pytest.mark.parametrize("off, v, msg", [(24, 1, "not a one-record kind-3"), (0, 4, "not a one-record kind-3"),
                                         (4, 999, "0x6f334100: no E-P2 picker record has the fields")])
def test_picker_element_refuses_each_other_shape(monkeypatch, off, v, msg):
    r = bytearray(p.PB1.at(0x6F334100, 48))
    struct.pack_into("<H", r, off, v)
    monkeypatch.setattr(F, "PB1", type("B", (), {"at": staticmethod(lambda a, n: bytes(r))}))
    with pytest.raises(p.Refused, match=msg):
        F.picker_element(0x6F334100, 1247)


def _other(monkeypatch, a, data):
    b = bytearray(p.P2.b0)
    b[a - p.BASE2:a - p.BASE2 + len(data)] = data
    monkeypatch.setattr(p.P2, "blocks", [bytes(b), *p.P2.blocks[1:]])


def _u32(a):
    return struct.unpack("<I", p.P2.at(a, 4))[0]


STOCK_FACTS = {      # a stock word another E-P2 firmware could hold otherwise -> (address, bytes, refusal)
    "claimed space": (lambda: F.PLACE["VALS"], b"\0", r"^0x6f343000\+24: not free E-P2 space"),
    "release site": (lambda: 0x6F3E0CC5, b"\0", r"^op \('v27', 154\): E-P2 0x6f3e0cc5 holds 00aa00c832, not 82aa00c832$"),
    "value list": (lambda: _u32(F.VREC71 + 4) + 18, b"\1\0", r"^value list of 71 \("),
    "op-52 count": (lambda: F.OP52_71 + 8, b"\x11", r"^op-52 list of 71 has 17 records$"),
    "strip 2 list": (lambda: F.rec_field(2770, 4, 20), b"\0", r"^PICTURE MODE lists: counts 7 8 8$"),
    "strip 2 count": (lambda: F.rec_field(2770, 4, 14), b"\7", r"^PICTURE MODE lists: counts 7 8 8$"),
    "strip 1 count": (lambda: F.rec_field(2770, 2, 14), b"\7", r"^PICTURE MODE lists: counts 7 7 8$"),
    "strip codes": (lambda: _u32(F.rec_field(2770, 2, 20)), b"\0", r"^PICTURE MODE lists: not the stock shape$"),
    "strip terminator": (lambda: p.ETAB2[2770] + 5 * 24, b"\1", "not the stock records"),
    "strip step": (lambda: F.rec_field(2770, 2, 8), b"\0", "other places, step or frame"),
    "strip arrows": (lambda: F.rec_field(2784, 5, 2), b"\0", "not the stock records"),
    "text codes": (lambda: _u32(F.rec_field(2983, 0, 20)), b"\0", r"^PICTURE MODE lists: not the stock shape$"),
    "column codes": (lambda: _u32(F.rec_field(4791, 1, 20)), b"\1", r"^PICTURE MODE lists: not the stock shape$"),
}


@pytest.mark.parametrize("what", list(STOCK_FACTS))
def test_ports_refuses_another_stock(what, monkeypatch):
    where, data, msg = STOCK_FACTS[what]
    _other(monkeypatch, where(), data)
    with pytest.raises(p.Refused, match=msg):
        F.ports()


def test_ports_refuses_a_gate_the_step_cannot_be_spliced_into(monkeypatch):
    real = F.code
    monkeypatch.setattr(F, "code", lambda body, *a: dict(real(body, *a), **({"gate_rc5": b"\xcb" * 0x90} if body is F.E2 else {})))
    with pytest.raises(p.Refused, match=r"^E-P2 GATE's first 0x82 bytes do not have the E-P1 layout fnar.S splices into$"):
        F.ports()


def test_ports_refuses_another_help_text(monkeypatch):
    t = p.text_record(p.P2, 1, p.text(350))
    b1 = bytearray(p.P2.blocks[1])
    b1[t + 2] ^= 1
    monkeypatch.setattr(p.P2, "blocks", [p.P2.blocks[0], bytes(b1), *p.P2.blocks[2:]])
    monkeypatch.setattr(p, "text", lambda t1: {350: 360}[t1])
    monkeypatch.setattr(p, "gui", lambda g: 0)
    with pytest.raises(p.Refused, match=r"^text 360's record is not the E-P1 text 350's$"):
        F.ports()


def test_the_ops_without_an_e1_op_are_named_afresh(monkeypatch):
    """ep2_only registers a name once per process: an empty registry shows what area_fn asks for"""
    monkeypatch.setattr(p, "EP2_ONLY", {})
    monkeypatch.setattr(p, "OPS1", list(p.OPS1))
    F.ports()
    got = {k: (int(p.OPS1[i]["offset"], 16) + p.BASE1, p.OPS1[i]["note"]) for k, i in p.EP2_ONLY.items()}
    want = {
        "fn-stripel": (0x6F33260C, "[no op in overlays14] #133: Live Control PICTURE MODE strip 2770 for more than 7 entries"),
        "fn-stripel-slot": (0x6F332660, "[no op in overlays14] #133: element table slot 2770"),
    }
    for name, a1, note, n in (("col", 0x6F332600, "column cell 4791 list", 1), ("strip", 0x6F332604, "strip 2770 list", 0),
                              ("text", 0x6F332608, "value texts 2983 list", 1)):
        want[f"fn-{name}"] = (a1, f"[no op in overlays14] #133: film looks 8-13 appended to the stock PICTURE MODE {note}")
        for k in range(n):
            want[f"fn-{name}-ptr{k}"] = (a1 + 16 + k, f"[no op in overlays14] #133: {note} pointer")
            want[f"fn-{name}-cnt{k}"] = (a1 + 32 + k, f"[no op in overlays14] #133: {note} count")
    assert {k: (a, note) for k, (a, note) in got.items()} == want


def test_long_picture_mode_strip():
    strip = F.long_strip(0x6F343440, 14)  # the stock prefix (51, 22) and 13 selectable values
    assert len(strip) == 7 * 24
    assert struct.unpack_from("<HH", strip, 24) == (21, 1087)
    for k in (2, 4):
        assert struct.unpack_from("<H4xI", strip, k * 24 + 14) == (14, 0x6F343440)
    assert strip[120:] == p.P2.at(p.ETAB2[2784] + 120, 48)


def test_drawing_is_not_an_image():
    assert p.drawing(1090) == 1087
    with pytest.raises(p.Unmapped):
        p.drawing(0xffff)
